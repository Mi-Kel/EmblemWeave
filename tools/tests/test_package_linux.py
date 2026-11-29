# SPDX-License-Identifier: GPL-3.0-only
"""The Linux package keeps POSIX names, the executable bit and the engine binary."""

import os
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "tools" / "package_linux.py"


class PackageLinuxTests(unittest.TestCase):
    def test_archive_is_posix_and_executable(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            launcher = base / "EmblemWeave"
            launcher.write_bytes(b"\x7fELF" + b"\0" * 60)
            engine = base / "engine"
            release = engine / "game-build" / "fefw" / "build" / "release"
            release.mkdir(parents=True)
            (release / "fefw.exe").write_bytes(b"MZ fake engine")
            (release / "renhdrum.dll").write_bytes(b"MZ fake dll")
            out = base / "out"
            result = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--version",
                    "9.9.9",
                    "--launcher",
                    str(launcher),
                    "--engine",
                    str(engine),
                    "--out-dir",
                    str(out),
                ],
                cwd=ROOT,
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            archive = out / "EmblemWeave-v9.9.9-linux-x64-launcher.tar.gz"
            self.assertTrue(archive.is_file())
            # The download must say it is a launcher: this archive is never a game package.
            self.assertTrue(archive.name.endswith("-linux-x64-launcher.tar.gz"), archive.name)
            with tarfile.open(archive) as tar:
                names = tar.getnames()
                modes = {m.name: m.mode for m in tar.getmembers()}
            self.assertIn("EmblemWeave-v9.9.9-linux-x64/EmblemWeave", names)
            self.assertIn(
                "EmblemWeave-v9.9.9-linux-x64/engine/fefw-recomp/game-build/fefw/build/release/fefw.exe",
                names,
            )
            self.assertFalse(any("\\" in n for n in names), names)
            self.assertTrue(all(not n.startswith("/") for n in names), names)
            self.assertTrue(modes["EmblemWeave-v9.9.9-linux-x64/EmblemWeave"] & 0o111)
            # The Proton Play test ships with the engine-backed archive, exactly once and runnable: the harness's default
            # install folder is the archive root, so `./tools/proton_validation.sh` needs no arguments there.
            harness = "EmblemWeave-v9.9.9-linux-x64/tools/proton_validation.sh"
            self.assertEqual(names.count(harness), 1, names)
            self.assertTrue(modes[harness] & 0o111, oct(modes[harness]))

    def test_launcher_only_archive_says_the_engine_is_missing(self):
        """CI on Linux cannot build the Windows engine; that package must say so."""
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            launcher = base / "EmblemWeave"
            launcher.write_bytes(b"\x7fELF" + b"\0" * 60)
            out = base / "out"
            sums = out / "SHA256SUMS"
            result = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--version",
                    "9.9.9",
                    "--launcher",
                    str(launcher),
                    "--out-dir",
                    str(out),
                    "--sums",
                    str(sums),
                ],
                cwd=ROOT,
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            archive = out / "EmblemWeave-v9.9.9-linux-x64-launcher.tar.gz"
            with tarfile.open(archive) as tar:
                names = tar.getnames()
                readme = tar.extractfile("EmblemWeave-v9.9.9-linux-x64/README-LINUX.txt").read().decode()
            self.assertIn("EmblemWeave-v9.9.9-linux-x64/EmblemWeave", names)
            self.assertFalse(any("fefw.exe" in n for n in names), names)
            # No engine, so no Play test: the harness is only useful where the game can start.
            self.assertFalse(any("proton_validation.sh" in n for n in names), names)
            self.assertIn("The Windows engine is not in this archive", readme)
            # The checksum file must name the artefact and its real digest.
            digest, name = sums.read_text(encoding="utf-8").split()
            self.assertEqual(name, archive.name)
            import hashlib

            self.assertEqual(digest, hashlib.sha256(archive.read_bytes()).hexdigest())


if __name__ == "__main__":
    unittest.main()
