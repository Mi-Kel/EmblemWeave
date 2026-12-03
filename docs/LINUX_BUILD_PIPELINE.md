# Native Linux build pipeline map

**Status:** audit current as of 2026-12-03. The native runtime base builds, links
and starts on Linux, and the native recompiler wrapper lifts real modules and
compiles their generated guest code to ELF; the game executable does not. This
page maps every stage that the Windows build performs, the native Linux
replacement or missing piece, and the evidence for each. It is deliberately
more specific than the status summary in
[LINUX_PORT_STATUS.md](LINUX_PORT_STATUS.md).

The Windows build remains the reference. Wine, Proton and umu-run are not part
of any stage below; they are only the separate compatibility path that
`apps/emblemweave/src/linux.rs` offers for the existing `fefw.exe`.

## 1. Pipeline at a glance

```text
game dump (ExeFS + RomFS, user supplied)
        |
        v
prepare_exefs.py  (uncompressed main, NSO/ExeFS checks)
        |
        v
nxrecomp lift     (AArch64 NSO -> generated C++ + NxModule tables)
        |
        v
guest C++ compile (clang-cl/COFF on Windows, clang/ELF on Linux target)
        |
        v
fefw_{main,sdk,subsdk0,subsdk1,subsdk2,rtld}  (six static libraries)
        |
        +---------------------------+
        |                           |
        v                           v
nxrt + nxrt_gfx + game module   shader translation (SPIR-V)
        |                           |
        v                           v
fefw executable  <------------------+
        |
        v
launcher (Rust/egui) builds, configures and launches it
```

The native Linux path now reaches native lifting, ELF compilation and a
six-module link check, plus the `nxrt` link/start smoke test. It does not reach
`fefw`: `nxrt_gfx`, the native audio sink and the portable game entry point are
still missing.

## 2. Stage-by-stage dependency map

