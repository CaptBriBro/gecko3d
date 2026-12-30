// Files in the flash of the simulated board: kept by the simulator until it is closed, never written on the computer.
#pragma once
#include "Arduino.h"
#include <map>
#define FILE_READ "r"
#define FILE_WRITE "w"
#define FILE_APPEND "a"
enum SeekMode { SeekSet = 0, SeekCur = 1, SeekEnd = 2 };
namespace forma { struct Flash { std::map<std::string, std::string> files; bool on = false; static constexpr size_t SIZE = 0x160000; void mount(); size_t used() const; bool save(const std::string &p); void erase(const std::string &p); }; extern Flash flash; }
class File : public Stream {
  struct H { std::string path; size_t at = 0; bool w = false, dirty = false, dir = false; std::vector<std::string> list; size_t next = 0; ~H() { if (dirty) forma::flash.save(path); } }; std::shared_ptr<H> h_;
  std::string *data() const { if (!h_ || h_->dir) return nullptr; auto i = forma::flash.files.find(h_->path); return i == forma::flash.files.end() ? nullptr : &i->second; }
public:
  File() {} static File make(const std::string &p, const char *mode) { File f; f.h_ = std::make_shared<H>(); f.h_->path = p; f.h_->w = mode[0] != 'r' || strchr(mode, '+'); if (mode[0] == 'w') { forma::flash.files[p].clear(); f.h_->dirty = true; } if (mode[0] == 'a') { f.h_->at = forma::flash.files[p].size(); f.h_->dirty = true; } return f; }
  static File folder(const std::string &p) { File f; f.h_ = std::make_shared<H>(); f.h_->path = p; f.h_->dir = true; std::string k = p == "/" ? p : p + "/"; for (auto &x : forma::flash.files) if (x.first.compare(0, k.size(), k) == 0) f.h_->list.push_back(x.first); return f; }
  explicit operator bool() const { return h_ && (h_->dir || data()); } using Print::write; size_t write(uint8_t c) override { return write(&c, 1); }
  size_t write(const uint8_t *b, size_t n) override { auto d = data(); if (!d || !h_->w || forma::flash.used() + n > forma::Flash::SIZE) return 0; if (d->size() < h_->at + n) d->resize(h_->at + n); memcpy(&(*d)[h_->at], b, n); h_->at += n; h_->dirty = true; forma::spend(20 + n / 4); return n; }
  int available() override { auto d = data(); return d && h_->at < d->size() ? (int)(d->size() - h_->at) : 0; } int peek() override { return available() ? (uint8_t)(*data())[h_->at] : -1; } int read() override { int c = peek(); if (c >= 0) h_->at++; return c; }
  size_t read(uint8_t *b, size_t n) { size_t k = std::min<size_t>(n, available()); if (k) memcpy(b, data()->data() + h_->at, k), h_->at += k; forma::spend(10 + k / 8); return k; } size_t readBytes(char *b, size_t n) { return read((uint8_t *)b, n); } String readString() { String s; int c; while ((c = read()) >= 0) s += (char)c; return s; }
  String readStringUntil(char e) { String s; int c; while ((c = read()) >= 0 && c != e) s += (char)c; return s; }
  bool seek(uint32_t p, SeekMode m = SeekSet) { auto d = data(); if (!d) return false; size_t t = m == SeekCur ? h_->at + p : m == SeekEnd ? d->size() + (int32_t)p : p; if (t > d->size()) return false; h_->at = t; return true; } size_t position() const { return h_ ? h_->at : 0; } size_t size() const { auto d = data(); return d ? d->size() : 0; } void flush() override { if (h_ && h_->dirty) { forma::flash.save(h_->path); h_->dirty = false; } } void close() { h_.reset(); }
  const char *path() const { return h_ ? h_->path.c_str() : ""; } const char *name() const { const char *p = path(), *s = strrchr(p, '/'); return s ? s + 1 : p; } bool isDirectory() const { return h_ && h_->dir; } File openNextFile(const char * = "r") { if (!h_ || h_->next >= h_->list.size()) return File(); return make(h_->list[h_->next++], "r"); } void rewindDirectory() { if (h_) h_->next = 0; } time_t getLastWrite() { return 0; } bool truncate(size_t n) { auto d = data(); if (!d) return false; d->resize(n); h_->dirty = true; return true; } bool setBufferSize(size_t) { return true; }
};
namespace fs { using ::File;
class FS { static std::string fix(const String &p) { return p.startsWith("/") ? p.c_str() : std::string("/") + p.c_str(); } bool up() { if (!forma::flash.on) forma::note("fs", "Manca LittleFS.begin(): i file non si aprono"); return forma::flash.on; }
public:
  bool begin(bool = false, const char * = "/littlefs", uint8_t = 10, const char * = "spiffs") { forma::flash.mount(); return true; } void end() { forma::flash.on = false; } bool format() { auto c = forma::flash.files; for (auto &x : c) forma::flash.erase(x.first); return true; } size_t totalBytes() { return forma::Flash::SIZE; } size_t usedBytes() { return forma::flash.used(); }
  File open(const String &p, const char *m = "r", bool = false) { if (!up()) return File(); std::string q = fix(p); if (forma::flash.files.count(q) || m[0] != 'r') return q == "/" ? File::folder(q) : File::make(q, m); File d = File::folder(q); return q == "/" || d.openNextFile() ? File::folder(q) : File(); }
  bool exists(const String &p) { return forma::flash.on && forma::flash.files.count(fix(p)); } bool remove(const String &p) { if (!exists(p)) return false; forma::flash.erase(fix(p)); return true; } bool rename(const String &a, const String &b) { if (!exists(a)) return false; std::string d = forma::flash.files[fix(a)]; forma::flash.erase(fix(a)); forma::flash.files[fix(b)] = d; return forma::flash.save(fix(b)); } bool mkdir(const String &) { return true; } bool rmdir(const String &) { return true; } };
}
using fs::FS;
extern fs::FS LittleFS, SPIFFS;
