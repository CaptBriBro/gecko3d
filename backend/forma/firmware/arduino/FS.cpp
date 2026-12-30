#include "FS.h"
#include "Update.h"
fs::FS LittleFS, SPIFFS; UpdateClass Update;
namespace forma {
Flash flash;
void Flash::mount() { static bool read = false; on = true; if (read) return; read = true; std::string r = ask("fs"); size_t i = 0; while (i < r.size()) { size_t e = r.find(';', i), q = r.find('=', i); if (e == std::string::npos || q > e) break; auto k = unhex(r.substr(i, q - i)), v = unhex(r.substr(q + 1, e - q - 1)); files[std::string(k.begin(), k.end())] = std::string(v.begin(), v.end()); i = e + 1; } }
size_t Flash::used() const { size_t n = 8192; for (auto &f : files) n += (f.second.size() + 4095) / 4096 * 4096; return n; }        // whole blocks
bool Flash::save(const std::string &p) { auto i = files.find(p); if (i == files.end()) return false; event("F %llu %s %s", (unsigned long long)now(), hex(p.data(), p.size()).c_str(), i->second.empty() ? "-" : hex(i->second.data(), i->second.size()).c_str()); return true; }
void Flash::erase(const std::string &p) { files.erase(p); event("F %llu %s !", (unsigned long long)now(), hex(p.data(), p.size()).c_str()); }
}