| # | Stage | Windows implementation | Native Linux implementation / replacement | State on Linux | Main files |
|---:|---|---|---|---|---|
| 0 | Host toolchain | Visual Studio 2022 C++ tools, Windows 10/11 SDK, LLVM 23 `clang-cl`/`lld-link`/`llvm-rc`, CMake, Ninja, PowerShell, Python 3.13 venv, .NET 10 | clang/clang++, `ld.lld`, CMake, Ninja, POSIX shell, Python 3 with a venv; Rust for the launcher; Vulkan loader/driver for the shell | Runtime path verified with clang 21.1.8, CMake 4.2.3, Ninja 1.13.2. GCC path not verified (no `g++` in the test WSL image). | `docs/LINUX_BUILD.md`, `engine/fefw-recomp/runtime/scripts/build_linux.sh` |
| 1 | Dump preparation | `tools/nso/prepare_exefs.py`, `tools/nso/nso_unpack.py`; reads ExeFS, writes an uncompressed `main`, verifies NSO headers | Same Python tools; no Windows APIs or drive-letter assumptions found in the NSO path | Not rerun end-to-end in this session; the existing uncompressed dump was used for the native lifts, with the lifter dependencies in an isolated cache. | `engine/fefw-recomp/tools/nso/`, `tools/nso/` |
| 2 | Guest lift | `nxrecomp lift` through `NxRecomp.cmake`; Python from `tools/.venv/Scripts/python.exe`; one process per module; generated C++, `funcs.h`, `NxModule` tables | Same Python lifter; a POSIX venv at `tools/.venv/bin/python`; `build_game.sh` is the POSIX wrapper; no change to the generated AArch64 behaviour | **Native lift verified.** All six modules lifted with 0 untranslated: `main` 90,556 functions / 6,712,465 instructions; `sdk` 45,806 / 2,120,873; `subsdk0` 1,894 / 228,919; `subsdk1` 9,796 / 601,981; `subsdk2` 1,545 / 131,391; `rtld` 44 / 2,404. | `engine/fefw-recomp/recomp/nxrecomp/`, `recomp/cmake/NxRecomp.cmake`, `recomp/scripts/build_game.sh`, `recomp/games/fefw/CMakeLists.txt` |
| 3 | Guest C++ compile | `clang-cl` with MSVC headers and `/O2`, `/w`, `/EHs-c-`, `/GR-`, `/GS-`, `-mcx16`; output COFF `.lib` | clang++/GCC with `-O2 -w -fno-exceptions -fno-rtti -ffp-contract=off -mcx16`; output ELF `.a` | **Native compile and link verified.** `NxRecomp.cmake` selects a POSIX Python and syntax-correct optimisation default; `fefw_link_check` no longer passes MSVC-only flags on non-MSVC hosts. Six ELF archives built (main 153.9 MB, sdk 53.5 MB); `fefw_link_check` reports all six descriptors `ok` at ABI 3. | `recomp/cmake/NxRecomp.cmake`, `recomp/games/fefw/`, `recomp/tests/native_guest_abi.cpp` |
| 4 | Runtime base | `nxrt` + `nxrt_gfx` + `nxrt_game_fefw*` compiled with clang-cl; Windows-only diagnostics and XAudio2 included | `nxrt` and `nxrt_game_fefw_core` with the POSIX platform layer; Windows-only sources excluded; `nxrt_linux_link_check` executable | **Verified.** Configure with clang 21.1.8, 118 build steps, 6.3 MB `libnxrt.a`, link/start `nxrt_linux_link_check` (ABI 3), and pass 59/59 CTest groups. | `runtime/CMakeLists.txt`, `runtime/src/platform/posix/`, `runtime/scripts/build_linux.sh` |
| 5 | Graphics shell | `nxrt_gfx`: SDL3 window/input, Vulkan 1.3, NVN front end, ImGui overlay; DLSS/FFX/XeSS optional; Win32 display helper | SDL3 + Vulkan on Linux; disable vendor SDK paths; use SDL's X11/Wayland surface extensions; native display-mode handling | **Not built.** `runtime/cmake/gfx.cmake` is included only when `NXRT_BUILD_GFX=ON`, and that path still contains `/MAP`, `/DEBUG`, `/STACK`, `VK_USE_PLATFORM_WIN32_KHR`, `%LOCALAPPDATA%` dependency caching, `.lib` ASTC inputs and the Win32 launcher. Many `src/gfx` files include `<windows.h>` unconditionally. | `runtime/cmake/gfx.cmake`, `runtime/cmake/gfx_deps.cmake`, `runtime/src/gfx/` |
| 6 | Native audio | XAudio2 sink and WASAPI device enumeration | SDL3 audio (PipeWire/PulseAudio/ALSA selected by SDL) behind `AudioSink`; device enumeration through SDL | **Not implemented.** `src/services/audio_xaudio2.cpp` and `audio_devices.cpp` are in the Windows-only exclusion list; the null/paced/WAV sinks are portable, but a real Linux device sink does not exist. | `runtime/include/nxrt/audio_sink.h`, `runtime/src/services/audio_sink.cpp`, `audio_out.cpp` |
| 7 | Game executable | `game-build/fefw`: imports six `fefw_*.lib`, compiles `fefw_main.cpp`, compiles `res/fefw.rc`, links with `lld-link` and Win32 link options; copies fonts/DLLs | Portable entry point using POSIX paths/threads; import six ELF `.a` libraries; no `.rc`; CMake link options selected by toolchain; same `nxrt`/game module | **Not produced.** Six lifted ELF archives exist and link into `fefw_link_check`, but `fefw_main.cpp` is Win32-specific (`WinMain`-style boot path, Toolhelp, `_wfopen`, `TerminateProcess`, `MessageBox`, `CreateThread`), the `CMakeLists.txt` imports `.lib` and runs `llvm-rc`, and no portable entry point or `nxrt_gfx` exists. | `game-build/fefw/CMakeLists.txt`, `game-build/fefw/src/fefw_main.cpp`, `game-build/fefw/src/fefw_stub.cpp` |
| 8 | Shader/assets | .NET shader harness, Ryujinx extraction, `.NET 10`; ASTC transcoder built with ISPC/CMake; ROMFS paths supplied at runtime | Shader translator already publishes a Linux ELF; ASTC/BC7 transcoder sources need a Linux CMake build; paths must come from the launcher, not `C:`/`Z:` | Translator publish verified previously; not exercised in this session. `NXRT_ASTC2BC7` is disabled in the runtime test build, so ASTC texture upload is not covered. | `tools/shaders/`, `tools/textures/`, `runtime/cmake/gfx.cmake` |
| 9 | Launcher build/orchestration | Rust/egui launcher; `engine.rs` runs PowerShell, `vcvars64.bat`, CMake/Ninja/clang-cl, dotnet; `platform::build_supported()` true only on Windows | Native Rust launcher; POSIX toolchain checks; CMake/Ninja/clang++; no PowerShell or `.bat`; `build_supported()` must stay false until the game executable passes runtime tests | Launcher builds/tests on Linux and the Proton path works in principle, but the native build path is still refused. `engine.rs` is full of Windows command construction and the UI says the engine is Windows-only. | `apps/emblemweave/src/engine.rs`, `platform.rs`, `linux.rs`, `pages/` |
| 10 | Packaging/CI | Windows zip, PowerShell release scripts, Windows engine CI with stub `.lib` link check | `tar.gz` launcher package; native runtime CI; native recompiler/ABI CI; native game packaging not started | Linux CI builds launcher/platform/runtime and now starts the native lifter and compiles the guest ABI smoke test; it cannot build a game executable without the user's dump. The runtime job is a link/start gate, not a playable artifact. | `.github/workflows/linux.yml`, `tools/package_linux.py`, `recomp/tests/native_guest_abi.cpp` |

