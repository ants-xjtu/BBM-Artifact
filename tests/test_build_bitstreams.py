"""Exercise the standalone bitstream builder without Vivado or board access."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import build_bitstreams as builder


class BitstreamTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = self.root / "fpga"
        self.destination = self.root / "bitstreams/scenario-1/bbm/rebuild"
        self.enterContext(patch.object(builder.run, "ROOT", self.root))

    def cli(self, *args, status=0):
        output = StringIO()
        with patch("sys.argv", ["build_bitstreams.py", *args]), \
                redirect_stdout(output), redirect_stderr(output):
            try:
                builder.main()
                code = 0
            except SystemExit as exc:
                code = exc.code
        self.assertEqual(code, status, output.getvalue())
        return output.getvalue()

    def test_preview_matches_all_pins_and_supports_one_method(self):
        with patch("subprocess.run") as execute:
            plan = self.cli("--dry-run")
            self.assertEqual(plan.count("make all"), 15)
            for case, methods in builder.VARIANTS.items():
                for method, variant in methods.items():
                    self.assertIn(f"{variant['commit']}: make all -> "
                                  f"{self.root}/bitstreams/{case}/{method}/rebuild/hb_switch.{{bit,ltx}}", plan)
            plan = self.cli("--case", "scenario-3", "--method", "route-admin", "--dry-run")
            self.assertEqual(plan.count("make all"), 1)
            self.assertIn("scenario-3/route-admin/rebuild/", plan)
            self.cli("--method", "dt", status=2)
            self.cli("--case", "scenario-2", "--method", "route-admin", status=2)
            execute.assert_not_called()
        self.assertEqual(list(self.root.iterdir()), [])

    def test_force_option_is_removed(self):
        self.assertNotIn("--force", self.cli("--help"))
        self.assertIn("unrecognized arguments: --force", self.cli("--force", status=2))

    def git(self, *args):
        return subprocess.check_output(
            ["git", "-c", "user.name=Test", "-c", "user.email=test@example.org",
             "-c", "commit.gpgSign=false", *args], cwd=self.source, text=True
        ).strip()

    def revision(self, probes="cp fpga/hb_switch.bit fpga/hb_switch.ltx"):
        if not self.source.exists():
            self.source.mkdir()
            self.git("init", "-q")
        (self.source / "Makefile").write_text(
            "all:\n\t@mkdir -p fpga\n\t@git rev-parse HEAD > fpga/hb_switch.bit\n"
            f"\t@{probes}\n"
        )
        self.git("add", "Makefile")
        self.git("commit", "-qm", "🧪 test: configure FPGA fixture")
        return self.git("rev-parse", "HEAD")

    def test_retry_incomplete_pair_and_skip_completed_build(self):
        pinned = self.revision()
        incomplete = self.revision("touch fpga/hb_switch.ltx")
        failed = self.revision("exit 1")
        makefile = self.source / "Makefile"
        makefile.write_text("local edits")
        self.destination.mkdir(parents=True)
        (self.destination / ".gitkeep").touch()
        (self.destination / "hb_switch.bit").write_text("orphan")
        args = ("--case", "scenario-1", "--method", "bbm")
        variant = {"commit": pinned}
        with patch.dict(builder.VARIANTS["scenario-1"], bbm=variant), \
                patch("shutil.which", return_value=True):
            for commit, error in ((incomplete, "nonempty"), (failed, "Build failed")):
                variant["commit"] = commit
                self.assertIn(error, self.cli(*args, status=1))
                self.assertEqual((self.destination / "hb_switch.bit").read_text(), "orphan")
                self.assertFalse((self.destination / "hb_switch.ltx").exists())
            variant["commit"] = pinned
            self.cli(*args)
            for name in builder.PAIR:
                self.assertEqual((self.destination / name).read_text().strip(), pinned)
            with patch("subprocess.run") as execute:
                self.assertIn("Skipping", self.cli(*args))
                execute.assert_not_called()
        self.assertEqual({p.name for p in self.destination.iterdir()}, {".gitkeep", *builder.PAIR})
        self.assertEqual(self.git("rev-parse", "HEAD"), failed)
        self.assertEqual(makefile.read_text(), "local edits")

    def test_local_builds_ignore_and_preserve_reviewer_files(self):
        prebuild = self.destination.parent / "prebuild"
        prebuild.mkdir(parents=True)
        for name in builder.PAIR:
            (prebuild / name).write_text("reviewer " + name)
        args = ("--case", "scenario-1", "--method", "bbm")
        pinned = self.revision()
        with patch.dict(builder.VARIANTS["scenario-1"]["bbm"], commit=pinned), \
                patch("shutil.which", return_value=True):
            self.assertIn(f"make all -> {self.destination}/", self.cli(*args, "--dry-run"))
            self.cli(*args)
            (self.destination / "hb_switch.bit").write_text("stale")
            (self.destination / "hb_switch.ltx").write_bytes(b"")
            self.cli(*args)
        for name in builder.PAIR:
            self.assertEqual((prebuild / name).read_text(), "reviewer " + name)
            self.assertEqual((self.destination / name).read_text().strip(), pinned)

    def test_missing_later_revision_stops_before_any_build(self):
        methods = {"bbm": {"commit": self.revision()}, "dt": {"commit": "0" * 40}}
        with patch.object(builder, "VARIANTS", {"scenario-1": methods}), \
                patch.object(builder, "build") as build:
            self.assertIn("fetch origin", self.cli(status=1))
            build.assert_not_called()
        self.assertFalse(self.destination.exists())

    def test_second_move_failure_restores_both_old_files(self):
        images = self.root / "images"
        images.mkdir()
        (images / builder.PAIR[0]).write_text("new")
        self.destination.mkdir(parents=True)
        for name in builder.PAIR:
            (self.destination / name).write_text("old " + name)
        with self.assertRaises(FileNotFoundError):
            builder.publish(images, self.destination, self.root / "backup")
        for name in builder.PAIR:
            self.assertEqual((self.destination / name).read_text(), "old " + name)


if __name__ == "__main__":
    unittest.main()
