// SPDX-License-Identifier: GPL-3.0-or-later
// The memory guard on POSIX platforms: explicitly absent.
//
// src/diag/memguard.cpp reads PrivateUsage/PagefileUsage through GetProcessMemoryInfo and terminates the process past a commit
// limit. Linux has no per-process commit figure that matches it: /proc/self/status reports VmRSS and VmSwap, and overcommit makes
// VmSize meaningless as a limit, so a guard here would trip at a number that means something else.
//
// memguard_start()/memguard_stop() therefore do nothing and nothing is logged. The gauges keep reporting what they can, and the
// crash report's recent-file ring and frame summary are still written by the rest of the diagnostics. docs/LINUX.md lists this.
#ifndef _WIN32

#include "nxrt/memguard.h"

namespace nxrt {

void memguard_start(const MemGuardOptions&) {}
void memguard_stop() {}
bool memguard_running() { return false; }

}  // namespace nxrt

#endif  // !_WIN32
