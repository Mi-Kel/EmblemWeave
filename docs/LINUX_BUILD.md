# Building and running the Linux prototype

This page is command-first: what to install, how to build and test the platform layer and the runtime, how to build
and test the launcher, and how the optional Proton path is launched. It describes the code on `main`. No native game
executable exists yet; [LINUX_PORT_STATUS.md](LINUX_PORT_STATUS.md) is the evidence log.

## 1. Host requirements

* Ubuntu 26.04 (tested), Ubuntu 24.04 or Debian 13 should work with the same package names.
* x86-64. AArch64 is not claimed.
* For the platform layer: no GPU is required. For the engine: a Vulkan 1.3 driver (Mesa RADV, NVIDIA, Intel).
* For Proton mode: a real Steam installation with the Proton Hotfix installed. WSL is not a supported host for it.

## 2. Dependency manifest

| Package | Why | Upstream licence |
| --- | --- | --- |
| `clang`, `lld` | C/C++ compiler and linker for the runtime | Apache-2.0 WITH LLVM-exception |
| `cmake` (≥ 3.25) | build configuration | BSD-3-Clause |
| `ninja-build` | build executor | Apache-2.0 |
| `pkg-config` | library discovery for SDL3 and friends | GPL-2.0-or-later (pkgconf: ISC) |
| `libvulkan-dev` | Vulkan headers and loader soname | Apache-2.0 / MIT |
| `libzstd-dev`, `zlib1g-dev` | shader pack and RomFS compression | BSD-3-Clause / Zlib |
| `libsdl3-dev` (optional; CMake can fetch) | window, gamepad, Vulkan surface | Zlib |
| `libpipewire-0.3-dev`, `libasound2-dev` | audio backend (P4) | MIT / LGPL-2.1 |
| `libavcodec-dev`, `libavformat-dev`, `libavutil-dev`, `libswresample-dev` | video/audio decode path (P4) | LGPL-2.1-or-later |
| `rustup` + stable Rust | launcher | MIT / Apache-2.0 |
| `dotnet-sdk-10.0` (optional) | shader translator from source; releases ship a prebuilt ELF | MIT |

`libxkbcommon-dev`, `libwayland-dev`, `libx11-dev`, `libxcursor-dev`, `libxi-dev`, `libxrandr-dev`,
`libegl1-mesa-dev`, `wayland-protocols` are needed to **link** the launcher on a desktop; they are not needed for
`cargo check`.

Install:

```bash
sudo apt update
sudo apt install -y clang lld cmake ninja-build pkg-config \
                    libvulkan-dev libzstd-dev zlib1g-dev \
                    libsdl3-dev libpipewire-0.3-dev libasound2-dev
# desktop link only:
sudo apt install -y libxkbcommon-dev libwayland-dev libx11-dev libxcursor-dev \
                    libxi-dev libxrandr-dev libegl1-mesa-dev wayland-protocols
```

## 3. Platform layer: build, test, probe

Build outside the repository so no artifact lands in the tree:

```bash
W=$PWD/engine/fefw-recomp/runtime
cmake -S "$W" -B ~/ew-linux/build-platform -G Ninja \
      -DCMAKE_C_COMPILER=clang -DCMAKE_CXX_COMPILER=clang++ \
      -DCMAKE_BUILD_TYPE=Release
cmake --build ~/ew-linux/build-platform
ctest --test-dir ~/ew-linux/build-platform --output-on-failure
```

Expected: `1/1 Test #1: platform ... Passed`. The platform-only build prints
`nxrt: platform layer only (.../src/platform/posix)`.

### 3.1 Full runtime base and native link/start smoke

`build_linux.sh` configures the full portable runtime with CMake/Ninja, builds
`nxrt_linux_link_check`, runs it, then builds and runs the tests. The smoke ELF
forces the runtime through the linker and starts `nxrt::init()`; it is **not a
game** (no graphics shell, audio sink, dump or guest code).

```bash
cd engine/fefw-recomp/runtime
bash scripts/build_linux.sh --tests
```

Use `--no-tests` for only the runtime and link check, or
`--build-dir ~/ew-linux/build-runtime`. Expected on WSL2 Ubuntu 26.04 with
clang 21.1.8, CMake 4.2.3 and Ninja 1.13.2:

```text
nxrt_linux_link_check: runtime linked and initialised (recomp/include/nxrecomp/ctx.h, ABI version 3)
100% tests passed, 0 tests failed out of 59
```

That is a runtime milestone, not native game support. The dependency map and
the remaining graphics/audio/game stages are in
[LINUX_BUILD_PIPELINE.md](LINUX_BUILD_PIPELINE.md).

### 3.2 Native lifted modules and link check

