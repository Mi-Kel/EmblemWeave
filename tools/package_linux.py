#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Stage and pack the native Linux launcher with the Windows engine it runs through Proton.

The Linux release is not a second engine build. It is:

  * the native Linux `EmblemWeave` launcher,
  * a prebuilt Windows `fefw.exe` and the files beside it,
  * the shader/pipeline caches produced by the Windows build,
  * the Linux Steam integration that ships inside the launcher,
  * the game data the player supplies.

The archive uses POSIX paths, keeps the launcher executable, writes no drive
letters, and is checked by `tools/verify_archive.py` before the command reports
success. An AppImage is not produced here: it needs a Linux runtime packer on a
Linux host, and a tar.gz is the format the project can build reproducibly today.

  python tools/package_linux.py \
      --version 0.1.42 \
      --launcher target/x86_64-unknown-linux-gnu/release/EmblemWeave \
      --engine engine/fefw-recomp \
      --out-dir target/pkg-linux

`--engine` is the engine checkout that holds
`game-build/fefw/build/release/fefw.exe`; normally that is copied from a Windows
machine (or a future Windows CI build artifact). The command refuses to make a
package without it rather than shipping a launcher that cannot play.
"""

from __future__ import annotations

import argparse
import gzip
import io
import os
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERIFY = ROOT / "tools" / "verify_archive.py"

README = """EmblemWeave {version} for Linux and Steam Deck
================================================

This is the native Linux launcher. The game engine is the Windows build and is
started through Proton (preferred), umu-run or Wine. Windows remains the
reference platform; this archive is the Linux Milestone A deliverable.

Requirements
------------
* x86-64 Linux with a Vulkan 1.3 driver (Mesa RADV, NVIDIA or Intel).
* Steam with Proton Experimental installed, or umu-launcher, or Wine.
* Your own extracted game data: an ExeFS folder, a RomFS folder and control.nacp.

First run
---------
1. Extract this archive anywhere you can write (for example ~/EmblemWeave).
2. Run ./EmblemWeave.
3. Game Setup -> choose the folder holding exefs, romfs and control.nacp.
4. Press Play. The launcher writes the run configuration with Z: paths and
   starts fefw.exe through the detected compatibility runner.

Add to Steam
------------
On Overview press "Add to Steam". Quit Steam first if asked: Steam keeps
shortcuts.vdf in memory and would overwrite the change. The shortcut starts
fefw.exe with Proton, so it works in Desktop Mode and Game Mode.

If Steam asks for a compatibility tool, choose the same Proton the launcher
found. The launcher sets STEAM_COMPAT_DATA_PATH to
~/.local/share/EmblemWeave/proton, so the shortcut can use a different prefix;
saves still live in ~/.config/EmblemWeave/save and are written into the run
configuration before every launch.

Diagnostics
-----------
* ~/.config/EmblemWeave/play/fefw.log is the engine log.
* ~/.config/EmblemWeave/play/fefw.ini is the generated run configuration.
* EMBLEMWEAVE_LINUX_RUNNER overrides the runner, for example:
    EMBLEMWEAVE_LINUX_RUNNER='"/path/Proton - Experimental/proton" waitforexitandrun' ./EmblemWeave

Limitations
-----------
Build the game on Windows (or use a future prebuilt engine artifact): the Linux
launcher does not compile the Windows engine. Native Linux engine support is
Milestone B and is not claimed here. Steam Deck hardware verification is not
implied by a working Linux desktop run.

