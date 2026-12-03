# Native Linux and SteamOS

This is the port of the nxrt runtime (and through it EmblemWeave) from Windows to Linux, with SteamOS and the
Steam Deck as first-class targets. Windows remains the reference platform: every change here is expected to keep the
Windows build working, and the Windows build is the regression configuration.

The goal is a native Linux executable that uses Vulkan, SDL3 and the host's audio device directly. Wine and Proton may
remain a way to run the Windows build, but they are not this port.

## Status

What is verified today:

- **POSIX platform layer**: `src/platform/posix` (memory reservation, threads, mutexes/conditions, clocks, sleeps, files,
  page protection and fault handling, named sections, affinities) builds with Clang 21 and passes
  `nxrt_platform_selftest` on Linux (WSL2, Ubuntu 26.04). GCC was not available in the 2026-12-03 test image.
- **Native Linux link/start**: `nxrt_linux_link_check` is a 3.9 MB ELF linked from the full portable `libnxrt.a`; it
  initialises the runtime with Windows-only diagnostics disabled, prints ABI 3 and shuts down cleanly. This proves
  the portable runtime links; it is not a game executable.
- **Linux build configuration**: CMake no longer returns early on non-Windows hosts. The default Linux configuration
  builds the platform layer and its test; `-DNXRT_PLATFORM_ONLY=OFF` configures the rest of the runtime.
- **Windows**: the whole runtime still builds (`nxrt`, `nxrt_gfx` and the test executables).

Ported to the platform boundary and linked into the runtime base:

- dispatch table allocation and the executable base anchor (`platform::module_base`);
- guest abort paths (`platform::process_exit`, Windows keeps `RaiseException`);
- log time base, line timestamps and thread names (`platform::now_ns`, `pthread_setname_np`);
- frame pacing (`platform::sleep_ns`, `platform::yield_cpu`);
- host device / Steam Deck detection (DMI files and `SteamDeck=1` instead of the registry);
- thread affinity parse (`std::strtoull`), the WAV writer's path (`fopen` with UTF-8), the video decoder's timing
  (`platform::now_ns`) and priority, and the audio renderer's thread boost (nice instead of MMCSS);
- the UI language from the process locale and the `controls.ini` lookup without `GetPrivateProfileStringA`;
- guest sync objects (`src/os/sync.cpp`) on `platform::Mutex` / `platform::Cond` / `platform::RWLock` (the Windows `sync`
  test group still passes all 17 cases after the change);
- the volume and RomFS file services (`services/fs_volume.cpp`, `services/fs_romfs.cpp`) on `platform::File` with positioned
  reads and writes, truncate, `file_sync`/`file_rename` and `file_times`, and the save-folder lock on `named_mutex_*`
  (`svc_fs`, `svc_fs_volume` and `svc_fs_romfs` pass on Windows, and the platform self-test covers the new calls on both
  backends);
- the Opus decoder's FFmpeg load and the `csrng` service (`services/misc.cpp`) on `library_open`/`library_symbol`,
  `module_path` and `random_bytes`;
- host thread placement and the starvation guard (`kernel/host_place.cpp`, `kernel/starvation_guard.cpp`) on
  `process_thread_ids`, `host_thread_*`, `physical_core_mask` and `host_snapshot` (NtQuerySystemInformation on Windows,
  `/proc` on Linux).

No source file is left that includes `windows.h` outside that Windows-only list. The full runtime base builds on Linux
and now links into `nxrt_linux_link_check`; that smoke ELF starts and shuts down the runtime (ABI 3), and all 59
portable CTest groups pass. The link deliberately starts with the Windows-only diagnostics and media disabled, so it
does not resolve those subsystems. The remaining frontier is not the runtime base: it is the graphics shell, a native
audio sink and the game entry/module link.