## 3. Windows-only build assumptions found

### Host toolchain and orchestration

* `recomp/scripts/build_game.cmd` and `recomp/scripts/nx_env.cmd` call
  `vcvars64.bat`, use `cmd.exe` syntax, and configure
  `cmake/clang-cl.cmake` (Windows target, `clang-cl.exe`, `lld-link.exe`,
  `llvm-rc.exe`, `llvm-mt.exe`).
* `runtime/scripts/build.ps1` and `game-build/scripts/build_fefw.ps1` are
  PowerShell; the latter hardcodes `clang-cl.exe`, `llvm-rc.exe`, `sccache`, and
  `.exe` target names.
* `apps/emblemweave/src/toolchain.rs` discovers `vswhere`, Visual Studio,
  Windows SDK, `clang-cl` and `lld-link`; `engine.rs` builds PowerShell command
  lines and calls `vcvars64.bat`.
* `game-build/fefw/CMakeLists.txt` runs `llvm-rc`, imports `fefw_*.lib`, sets
  `CMAKE_MSVC_RUNTIME_LIBRARY`, and uses `/MAP /STACK /DEBUG /MANIFEST /OPT
  /HIGHENTROPYVA`. `game-build/fefw/src/fefw_main.cpp` is Win32 source.
* `runtime/cmake/gfx.cmake` uses `/MAP`, `/DEBUG`, `/STACK`, `WIN32` launcher
  targets, `.lib` ASTC libraries and `.dll` copies.
* `runtime/cmake/gfx_deps.cmake` defaults `NXRT_DEPS_DIR` to
  `$ENV{LOCALAPPDATA}/nxrt/deps` and defines `VK_USE_PLATFORM_WIN32_KHR`.
* `NxRecomp.cmake` defaults `NX_PYTHON` to
  `tools/.venv/Scripts/python.exe`, and its `NX_OPT` default is clang-cl `/O2`.
* `CMakeLists.txt` for the runtime contains Windows-only source/test lists and
  Windows linker options, but those are already guarded by `WIN32` or
  `if(NOT WIN32)` in the paths exercised here.

### Generated code and ABI

* `recomp/include/nxrecomp/ctx.h` is C11/C++17 and uses
  `__attribute__((aligned(16)))`, `__int128`, `__atomic_compare_exchange_n`
  and `__attribute__((noescape))` only under clang. It has no `__declspec` or
  `#pragma pack` in the generated-code contract. That is why the Linux ABI path
  is plausible, but it is not proven until the generated objects are actually
  linked against `nxrt`.
* `NxRecomp.cmake` has a non-MSVC branch (`-O2 -w -fno-exceptions -fno-rtti
  -fno-strict-aliasing -ffp-contract=off -mcx16`), but no Linux caller selects
  it. `NX_PYTHON` still points at the Windows venv.
* `recomp/games/fefw/link_check.cpp` already uses only portable C++ and can be
  compiled on Linux once the six module libraries exist; its CMake flags still
  include `/w /EHs-c- /GR-`.

### Graphics, audio and diagnostics

* 19 runtime source files are excluded on Linux: crash/symbols/watchdog/sampler/
  memguard/registry/ftrace/cpu/gauge, Media Foundation and FFmpeg movie
  backends, XAudio2 and WASAPI device enumeration, mod DLL loading, and the test
  tools. The POSIX replacements (`*_posix.cpp`) are explicit about what is
  absent; they do not fake success.
* The graphics shell is not in the Linux build. Its Win32 dependencies include
  `windows.h` in roughly two dozen files, XInput/haptic paths, Win32 display
  mode/HDR helpers, DLSS/FFX/XeSS DLL loading, `GetModuleHandleW("ntdll.dll")`,
  and Win32 Vulkan surface creation for DLSS-G.
* The audio service still selects the null/paced sink on Linux; there is no SDL3
  device sink, and no native device enumeration.
* The launched game's `fefw_main.cpp` is Win32-only and is not replaceable by a
  compiler flag.

## 4. Native tools and libraries used by the current Linux path

