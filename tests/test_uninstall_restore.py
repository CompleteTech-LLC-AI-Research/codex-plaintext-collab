"""Exercise the uninstaller with inert stand-in files."""
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest


UNINSTALL = Path(__file__).resolve().parents[1] / "scripts" / "uninstall.sh"


def make_release(releases, version):
    release = releases / version
    bin_dir = release / "bin"
    bin_dir.mkdir(parents=True)
    (bin_dir / "codex").write_text("existing file\n")
    (bin_dir / "codex.orig").write_text("original file\n")
    (release / ".plaintext-collab-patched").touch()
    return release


class RestoreTests(unittest.TestCase):
    def test_failed_restore_preserves_backup_and_allows_retry(self):
        for operation in ("install", "mv"):
            with self.subTest(operation=operation), TemporaryDirectory() as folder:
                fake_home = Path(folder) / "configured"
                releases = fake_home / "packages" / "standalone" / "releases"
                failed = make_release(releases, "1.0.0")
                healthy = make_release(releases, "2.0.0") if operation == "mv" else None
                if healthy is None:
                    (releases.parent / "current").symlink_to(failed, target_is_directory=True)
                shims = Path(folder) / "commands"
                shims.mkdir()
                shim = shims / operation
                real_command = shutil.which(operation)
                self.assertIsNotNone(real_command)
                shim.write_text(
                    '#!/usr/bin/env bash\n'
                    'case "$*" in *"/1.0.0/bin/.codex.restore."*) exit 1 ;; esac\n'
                    f'exec "{real_command}" "$@"\n'
                )
                shim.chmod(0o755)
                args = ["bash", str(UNINSTALL), "--codex-home", str(fake_home), "--quiet"]
                if healthy:
                    args.append("--all")
                result = subprocess.run(
                    args, env={**os.environ, "PATH": str(shims) + os.pathsep + os.environ["PATH"]},
                    capture_output=True, text=True,
                )
                self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual((failed / "bin" / "codex").read_text(), "existing file\n")
                self.assertEqual((failed / "bin" / "codex.orig").read_text(), "original file\n")
                self.assertTrue((failed / ".plaintext-collab-patched").exists())
                self.assertEqual(list((failed / "bin").glob(".codex.restore.*")), [])
                if healthy:
                    self.assertEqual((healthy / "bin" / "codex").read_text(), "original file\n")

                subprocess.run(args, check=True, capture_output=True)
                self.assertEqual((failed / "bin" / "codex").read_text(), "original file\n")
                self.assertFalse((failed / "bin" / "codex.orig").exists())
                self.assertFalse((failed / ".plaintext-collab-patched").exists())


if __name__ == "__main__":
    unittest.main()
