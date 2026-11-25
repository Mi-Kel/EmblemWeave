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
            archive = out / "EmblemWeave-v9.9.9-linux-x64.tar.gz"
            self.assertTrue(archive.is_file())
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


if __name__ == "__main__":
    unittest.main()