Windows-only subsystems are left out of a Linux build, not stubbed: crash handler and minidump writer, symbol stack
walks, sampler, watchdog, memory guard, registry helpers, CPU/SMBIOS diagnostics, the gauge sampler, Media Foundation
movies, the XAudio2 sink, WASAPI device enumeration, the album (COM), mod DLL loading, the SEH guest unwinder and the
test tools. `CMakeLists.txt` lists them in `_nxrt_windows_only_sources`; `docs` and the list must stay in sync. A Linux
build of those features is real work with a Linux design (signals + `backtrace`/libunwind for crashes, `/proc` for
the sampler, PipeWire/SDL3 for audio, `libgcc`/custom unwinder for guest exceptions), not a shim.

Not started:

- the graphics shell on Linux (SDL3 window/input and Vulkan are portable, but `src/gfx/extras` carries DLSS/FFX/XeSS,
  the Win32 display-mode helper and Windows crash shortcuts);
- a native audio sink (SDL3 audio, so PipeWire/PulseAudio/ALSA are selected by SDL, matching the Steam Deck);
- the launcher's Linux build path (`apps/emblemweave/src/platform.rs` reports `build_supported = false` until the
  engine genuinely builds and runs natively, and `apps/emblemweave` is a Rust/egui application, which is portable);
- packaging (`.desktop`, icons, AppImage or tar, Steam library entry) and the Steam Runtime build.

## Architecture

Two processes make up a running installation:

- **EmblemWeave** (`apps/emblemweave`, Rust + egui) is the launcher and tool UI. Its OS questions go through
  `apps/emblemweave/src/platform.rs` (data folder, process list, dependency installers, engine build support, platform
  name). That module is already written per platform; the Linux branches are exercised by its unit tests, and
  `build_supported` stays false until the engine port is real.
- **The runtime** (`engine/fefw-recomp/runtime`, C++20) is the recompiled game: the NVN front end, the Horizon kernel
  and services, the SDL3/Vulkan graphics shell and the game module.

The runtime's OS boundary is `include/nxrt/platform.h`: memory (reserve/commit/protect/query), threads, mutexes and
conditions, read-write locks, clocks and sleeps, files, page-fault handlers, sections, affinity and priorities, and
process exit. `src/platform/win32` answers with VirtualAlloc/pthread-equivalents of Win32, `src/platform/posix` with
mmap/pthreads/clock_gettime/file descriptors. Nothing above that header includes `windows.h` by design; a Windows call
in a portable file is a bug.

## Building

Windows (the reference configuration, unchanged):

```bat
cmake --build build\release --target nxrt nxrt_gfx_tests -j
ctest --test-dir build\release --output-on-failure
```

Linux (Ubuntu 24.04/26.04 or a SteamOS desktop session; WSL2 works for compilation and tests):

```sh
sudo apt install clang lld cmake ninja-build git
cd engine/fefw-recomp/runtime
bash scripts/build_linux.sh --tests
```

The script configures the full portable runtime with `NXRT_BUILD_GFX=OFF`, builds `nxrt_linux_link_check`, runs it,
and executes every portable CTest group. Use `--no-tests` to build only the runtime and smoke ELF, or
`--build-dir DIR` to choose the output directory.

The runtime base needs Vulkan and a display only for the graphics shell. `NXRT_BUILD_GFX` defaults to ON on Windows
and OFF elsewhere until the shell port lands. `NXRT_BUILD_TESTS` is on in the script; the 19 Windows-only sources
and 29 Windows-only test sources are excluded explicitly, not stubbed.

Third-party sources (zstd, and SDL3/Vulkan/volk/VMA/ImGui when the shell is on) are fetched at configure time into
`$XDG_CACHE_HOME/nxrt/deps` (or `~/.cache/nxrt/deps`), `%LOCALAPPDATA%\nxrt\deps` on Windows, and pinned by URL hash.

## Steam Deck and SteamOS

