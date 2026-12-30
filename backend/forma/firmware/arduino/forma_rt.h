// Forma Maker Studio: link between the sketch and the simulator. Virtual time, line protocol on stdin/stdout.
#pragma once
#include <cstdint>
#include <cstddef>
#include <string>
#include <functional>
#include <vector>
namespace forma {
constexpr int PINS = 49;
uint64_t now();                         // virtual microseconds since power on
void spend(uint64_t us);                // the program did something that takes this long
void sleep_us(uint64_t us);             // delay(): other tasks and the simulator go on
void yield_task();
void event(const char *fmt, ...) __attribute__((format(printf, 1, 2)));   // one line to the simulator
std::string ask(const std::string &q);  // question answered at this very instant
void note(const std::string &id, const std::string &text);                // shown once to the person
[[noreturn]] void fatal(const std::string &text);
[[noreturn]] void restart(const char *why);
void serial_out(const char *d, size_t n);
extern std::string serial_in;           // typed by the person, not read yet
struct Pin { int mode = 0; bool attached = false; int level = 0; double volts = 0; bool known = false;
  std::function<void()> isr; int edge = 0; int last = -1; };
Pin &pin(int p, const char *what);
double volts(int p);
int digital(int p);
void drive(int p, int level);
void pwm(int p, double freq, double duty);
void dirty();                           // an output changed: inputs must be asked again
int spawn(std::function<void()> f, const char *name);
int current_task();
void kill_task(int id);
bool wait_for(const std::function<bool()> &ready, uint64_t timeout_us);   // false = time out
std::string hex(const void *d, size_t n);
std::vector<uint8_t> unhex(const std::string &s);
}
void setup();
void loop();
