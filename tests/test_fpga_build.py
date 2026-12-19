"""Exercise pinned FPGA builds with a small local Git repository and Makefile."""

from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts.fpga.build import build_bitstream


class FpgaBuildTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.source = Path(tmp.name) / "source"
        self.source.mkdir()
        self.builds = Path(tmp.name) / "builds"
        self.builds.mkdir()
        self.enterContext(patch("tempfile.tempdir", str(self.builds)))
        self.git("init", "-q")

    def tearDown(self):
        self.assertEqual(list(self.builds.iterdir()), [])

    def git(self, *args):
        return subprocess.check_output(
            ["git", "-c", "user.name=Test", "-c", "user.email=test@example.org",
             "-c", "commit.gpgSign=false", *args], cwd=self.source, text=True
        ).strip()

    def revision(self, last_step="echo probes > fpga/hb_switch.ltx"):
        (self.source / "Makefile").write_text(
            "all:\n\tmkdir -p fpga\n\techo image > fpga/hb_switch.bit\n"
            f"\t{last_step}\n"
        )
        self.git("add", "Makefile")
        self.git("commit", "-qm", "🧪 test: configure fixture build")
        return self.git("rev-parse", "HEAD")

    def test_pinned_build_is_temporary_and_preserves_current_checkout(self):
        pinned = self.revision()
        current = self.revision("false")
        (self.source / "Makefile").write_text("uncommitted changes")
        with build_bitstream(self.source, pinned) as images:
            self.assertIn(self.builds, images.parents)
            self.assertEqual((images / "hb_switch.bit").read_text(), "image\n")
            self.assertEqual((images / "hb_switch.ltx").read_text(), "probes\n")
        self.assertFalse(images.exists())
        self.assertEqual(self.git("rev-parse", "HEAD"), current)
        self.assertEqual((self.source / "Makefile").read_text(), "uncommitted changes")
        self.assertFalse((self.source / "fpga").exists())

    def test_unavailable_revision_does_not_start_a_build(self):
        for rev, error, message in (("HEAD", ValueError, "full FPGA commit"),
                                    ("0" * 40, FileNotFoundError, "fetch origin")):
            with self.subTest(rev=rev):
                with self.assertRaisesRegex(error, message), build_bitstream(self.source, rev):
                    self.fail("Accepted an invalid revision")

    def test_capture_failure_removes_temporary_build(self):
        revision = self.revision()
        with self.assertRaisesRegex(RuntimeError, "capture failed"):
            with build_bitstream(self.source, revision) as images:
                self.assertTrue((images / "hb_switch.bit").is_file())
                raise RuntimeError("capture failed")
        self.assertFalse(images.exists())

    def test_failed_or_incomplete_build_is_removed_before_capture(self):
        for command, error in (("false", subprocess.CalledProcessError),
                               ("true", FileNotFoundError),
                               ("touch fpga/hb_switch.ltx", FileNotFoundError),
                               ("ln -s hb_switch.bit fpga/hb_switch.ltx", FileNotFoundError)):
            with self.subTest(command=command):
                revision = self.revision(command)
                with self.assertRaises(error), build_bitstream(self.source, revision):
                    self.fail("Accepted an incomplete build")


if __name__ == "__main__":
    unittest.main()