The recompiler is the same Python lifter the Windows build uses. On Linux,
`recomp/scripts/build_game.sh` configures CMake/Ninja with native clang, lifts
the user's own NSOs into `work/lift/fefw`, and compiles the generated C++ into
ELF static archives. It is the POSIX counterpart of `build_game.cmd`; it does
not call `vcvars64.bat`, PowerShell, clang-cl, Wine or Proton.

Install the lifter dependencies once in the repository's ignored tools venv:

```bash
sudo apt install -y python3-venv
python3 -m venv engine/fefw-recomp/tools/.venv
engine/fefw-recomp/tools/.venv/bin/pip install -r engine/fefw-recomp/recomp/requirements.txt
```

With the user's dump at `engine/fefw-recomp/game/dump/exefs/{main,sdk,subsdk0,subsdk1,subsdk2,rtld}`:

```bash
engine/fefw-recomp/recomp/scripts/build_game.sh fefw
```

The script defaults to `work/build/fefw-linux`, builds all six module libraries
and then `fefw_link_check`. The link check prints each `NxModule` descriptor;
it does **not** run game code. Use `--no-link-check` for only the libraries, or
set `NX_PYTHON`, `NX_BUILD`, `NX_JOBS`, `FEFW_GEN` or `FEFW_LIFT_JOBS` to
override the defaults.

That still does not produce `fefw`: the graphics shell, native audio sink and
portable game entry point are separate stages in the pipeline map. The Windows
build remains unchanged.

Run the diagnostic:

```bash
~/ew-linux/build-platform/nxrt_linux_probe
```

Expected shape (the device differs by host):

```
nxrt linux probe
kernel: Linux ... x86_64
page size: 4096
cores: 8 physical, 16 online
config root: /home/<user>/.config/EmblemWeave
cache root: /home/<user>/.cache/EmblemWeave
vulkan loader: libvulkan.so.1 opened
loader api version: 1.4.341
vulkan devices: 1
  [0] <device> | discrete | api 1.3.xxx | driver 0x... | vendor 0x... device 0x...
```

Exit codes: `0` loader and at least one device, `1` loader but no device, `2` loader missing, `3` instance/entry
points failed.

## 4. Launcher: type-check and build

```bash
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal
source ~/.cargo/env
rustup target add x86_64-unknown-linux-gnu      # native; harmless if already present
CARGO_TARGET_DIR=~/ew-linux/cargo-target \
  cargo check -p emblemweave --target x86_64-unknown-linux-gnu
```

Expected: `Finished dev profile ...`, exit 0. This is verified on Ubuntu 26.04 with rustc 1.100.0.

Link and run (verified under WSLg, debug profile):

```bash
CARGO_TARGET_DIR=~/ew-linux/cargo-target \
  cargo build -p emblemweave --target x86_64-unknown-linux-gnu
~/ew-linux/cargo-target/x86_64-unknown-linux-gnu/debug/EmblemWeave
```

On WSLg the window opened on both backends. If the default GL stack prints `ZINK: failed to choose pdev`, force the
software renderer or X11:

```bash
LIBGL_ALWAYS_SOFTWARE=1 MESA_LOADER_DRIVER_OVERRIDE=llvmpipe ./EmblemWeave   # llvmpipe
unset WAYLAND_DISPLAY DISPLAY=:0 ./EmblemWeave                              # force X11
```

The launch test opened the first window only; it did not click through the UI. On Linux the launcher's Game Setup
**refuses Build the game** by design: the engine build path does not exist yet. That refusal is the correct current
behaviour, not a bug to work around.

## 5. Release archive: build, package, verify

The release build is the same command at `--release`; packaging is one script. Verified on Ubuntu 26.04
(rustc 1.100.1, clang 21.1.8, CMake 4.2.3, Ninja 1.13.2):

```bash
cargo build -p emblemweave --release --locked --target x86_64-unknown-linux-gnu
file target/x86_64-unknown-linux-gnu/release/EmblemWeave
# ELF 64-bit LSB pie executable, x86-64 ... dynamically linked
python3 tools/package_linux.py \
  --version 0.1.43 \
  --launcher target/x86_64-unknown-linux-gnu/release/EmblemWeave \
  --engine /path/to/engine/fefw-recomp \
  --out-dir target/pkg-linux \
  --sums target/pkg-linux/SHA256SUMS
(cd target/pkg-linux && sha256sum -c SHA256SUMS)
```

`--engine` is optional. Without it the archive is launcher-only, its README says the Windows engine has to be built
on Windows, and CI uses that form because no Linux runner can compile the engine. The archive always carries the
native launcher, `LICENSE`, `README-LINUX.txt`, the docs and the upscaler presets; a `--engine` archive also carries
the Proton Play test at `tools/proton_validation.sh` (mode `0755`, and `verify_archive.py` requires it).

