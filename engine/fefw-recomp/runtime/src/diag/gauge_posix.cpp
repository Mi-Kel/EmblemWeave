// SPDX-License-Identifier: GPL-3.0-or-later
// Gauges, the soak sampler and the hitch log on POSIX platforms.
//
// src/diag/gauge.cpp is Windows-only because the sampler reads Win32 process counters (handles, GDI/USER objects, pagefile) and the
// hitch log writes through the Windows logger. What is real here:
//
//   * the gauge registry: registration, replacement by name, removal, and a sorted snapshot, so code that reports counters
//     (nvn.*, vk.*, the loader, ...) compiles and answers correctly;
//   * hitch_ticks() and the phase totals: a monotonic nanosecond clock and per-phase counters, so timing scopes measure real time;
//   * hitch_add_counter() and the render-thread / game-present thread flags.
//
// Absent: the soak CSV (`[diag] soak_csv`) and the periodic hitch summary. soak_start/stop do nothing, and the hitch line is never
// logged. A run on Linux therefore has gauges but no soak file; docs/LINUX.md lists this with the other absent diagnostics.
#ifndef _WIN32

#include <atomic>
#include <cstdint>
#include <functional>
#include <map>
#include <mutex>
#include <string>
#include <utility>
#include <vector>

#include "nxrt/gauge.h"
#include "nxrt/platform.h"

namespace nxrt {
namespace {

std::mutex& gauge_mu() {
    static std::mutex mu;
    return mu;
}

std::map<std::string, std::function<int64_t()>>& gauges() {
    static std::map<std::string, std::function<int64_t()>> map;
    return map;
}

thread_local bool t_on_render_thread = false;
thread_local bool t_on_game_present_thread = false;

std::atomic<uint64_t> g_phase_ticks[kHpCount] = {};

std::mutex& counter_mu() {
    static std::mutex mu;
    return mu;
}

std::vector<std::pair<std::string, uint64_t (*)()>>& counters() {
    static std::vector<std::pair<std::string, uint64_t (*)()>> list;
    return list;
}

}  // namespace

void gauge_register(const char* name, std::function<int64_t()> fn) {
    if (name == nullptr || !fn) return;
    std::lock_guard<std::mutex> lk(gauge_mu());
    gauges()[name] = std::move(fn);
}

void gauge_unregister(const char* name) {
    if (name == nullptr) return;
    std::lock_guard<std::mutex> lk(gauge_mu());
    gauges().erase(name);
}

std::vector<std::pair<std::string, int64_t>> gauge_read_all() {
    std::lock_guard<std::mutex> lk(gauge_mu());
    std::vector<std::pair<std::string, int64_t>> out;
    out.reserve(gauges().size());
    for (auto& [name, fn] : gauges()) out.emplace_back(name, fn ? fn() : 0);
    return out;  // std::map keeps the names sorted
}

GaugeCounter::GaugeCounter(const char* name) : name_(name != nullptr ? name : "") {
    gauge_register(name_.c_str(), [this] { return v_.load(std::memory_order_relaxed); });
}

GaugeCounter::~GaugeCounter() { gauge_unregister(name_.c_str()); }

void soak_start() {}
void soak_stop() {}
void soak_note_frame() {}

void hitch_add_counter(const char* label, uint64_t (*fn)()) {
    if (label == nullptr || fn == nullptr) return;
    std::lock_guard<std::mutex> lk(counter_mu());
    for (auto& [name, existing] : counters()) {
        if (name == label) {
            existing = fn;
            return;
        }
    }
    counters().emplace_back(label, fn);
}

void hitch_add_level(const char*, int64_t (*)()) {}
void hitch_start() {}
void hitch_stop() {}

uint64_t hitch_ticks() { return static_cast<uint64_t>(platform::now_ns()); }

void hitch_phase_add(int phase, uint64_t ticks) {
    if (phase < 0 || phase >= kHpCount) return;
    g_phase_ticks[phase].fetch_add(ticks, std::memory_order_relaxed);
}

void hitch_set_render_thread() { t_on_render_thread = true; }
bool hitch_on_render_thread() { return t_on_render_thread; }
void hitch_note_game_present() { t_on_game_present_thread = true; }
bool hitch_on_game_present_thread() { return t_on_game_present_thread; }

}  // namespace nxrt

#endif  // !_WIN32
