"""Build one pinned FPGA design without changing the source checkout."""

from contextlib import ExitStack
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory


def build_bitstream(source: Path, commit: str, destination: Path) -> None:
    """Build a fresh .bit/.ltx pair and preserve the previous pair on failure."""
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError(f"Expected a full FPGA commit SHA, got {commit!r}")
    if not (source / ".git").exists():
        raise FileNotFoundError("Initialize the FPGA sources with git submodule update --init -- fpga")
    if subprocess.run(["git", "-C", source, "cat-file", "-e", f"{commit}^{{commit}}"],
                      stderr=subprocess.DEVNULL).returncode:
        raise FileNotFoundError(f"Missing FPGA commit {commit}. Fetch the FPGA branches with "
                                f"git -C {source} fetch origin")
    if destination.is_symlink():
        raise ValueError(f"Refusing to replace bitstreams through a symlink: {destination}")

    # Keep the clone and output files on one filesystem for the final renames.
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".build-", dir=destination.parent) as tmp:
        checkout = Path(tmp) / "src"
        subprocess.run(["git", "clone", "--local", "--no-hardlinks", "--no-checkout",
                        source, checkout], check=True)
        subprocess.run(["git", "checkout", "--detach", commit], cwd=checkout, check=True)
        subprocess.run(["make", "all"], cwd=checkout, check=True)

        artifacts = [checkout / "fpga" / f"hb_switch.{ext}" for ext in ("bit", "ltx")]
        for artifact in artifacts:
            if not artifact.is_file() or artifact.is_symlink() or not artifact.stat().st_size:
                raise FileNotFoundError(f"FPGA build {commit} produced no usable {artifact.name}")

        # Move both old files aside first so a partial update cannot mix builds.
        destination.mkdir(exist_ok=True)
        with ExitStack() as rollback:
            for artifact in artifacts:
                target = destination / artifact.name
                if target.is_file() or target.is_symlink():
                    backup = target.replace(Path(tmp) / artifact.name)
                    rollback.callback(backup.replace, target)
            for artifact in artifacts:
                target = artifact.replace(destination / artifact.name)
                rollback.callback(target.unlink)
            rollback.pop_all()