The archive's name ends in `-launcher` on purpose: a package built here without `--engine` is not a game, and the
release asset is named so nobody downloads it expecting one. Verified for 0.1.43 with `--engine`: 213 files in 29
folders, 110 MB; `ldd` lists only `libc`, `libm` and `libgcc_s` with no
unresolved entries; the launcher extracts with mode `0755`; two independent runs produced the identical SHA-256
`976ae8cbeb552f0dc59f8a4567d2e9891e565c406dfd5e42e4a6e66bb108bf1c`, because the tar is written with a fixed
`SOURCE_DATE_EPOCH`. Packaging on a Windows filesystem is not equivalent: NTFS reports `0666` for the launcher and
the archive loses its executable bit, which is why `pack()` sets that entry's mode explicitly.

Test the archive from a fresh extraction, never from the build folder:

```bash
mkdir -p ~/fresh && tar -xzf EmblemWeave-v0.1.43-linux-x64-launcher.tar.gz -C ~/fresh
~/fresh/EmblemWeave-v0.1.43-linux-x64/EmblemWeave
```

A fresh extraction adopts portable mode on first run: it writes `portable.txt` and keeps `data/` (config, logs,
saves) beside the launcher, so the folder can be moved as one piece. A normal window close exits 0 and leaves
`data/config.json` behind; the extracted copy also writes `data/engine.txt` naming the bundled engine folder, which
is how Play finds it without a build step.

## 6. Proton compatibility mode

The native Linux launcher now starts `fefw.exe` itself through the first runner it finds: Steam's Proton
(Experimental, else the newest numbered Proton), then `umu-run`, then `wine`. The run configuration is written
with `Z:` paths, `STEAM_COMPAT_MOUNTS` is set for dumps outside the Steam Linux Runtime's shared folders, and
**Add to Steam** on Overview writes a non-Steam shortcut that Steam starts with Proton. This code is build-verified
on Linux but has not been runtime-verified on a real Steam installation; see
[LINUX_PORT_STATUS.md](LINUX_PORT_STATUS.md).

Use the Proton that Steam installed; do not copy or rebuild it. In Steam:

1. Add the Windows launcher (`EmblemWeave.exe`) as a non-Steam game, or launch the installed build if it is already in
   the library.
2. Properties → Compatibility → Force the use of a specific Steam Play compatibility tool → **Proton Hotfix**.
3. Launch from the library. No terminal is required.

The manual equivalent, for diagnosis only, needs the variables Steam sets:

```bash
export STEAM_COMPAT_CLIENT_INSTALL_PATH="$HOME/.steam/steam"
export STEAM_COMPAT_DATA_PATH="$HOME/.steam/steam/steamapps/compatdata/<appid>"
export STEAM_COMPAT_APP_ID=<appid>
"$HOME/.steam/steam/steamapps/common/Proton Hotfix/proton" run /path/to/EmblemWeave.exe
```

Notes:

* `proton` expects the Steam Linux Runtime (pressure-vessel); outside Steam it exits or hangs during prefix setup.
* `PROTON_LOG=1` writes a log; `PROTON_LOG_DIR` chooses the directory.
* Wine's XAudio2 and Media Foundation are what make audio and cinematics work in this mode. DXVK/VKD3D are not used by
  EmblemWeave's Vulkan renderer.
* This path has **not** been verified in this workstream: no run through a real Steam installation exists yet.
  `tools/proton_validation.sh` is the test that closes it — one desktop session that records `fefw.ini`, the
  first-frame line from `fefw.log` and a save round-trip. [PROTON_VALIDATION.md](PROTON_VALIDATION.md) is the
  checklist a tester follows.

## 7. Troubleshooting

| Symptom | Check |
| --- | --- |
| `no Vulkan loader found` | `ldconfig -p \| grep libvulkan.so.1`; install `libvulkan1` |
| Loader present, no device | `vulkaninfo --summary`; install the Mesa/NVIDIA ICD for the GPU |
| Probe reports llvmpipe only | The host has no GPU driver; software Vulkan is not a gameplay target |
| `cargo check` fails on a system library | Install the desktop `-dev` packages above; check `pkg-config --modversion xkbcommon` |
| Proton prefix hangs | Expected outside Steam; use a real Steam installation |
| CMake picks up Windows flags | You are on the full runtime path; the Linux prototype builds only the platform layer today |

## 8. What is deliberately not here

No Proton fork, no bundled Wine, no DXVK/VKD3D dependency, no second engine, no launch script that hides a failure.
The prototype is the platform layer, its test, the probe, and the launcher compile; everything else is in
`docs/LINUX_IMPLEMENTATION_PLAN.md`.
