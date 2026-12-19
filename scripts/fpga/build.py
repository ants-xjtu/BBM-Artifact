"""Build one pinned FPGA design without changing the source checkout."""

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory


@contextmanager
def build_bitstream(source: Path, commit: str) -> Iterator[Path]:
    """Keep the temporary checkout and its .bit/.ltx pair alive only for capture."""
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError(f"Expected a full FPGA commit SHA, got {commit!r}")
    if not (source / ".git").exists():
        raise FileNotFoundError("Initialize the FPGA sources with git submodule update --init -- fpga")
    if subprocess.run(["git", "-C", source, "cat-file", "-e", f"{commit}^{{commit}}"],
                      stderr=subprocess.DEVNULL).returncode:
        raise FileNotFoundError(f"Missing FPGA commit {commit}. Fetch the FPGA branches with "
                                f"git -C {source} fetch origin")
    results = source / "results"
    results.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix=".build-", dir=results) as tmp:
        checkout = Path(tmp)
        subprocess.run(["git", "clone", "--local", "--no-hardlinks", "--no-checkout",
                        source, checkout], check=True)
        subprocess.run(["git", "checkout", "--detach", commit], cwd=checkout, check=True)
        subprocess.run(["make", "all"], cwd=checkout, check=True)

        images = checkout / "fpga"
        for ext in ("bit", "ltx"):
            artifact = images / f"hb_switch.{ext}"
            if not artifact.is_file() or artifact.is_symlink() or not artifact.stat().st_size:
                raise FileNotFoundError(f"FPGA build {commit} produced no usable {artifact.name}")
        yield images
