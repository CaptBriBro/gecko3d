#include "forma_rt.h"
#include "Arduino.h"
#include "WebServer.h"
#include <condition_variable>
#include <cstdarg>
#include <map>
#include <mutex>
#include <set>
#include <thread>
#include <unistd.h>
#include <csignal>
namespace forma {
static uint64_t clock_us = 0, target_us = 0;
static bool awake = false;                           // false while global objects are built: they may already touch the pins
static bool inputs_dirty = true;
static Pin pins_[PINS];
static std::set<std::string> noted;
std::string serial_in;
struct HttpJob { std::string method, path, body, heads; bool pending = false; };
static HttpJob http;

// ---------------------------------------------------------------- talk with the simulator
static std::string outbuf;
static void put(const std::string &s) { outbuf += s; outbuf += '\n'; if (outbuf.size() > 60000) { fwrite(outbuf.data(), 1, outbuf.size(), stdout); outbuf.clear(); } }
static void flush() { fwrite(outbuf.data(), 1, outbuf.size(), stdout); outbuf.clear(); fflush(stdout); }
static bool line(std::string &s) {
  s.clear(); int c;
  while ((c = getchar_unlocked()) != EOF) { if (c == '\n') return true; s += char(c); }
  return false;
}
static std::string need() { std::string s; if (!line(s)) _exit(0); return s; }   // simulator gone: stop here
std::string hex(const void *d, size_t n) {
  static const char *H = "0123456789abcdef"; std::string s; s.reserve(2 * n); const uint8_t *p = (const uint8_t *)d;
  for (size_t i = 0; i < n; i++) { s += H[p[i] >> 4]; s += H[p[i] & 15]; } return s;
}
std::vector<uint8_t> unhex(const std::string &s) {
  std::vector<uint8_t> v; for (size_t i = 0; i + 1 < s.size(); i += 2) v.push_back((uint8_t)strtol(s.substr(i, 2).c_str(), nullptr, 16)); return v;
}
void event(const char *fmt, ...) {
  char b[1024]; va_list a; va_start(a, fmt); int n = vsnprintf(b, sizeof b, fmt, a); va_end(a);
  if (n < (int)sizeof b) { put(b); return; }
  std::string big(n + 1, 0); va_start(a, fmt); vsnprintf(&big[0], n + 1, fmt, a); va_end(a); big.resize(n); put(big);
}
static void set_inputs(const std::string &s) {      // "4:3.300 5:0.000"
  size_t i = 0;
  while (i < s.size()) {
    size_t c = s.find(':', i), e = s.find(' ', i); if (c == std::string::npos) break; if (e == std::string::npos) e = s.size();
    int p = atoi(s.c_str() + i); if (p >= 0 && p < PINS) { pins_[p].volts = atof(s.c_str() + c + 1); pins_[p].known = true; }
    i = e + 1;
  }
  inputs_dirty = false;
}
static int level_of(Pin &p) {                      // Schmitt input: keeps its level between the two thresholds
  if (p.volts >= .75 * 3.3) p.level = 1; else if (p.volts <= .25 * 3.3) p.level = 0;
  return p.level;
}
static void interrupts_() {
  for (auto &p : pins_) if (p.isr) {
    int v = level_of(p), o = p.last; p.last = v;
    if (o >= 0 && v != o && ((v && (p.edge & RISING)) || (!v && (p.edge & FALLING)))) p.isr();
  }
}
// Wait for the next slice: "run <until us> <serial hex|-> <inputs>", "http <method> <path hex> <body hex> <headers hex>"
static void next_slice() {
  event("D %llu", (unsigned long long)clock_us); flush();
  for (;;) {
    std::string s = need();
    if (s.compare(0, 4, "run ") == 0) {
      size_t a = s.find(' ', 4), b = s.find(' ', a + 1);
      target_us = strtoull(s.c_str() + 4, nullptr, 10);
      std::string ser = s.substr(a + 1, b - a - 1);
      if (ser != "-") { auto v = unhex(ser); serial_in.append(v.begin(), v.end()); }
      set_inputs(b == std::string::npos ? "" : s.substr(b + 1));
      if (target_us > clock_us) { interrupts_(); return; }
      event("D %llu", (unsigned long long)clock_us); flush();
    } else if (s.compare(0, 5, "http ") == 0) {
      size_t a = s.find(' ', 5), b = s.find(' ', a + 1), h = s.find(' ', b + 1);
      auto P = unhex(s.substr(a + 1, b - a - 1)), B = unhex(s.substr(b + 1, h - b - 1)), H = unhex(s.substr(h + 1));
      http = {s.substr(5, a - 5), std::string(P.begin(), P.end()), std::string(B.begin(), B.end()), std::string(H.begin(), H.end()), true};
    }
  }
}
std::string ask(const std::string &q) {
  event("Q %llu %s", (unsigned long long)clock_us, q.c_str()); flush(); return need();
}
void note(const std::string &id, const std::string &text) { if (noted.insert(id).second) event("L %llu %s %s", (unsigned long long)clock_us, id.c_str(), text.c_str()); }
void fatal(const std::string &t) { event("E %llu %s", (unsigned long long)clock_us, t.c_str()); flush(); _exit(3); }
void restart(const char *why) { event("Z %llu %s", (unsigned long long)clock_us, why); flush(); _exit(0); }
void serial_out(const char *d, size_t n) { if (n) event("S %llu %s", (unsigned long long)clock_us, hex(d, n).c_str()); }

// ---------------------------------------------------------------- tasks: one at a time, on virtual time
struct Task { int id; std::string name; uint64_t wake = 0; std::function<bool()> ready; uint64_t until = 0; bool dead = false; };
static std::mutex mx; static std::condition_variable cv;
static std::map<int, Task *> tasks; static int running = 0, last_id = 0; static uint64_t turn = 0; static std::map<int, uint64_t> served;
struct Killed {};
uint64_t now() { return clock_us; }
int current_task() { return running; }
static void forward(uint64_t t) { while (clock_us < t) { if (t < target_us) { clock_us = t; } else { clock_us = std::max(clock_us, target_us); next_slice(); } } }
static void choose() {                               // next task that can go on; time moves when all of them wait
  for (;;) {
    Task *best = nullptr; uint64_t soon = ~0ull;
    for (auto &k : tasks) {
      Task *t = k.second; bool can = t->wake <= clock_us || (t->ready && t->ready());
      if (can && (!best || served[t->id] < served[best->id])) best = t;
      uint64_t w = t->ready ? std::min(t->wake, clock_us + 1000) : t->wake;
      soon = std::min(soon, w);
    }
    if (best) { running = best->id; served[best->id] = ++turn; return; }
    if (tasks.empty()) soon = clock_us + 1000000;
    forward(soon);
  }
}
static void baton(std::unique_lock<std::mutex> &l, int me) {
  choose();
  if (running != me) { cv.notify_all(); cv.wait(l, [&] { return running == me; }); }
  if (tasks.count(me) && tasks[me]->dead) throw Killed{};
}
void sleep_us(uint64_t us) {
  if (!awake) { clock_us += us; return; }
  if (tasks.size() <= 1) { forward(clock_us + us); return; }
  std::unique_lock<std::mutex> l(mx); int me = running; tasks[me]->wake = clock_us + us; baton(l, me);
}
void yield_task() { sleep_us(1); }
void spend(uint64_t us) {
  static uint64_t held = 0; clock_us += us; if (!awake) return; if (clock_us >= target_us) next_slice();
  if (tasks.size() > 1 && (held += us) > 1000) { held = 0; yield_task(); }      // a busy task does not starve the others
}
bool wait_for(const std::function<bool()> &ready, uint64_t timeout) {
  if (ready()) return true;
  uint64_t end = timeout == ~0ull ? ~0ull : clock_us + timeout;
  std::unique_lock<std::mutex> l(mx); int me = running; Task *t = tasks[me];
  t->ready = ready; t->wake = end; baton(l, me); t->ready = nullptr; t->wake = 0;
  return ready();
}
int spawn(std::function<void()> f, const char *name) {
  if (tasks.size() > 24) { note("task", "Troppi task FreeRTOS: ne vengono simulati al massimo 24"); return 0; }
  std::unique_lock<std::mutex> l(mx); int id = ++last_id;
  tasks[id] = new Task{id, name ? name : ""}; tasks[id]->wake = clock_us;
  std::thread([f, id] {
    { std::unique_lock<std::mutex> l(mx); cv.wait(l, [&] { return running == id; }); }
    try { if (!tasks[id]->dead) f(); } catch (Killed &) {}
    std::unique_lock<std::mutex> l(mx); tasks.erase(id); choose(); cv.notify_all();
  }).detach();
  return id;
}
void kill_task(int id) {
  if (id == 0 || id == running) throw Killed{};
  std::unique_lock<std::mutex> l(mx); if (tasks.count(id)) { tasks[id]->dead = true; tasks[id]->wake = clock_us; }
}

// ---------------------------------------------------------------- pins
Pin &pin(int p, const char *what) {
  if (p < 0 || p >= PINS) fatal(std::string(what) + ": il GPIO " + std::to_string(p) + " non esiste");
  return pins_[p];
}
void dirty() { inputs_dirty = true; }
static void refresh() { if (inputs_dirty) set_inputs(ask("in")); }
double volts(int p) { pin(p, "analogRead"); refresh(); return pins_[p].volts; }
int digital(int p) { Pin &q = pin(p, "digitalRead"); refresh(); return level_of(q); }
void drive(int p, int level) { event("W %llu %d %d", (unsigned long long)clock_us, p, level); dirty(); }
void pwm(int p, double f, double d) { event("P %llu %d %.6g %.6g", (unsigned long long)clock_us, p, f, d < 0 ? 0 : d > 1 ? 1 : d); dirty(); }

// ---------------------------------------------------------------- web server of the sketch
bool take_http(std::string &m, std::string &p, std::string &b, std::string &h) { if (!http.pending) return false; http.pending = false; m = http.method; p = http.path; b = http.body; h = http.heads; return true; }
}
static void crash(int s) {
  const char *t = s == SIGFPE ? "Divisione per zero" : s == SIGABRT ? "Il programma si e' interrotto (abort)" : "Accesso a memoria non valida: puntatore nullo o indice fuori dall'array";
  char b[200]; int n = snprintf(b, sizeof b, "\nE %llu %s\n", (unsigned long long)forma::clock_us, t); (void)!write(1, forma::outbuf.data(), forma::outbuf.size()); (void)!write(1, b, n); _exit(4);
}
int main() {
  for (int s : {SIGSEGV, SIGBUS, SIGFPE, SIGABRT, SIGILL, SIGTRAP}) signal(s, crash);
  forma::tasks[0] = new forma::Task{0, "loop"};
  forma::awake = true;
  forma::next_slice();
  try { setup(); for (;;) { loop(); forma::spend(5); if (forma::tasks.size() > 1) forma::yield_task(); } }
  catch (forma::Killed &) { std::unique_lock<std::mutex> l(forma::mx); forma::tasks.erase(0); forma::choose(); forma::cv.notify_all(); forma::cv.wait(l, [] { return false; }); }
  catch (std::exception &e) { forma::fatal(std::string("Errore del programma: ") + e.what()); }
}
