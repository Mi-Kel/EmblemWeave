// SPDX-License-Identifier: GPL-3.0-or-later
// The tests were written on Windows and reach for a handful of Win32 names: a sleep, the process id, an aligned malloc, a
// VirtualAlloc + VirtualQuery pair to check the memory layer, and the environment. None of them is a feature the runtime lacks
// -- nxrt::platform has each one -- so on POSIX this header spells the Win32 name in terms of the platform call and a test is
// portable without a #ifdef per assertion.
//
// This is a test-side convenience, not a compatibility layer: anything that needs a Win32 mechanism the platform does not have
// (CreateProcess, thread group affinity, CreateFileW) is not here, and those test sources stay out of the Linux build
// (CMakeLists.txt lists them).
#pragma once

#ifdef _WIN32
#include <windows.h>
#else

#include <cerrno>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <string>

#include "nxrt/platform.h"

using DWORD = uint32_t;
using DWORD_PTR = uintptr_t;
using BOOL = int;
using HANDLE = void*;
using LPVOID = void*;

#ifndef TRUE
#define TRUE 1
#endif
#ifndef FALSE
#define FALSE 0
#endif

// Windows' MAX_PATH, which the tests use as a buffer size. Nothing here enforces it: host_path() and the platform file calls
// take longer paths.
#define MAX_PATH 260

#define PAGE_NOACCESS nxrt::platform::PROT_NONE
#define PAGE_READONLY nxrt::platform::PROT_READ
#define PAGE_READWRITE (nxrt::platform::PROT_READ | nxrt::platform::PROT_WRITE)
#define PAGE_EXECUTE_READ (nxrt::platform::PROT_READ | nxrt::platform::PROT_EXEC)
#define PAGE_GUARD 0x100u   // no POSIX equivalent: kept so a test that names it compiles, ignored by platform::protect

#define MEM_COMMIT 0x1000u
#define MEM_RESERVE 0x2000u
#define MEM_RELEASE 0x8000u
#define MEM_FREE 0x10000u
#define MEM_PRIVATE 0x20000u

struct MEMORY_BASIC_INFORMATION {
    void* BaseAddress = nullptr;
    void* AllocationBase = nullptr;
    DWORD AllocationProtect = 0;
    size_t RegionSize = 0;
    DWORD State = 0;
    DWORD Protect = 0;
    DWORD Type = 0;
};

inline void Sleep(DWORD ms) { nxrt::platform::sleep_ns(static_cast<int64_t>(ms) * 1000000); }
inline DWORD GetCurrentProcessId() { return nxrt::platform::process_id(); }
inline DWORD GetCurrentThreadId() { return nxrt::platform::thread_id(); }
inline DWORD GetLastError() { return static_cast<DWORD>(errno); }

// MSVC's aligned allocation. The platform has no wrapper of its own because nothing in the runtime allocates this way, and
// posix_memalign is the POSIX spelling of exactly the same contract (free() releases it).
inline void* _aligned_malloc(size_t size, size_t align) {
    void* p = nullptr;
    if (posix_memalign(&p, align, size) != 0) return nullptr;
    return p;
}
inline void _aligned_free(void* p) { std::free(p); }

// The directory for scratch files, with a trailing separator and no length limit: $TMPDIR, else /tmp.
inline DWORD GetTempPathA(DWORD cap, char* buf) {
    const char* t = std::getenv("TMPDIR");
    std::string p = (t && *t) ? t : "/tmp";
    if (p.empty() || p.back() != '/') p += '/';
    if (!buf || cap <= p.size()) return static_cast<DWORD>(p.size() + 1);
    std::memcpy(buf, p.c_str(), p.size() + 1);
    return static_cast<DWORD>(p.size());
}

inline int _putenv_s(const char* name, const char* value) {
    if (!value || !*value) return unsetenv(name);
    return setenv(name, value, 1);
}
inline BOOL SetEnvironmentVariableA(const char* name, const char* value) { return _putenv_s(name, value) == 0 ? 1 : 0; }
inline DWORD GetEnvironmentVariable(const char* name, char* buf, DWORD cap) {
    const char* v = std::getenv(name);
    if (!v) return 0;
    const size_t n = std::strlen(v);
    if (!buf || cap <= n) return static_cast<DWORD>(n + 1);
    std::memcpy(buf, v, n + 1);
    return static_cast<DWORD>(n);
}
inline BOOL SetEnvironmentVariable(const char* name, const char* value) { return SetEnvironmentVariableA(name, value); }

// The memory layer's Win32 surface. `protect` is ignored by the reserve path on purpose: on Windows MEM_COMMIT's second
// argument is the initial protection, and platform::protect applies it right after the commit, which is the same state.
inline void* VirtualAlloc(void* addr, size_t size, DWORD type, DWORD protect) {
    void* p = nullptr;
    if (type & MEM_RESERVE) {
        p = addr ? nxrt::platform::reserve_fixed(addr, size) : nxrt::platform::reserve(size);
        if (!p) return nullptr;
    }
    if (type & MEM_COMMIT) {
        void* c = p ? p : addr;
        if (!nxrt::platform::commit(c, size)) {
            if (p) nxrt::platform::release(p, size);
            return nullptr;
        }
        if (protect) nxrt::platform::protect(c, size, protect);
        return c;
    }
    return p;
}
inline BOOL VirtualFree(void* addr, size_t size, DWORD type) {
    if (type & MEM_RELEASE) {
        nxrt::platform::release(addr, size);
        return 1;
    }
    return nxrt::platform::decommit(addr, size) ? 1 : 0;
}
inline BOOL VirtualProtect(void* addr, size_t size, DWORD protect, DWORD* old) {
    if (old) {
        nxrt::platform::PageProtect p{};
        nxrt::platform::PageState s{};
        uint64_t base = 0, region = 0;
        *old = nxrt::platform::page_query(reinterpret_cast<uint64_t>(addr), &s, &p, &base, &region) ? static_cast<DWORD>(p) : 0;
    }
    return nxrt::platform::protect(addr, size, protect) ? 1 : 0;
}
inline size_t VirtualQuery(const void* addr, MEMORY_BASIC_INFORMATION* out, size_t len) {
    if (!out || len < sizeof *out) return 0;
    nxrt::platform::PageState state{};
    nxrt::platform::PageProtect protect{};
    uint64_t base = 0, region = 0;
    if (!nxrt::platform::page_query(reinterpret_cast<uint64_t>(addr), &state, &protect, &base, &region)) return 0;
    *out = MEMORY_BASIC_INFORMATION{};
    out->BaseAddress = reinterpret_cast<void*>(base);
    out->RegionSize = static_cast<size_t>(region);
    out->State = state == nxrt::platform::PageState::Commit ? MEM_COMMIT
                : state == nxrt::platform::PageState::Reserve ? MEM_RESERVE
                                                             : MEM_FREE;
    out->Protect = static_cast<DWORD>(protect);
    out->Type = MEM_PRIVATE;
    return sizeof *out;
}

#endif  // _WIN32
