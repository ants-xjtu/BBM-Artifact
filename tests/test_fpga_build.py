"""Exercise pinned FPGA builds with a small local Git repository and Makefile."""

from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from scripts.fpga.build import build_bitstream


class FpgaBuildTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.source = Path(tmp.name) / "source"
        self.source.mkdir()
        self.output = Path(tmp.name) / "bitstreams/scenario-1/bbm"
        self.git("init", "-q")
        self.bit = self.output / "hb_switch.bit"
        self.ltx = self.output / "hb_switch.ltx"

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

    def test_pinned_build_preserves_current_checkout_and_replaces_both_outputs(self):
        pinned = self.revision()
        current = self.revision("false")
        (self.source / "Makefile").write_text("uncommitted changes")
        self.output.mkdir(parents=True)
        self.bit.write_text("previous image")
        self.ltx.write_text("previous probes")
        note = self.output / "notes.txt"
        note.write_text("keep")
        build_bitstream(self.source, pinned, self.output)
        self.assertEqual(self.bit.read_text(), "image\n")
        self.assertEqual(self.ltx.read_text(), "probes\n")
        self.assertEqual(note.read_text(), "keep")
        self.assertEqual(self.git("rev-parse", "HEAD"), current)
        self.assertEqual((self.source / "Makefile").read_text(), "uncommitted changes")
        self.assertFalse((self.source / "fpga").exists())

    def test_unavailable_revision_does_not_start_a_build(self):
        with self.assertRaisesRegex(ValueError, "full FPGA commit"):
            build_bitstream(self.source, "HEAD", self.output)
        with self.assertRaisesRegex(FileNotFoundError, "fetch origin"):
            build_bitstream(self.source, "0" * 40, self.output)
        self.assertFalse(self.output.exists())

    def test_failed_probe_install_rolls_back_image(self):
        revision = self.revision()
        self.ltx.mkdir(parents=True)
        self.bit.write_text("previous image")
        with self.assertRaises(IsADirectoryError):
            build_bitstream(self.source, revision, self.output)
        self.assertEqual(self.bit.read_text(), "previous image")
        self.assertTrue(self.ltx.is_dir())

    def test_failed_or_incomplete_build_preserves_the_previous_pair(self):
        self.output.mkdir(parents=True)
        self.bit.write_text("previous image")
        self.ltx.write_text("previous probes")
        for command, error in (("false", subprocess.CalledProcessError),
                               ("true", FileNotFoundError),
                               ("touch fpga/hb_switch.ltx", FileNotFoundError)):
            with self.subTest(command=command):
                revision = self.revision(command)
                with self.assertRaises(error):
                    build_bitstream(self.source, revision, self.output)
                self.assertEqual(self.bit.read_text(), "previous image")
                self.assertEqual(self.ltx.read_text(), "previous probes")


if __name__ == "__main__":
    unittest.main()