See docs/LINUX_PORT_STATUS.md in the source repository for the evidence behind
each feature and the list of what is still unverified.
"""


def fail(message: str):
    print(f"package_linux: {message}", file=sys.stderr)
    raise SystemExit(1)


def stage_file(src: Path, dst: Path, mode: int | None = None) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dst)
    if mode is not None:
        dst.chmod(mode)


def copy_tree(src: Path, dst: Path) -> None:
    if not src.is_dir():
        return
    for item in sorted(src.rglob("*")):
        if item.is_dir():
            continue
        rel = item.relative_to(src)
        stage_file(item, dst / rel)


def pack(stage: Path, version: str, out: Path) -> None:
    """Write a deterministic tar.gz with POSIX names and preserved executable bits."""
    epoch = int(os.environ.get("SOURCE_DATE_EPOCH", "1704067200"))
    top = f"EmblemWeave-v{version}-linux-x64"
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w", format=tarfile.PAX_FORMAT) as tar:
        entries = [stage] + sorted(stage.rglob("*"))
        for path in entries:
            rel = path.relative_to(stage).as_posix()
            name = top if rel == "." else f"{top}/{rel}"
            info = tar.gettarinfo(str(path), arcname=name)
            info.uid = info.gid = 0
            info.uname = info.gname = "root"
            info.mtime = epoch
            if info.isfile():
                with path.open("rb") as handle:
                    tar.addfile(info, handle)
            elif info.isdir():
                info.mode = 0o755
                tar.addfile(info)
    with out.open("wb") as handle:
        with gzip.GzipFile(fileobj=handle, mode="wb", mtime=epoch) as gz:
            gz.write(raw.getvalue())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", required=True)
    parser.add_argument("--launcher", required=True, type=Path, help="native Linux EmblemWeave ELF")
    parser.add_argument("--engine", required=True, type=Path, help="engine checkout with a built fefw.exe")
    parser.add_argument("--out-dir", type=Path, default=Path("target/pkg-linux"))
    parser.add_argument("--translator", type=Path, help="optional tools/shaders/prebuilt/win-x64 folder")
    parser.add_argument(
        "--include-caches",
        action="store_true",
        help="ship work/shaders/spirv and work/bc7_cache (hundreds of MB; the runtime can rebuild them)",
    )
    parser.add_argument("--stage-only", action="store_true")
    args = parser.parse_args(argv)

    launcher = args.launcher.resolve()
    engine = args.engine.resolve()
    exe = engine / "game-build" / "fefw" / "build" / "release" / "fefw.exe"
    if not launcher.is_file():
        fail(f"the Linux launcher was not found at {launcher}; build it with `cargo build -p emblemweave --release --target x86_64-unknown-linux-gnu`")
    if not exe.is_file():
        fail(f"no built engine at {exe}. Build the game on Windows and copy the engine checkout, or pass the engine folder that holds it")
    if launcher.read_bytes()[:4] != b"\x7fELF":
        fail(f"{launcher} is not an ELF executable; the launcher must be built for Linux")

    out_dir = args.out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    stage = out_dir / f"EmblemWeave-v{args.version}-linux-x64"
    if stage.exists():
        shutil.rmtree(stage)
    stage.mkdir(parents=True)

    stage_file(launcher, stage / "EmblemWeave", 0o755)

    # The engine binary, its DLLs and the game's fonts. Build directories,
    # .lib/.pdb files and the player's own pipeline cache are not release files.
    release = exe.parent
    for item in sorted(release.iterdir()):
        if item.is_file() and (
            item.name.lower() == "fefw.exe" or item.suffix.lower() in (".dll", ".json")
        ):
            stage_file(item, stage / "engine" / "fefw-recomp" / "game-build" / "fefw" / "build" / "release" / item.name)
    copy_tree(
        release / "fonts",
        stage / "engine" / "fefw-recomp" / "game-build" / "fefw" / "build" / "release" / "fonts",
    )

    # Shader caches are optional: a full Windows build's spirv folder can be
    # well over a gigabyte, and the runtime rebuilds what it needs. ReShade
    # presets are small and are part of the launcher's Graphics page.
    if args.include_caches:
        for rel in ("work/shaders/spirv", "work/bc7_cache"):
            copy_tree(engine / rel, stage / "engine" / "fefw-recomp" / rel)
    copy_tree(engine / "reshade", stage / "engine" / "fefw-recomp" / "reshade")
    for rel in ("runtime/docs/CONFIG.md", "runtime/third_party/renhdrum/renhdrum.dll"):
        src = engine / rel
        if src.is_file():
            stage_file(src, stage / "engine" / "fefw-recomp" / rel)

    if args.translator:
        copy_tree(args.translator.resolve(), stage / "engine" / "fefw-recomp" / "tools" / "shaders" / "prebuilt" / "win-x64")

    # Optional files that live beside the launcher in a Windows install.
    for rel in ("upscalers", "docs"):
        copy_tree(ROOT / rel, stage / rel)
    license_file = ROOT / "LICENSE"
    if license_file.is_file():
        stage_file(license_file, stage / "LICENSE")
    (stage / "README-LINUX.txt").write_text(README.format(version=args.version), encoding="utf-8")

    if args.stage_only:
        print(stage)
        return 0

    archive = out_dir / f"EmblemWeave-v{args.version}-linux-x64.tar.gz"
    pack(stage, args.version, archive)
    result = subprocess.run(
        [
            sys.executable,
            str(VERIFY),
            str(archive),
            "--require",
            f"EmblemWeave-v{args.version}-linux-x64/EmblemWeave",
            "--require",
            f"EmblemWeave-v{args.version}-linux-x64/engine/fefw-recomp/game-build/fefw/build/release/fefw.exe",
            "--require",
            f"EmblemWeave-v{args.version}-linux-x64/README-LINUX.txt",
        ],
        check=False,
    )
    if result.returncode != 0:
        fail(f"archive verification failed for {archive}")
    print(archive)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