| Purpose | Tool/library | Version tested |
|---|---|---|
| C compiler | clang | 21.1.8 |
| C++ compiler | clang++ | 21.1.8 |
| Linker | GNU ld / lld available | LLD 21.1.8 |
| Build generator | CMake | 4.2.3 |
| Build executor | Ninja | 1.13.2 |
| Runtime libraries | pthread, dl, libstdc++ | Ubuntu 26.04 WSL2 |
| Compression | pinned zstd fetched by CMake | 1.5.7 |
| Platform | Linux x86-64, WSL2 kernel 6.6 | build/test only; not a runtime GPU test |
| Python | 3.14.4 system | lifter CLI starts; venv/pip and game packages absent |

The native launcher needs Rust stable and the desktop link packages listed in
[LINUX_BUILD.md](LINUX_BUILD.md). The graphics/audio path will additionally need
SDL3, Vulkan headers/loader and a Vulkan 1.3 driver; SDL3 is fetched by CMake
when the shell is enabled.

## 5. Minimum viable end-to-end path

This is the shortest sequence that can produce a genuinely native game, in
dependency order. Each step must be proven before the next is enabled.

1. **Portable game entry point.** Replace the Win32-only `fefw_main.cpp` boot
   path with a POSIX `main` that uses `nxrt::platform` (paths, threads, time,
   process exit) and the same module registration/link/entry sequence. Keep the
   Windows file as the reference and build one per platform.
2. **Linux recompiler wrapper.** Implemented as
   `recomp/scripts/build_game.sh`: it uses `tools/.venv/bin/python` (or
   `NX_PYTHON`), native clang and ELF static archives. `NxRecomp.cmake` now
   chooses its Python and optimisation defaults by host. The wrapper has
   lifted all six modules natively, built the six ELF archives and run
   `fefw_link_check` successfully; the game target below is the next gate.
3. **Linux game target.** Add a non-Windows branch to
   `game-build/fefw/CMakeLists.txt` that imports `.a` modules, omits `.rc` and
   Win32 link flags, and links the runtime, game module and six lifted
   libraries. Build a link-check executable with stub modules first, then a real
   test dump.
4. **Graphics shell.** Make `gfx_deps.cmake` use an XDG cache and the host
   Vulkan platform extension; gate the Win32 display/HDR/DLSS/FFX/XeSS code; port
   the remaining host calls in `src/gfx` to `nxrt::platform`/SDL3. Build
   `nxrt_gfx` and `nxrt_gfx_demo`, then a real window.
5. **Native audio.** Implement an SDL3 `AudioSink` and SDL device enumeration
   behind the existing interface. Keep the null/paced/WAV sinks for tests.
6. **Launcher.** Only after 1–5 pass a real Linux run, add native dependency
   checks, a build job and a native executable target to `platform.rs`/`engine.rs`,
   keep the Proton path separate and never switch modes silently. Flip
   `platform::build_supported()` at the end, not before.
7. **Packaging and Deck.** Produce a native archive/tarball, validate on RADV and
   PipeWire, and only then test Game Mode/Steam Input on Deck hardware.

## 6. Current reproducible commands

```sh
# Native runtime base + link/start smoke + all portable tests
engine/fefw-recomp/runtime/scripts/build_linux.sh --tests

# Build only the runtime link/start smoke ELF
engine/fefw-recomp/runtime/scripts/build_linux.sh --no-tests

# Native lifted modules and link check (user-supplied dump; lifter deps required)
engine/fefw-recomp/recomp/scripts/build_game.sh fefw
```

Expected result today:

```text
nxrt_linux_link_check: runtime linked and initialised (recomp/include/nxrecomp/ctx.h, ABI version 3)
100% tests passed, 0 tests failed out of 59
```

That is not a game. It does not open a window, create a Vulkan device, play
audio, load a dump, execute guest code or produce `fefw`. The launcher continues
to report `build_supported = false` on Linux.

## 7. Evidence and non-claims

* Full runtime base: configured and built with clang 21.1.8; 118 build steps;
  `libnxrt.a` 6.3 MB; `nxrt_linux_link_check` 3.9 MB; runtime initialisation
  returned true and shutdown returned cleanly.
* Tests: 59/59 CTest entries passed, including the portable platform self-test,
  runtime E2E, EH, loader, IPC, services and game-core `fefw_sort`.
* Not tested: GCC, MSVC/Windows regression, SDL3/Vulkan, PipeWire/PulseAudio,
  a real game dump, a lifted module, a game process, Steam Deck hardware.
* Windows-only diagnostics and media remain excluded by design; they are listed
  in `runtime/CMakeLists.txt` and `docs/LINUX.md`. They are not silently stubbed
  as working features.

See [LINUX_PORT_STATUS.md](LINUX_PORT_STATUS.md) for the dated evidence log and
[LINUX.md](LINUX.md) for the architecture and roadmap.