- **Architecture**: x86-64, the same build as a desktop; no cross-compilation. Guest code is AArch64 and is lifted.
- **Filesystem**: case-sensitive. Paths that the Windows build resolved case-insensitively must be matched exactly;
  archive extraction and the RomFS reader must not rely on case folding. This is a porting bug to fix, not a Wine
  workaround.
- **Steam Runtime**: link only what the runtime provides (SDL3 and Vulkan are loaded through the runtime's own
  copies/loader; libc must be built against the oldest supported runtime, which is the packaging step).
- **Vulkan**: the Steam Deck's RADV driver is the primary target. The device layer already selects a queue family and
  surface from SDL3's extensions; presentation goes through `SDL_Vulkan_CreateSurface`, so X11/Wayland/Game Mode are
  handled by SDL.
- **Controllers and Steam Input**: SDL3's gamepad layer, already used by `src/gfx/input.cpp` and
  `platform::gamepad_poll`; Steam Input presents an Xbox-layout pad, which is the layout the runtime maps.
- **Game Mode**: the window is SDL3 + borderless/fullscreen; no exclusive-mode or desktop-resolution assumptions in the
  portable paths. Display scaling uses `pixel_size` (drawable pixels), not window coordinates.
- **Audio**: a native sink is required; the plan is SDL3 audio (PipeWire on SteamOS, PulseAudio/ALSA elsewhere), behind
  the existing `AudioSink` interface so the audio services and tests do not change.
- **Memory**: the guest address space lives at fixed low addresses; Linux allows the same `mmap(MAP_FIXED)` layout.
  `vm.max_map_count` and overcommit settings must be documented for Deck users if the heap aliasing needs them.
- **Handheld detection**: `host_device.cpp` reads `/sys/class/dmi/id/product_name` and `SteamDeck=1`, which is what
  SteamOS sets in Game Mode, so Deck tuning works without the registry.

## Verification

| Check | Windows | Linux |
| --- | --- | --- |
| Platform layer builds | yes | yes (Clang 21, WSL2 Ubuntu 26.04; GCC path not re-run) |
| Platform self-test | yes | yes (including the file, library and scheduler calls) |
| Core runtime builds | yes | yes (`libnxrt.a`, no `windows.h` outside the Windows-only list) |
| Runtime tests | yes | 59/59 groups; link/start smoke passes (WSL2, Clang 21) |
| Window + Vulkan | yes | no |
| Audio device | yes (XAudio2) | no |
| Guest execution | yes | no |

"Compiles" is not "works": a subsystem is called working here only after it has run. The Steam Deck itself has not run
this build; WSL2 proves compilation and the platform contract, not RADV, PipeWire, Game Mode or Steam Input.

## Roadmap

1. **Core link on Linux**: done for the portable runtime with `nxrt_linux_link_check`; the test suite runs. What
   remains is the graphics shell, native audio and the game/module link, not the runtime base.
2. **Graphics shell**: port `src/gfx` with the vendor upscalers off, the Win32 display helper behind the platform, and
   SDL3 window/input/Vulkan surface as-is. Add the Linux equivalents of the Windows-only paths (crash shortcut,
   display modes).
3. **Audio**: SDL3 `AudioSink` implementation, device selection, `audio_devices` enumeration through SDL, and the same
   underrun/queue behaviour as XAudio2.
4. **Launcher**: build `apps/emblemweave` on Linux, point it at the native engine build, flip `build_supported` and the
   dependency-install messages only after steps 1-3 run. Data folder is already `$XDG_CONFIG_HOME/EmblemWeave`.
5. **SteamOS/Deck**: Game Mode launch, controller-only navigation, 1280x800 and 1920x1080 scaling, performance
   defaults, and a Deck smoke test on hardware.
6. **Packaging**: `.desktop` file, icon, a self-contained directory or AppImage built in the Steam Runtime, and a
   Steam shortcut manifest.

Each step lands on `main` with the Windows build kept green.
