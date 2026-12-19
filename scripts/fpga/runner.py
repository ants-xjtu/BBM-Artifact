"""Run the native FPGA scripts in a separate output directory for each method."""

import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys

from ..appendix.crosscheck.config import CROSSCHECK_METHODS
from ..layout import CROSSCHECK
from .measurements import decoded_files, signals_for

VARIANTS = json.loads(Path(__file__).with_name("variants.json").read_text(encoding="utf-8"))
IMAGE_SOURCES = ("prebuild", "rebuild")
PAIR = ("hb_switch.bit", "hb_switch.ltx")


def check_files(directory, names):
    for name in names:
        path = directory / name
        if not path.is_file() or not path.stat().st_size:
            raise FileNotFoundError(f"Missing or empty FPGA file: {path}")


def runtime_directory(root, dry_run):
    """Prefer the checkout. Verify the optional prebuilt bundle before executing it."""
    source = root / "fpga"
    bundled = root / "bitstreams/runtime"
    if (source / "post-process.sh").is_file() or not (bundled / "post-process.sh").is_file():
        return source
    if not dry_run:
        for line in Path(__file__).with_name("runtime.sha256").read_text().splitlines():
            digest, name = line.split()
            with (bundled / name).open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                    raise ValueError(f"FPGA runtime checksum mismatch: {bundled / name}")
    return bundled


def check_output(directory):
    # Old checkouts can contain links to historical captures, including individual CSVs.
    for path in (directory, directory / "run"):
        if path.resolve() != path or (path.exists() and not path.is_dir()):
            raise ValueError(f"Expected a regular FPGA output directory: {path}")
        for table in path.glob("*.csv"):
            if table.is_symlink() or not table.is_file():
                raise ValueError(f"Expected a regular FPGA output file: {table}")
    if not (directory / "run").is_dir() and any(directory.glob("*.csv")):
        raise ValueError(f"Move the existing FPGA exports aside before capturing in {directory}")


def run_script(runtime, dry_run, script, *args):
    command = ["bash", str(runtime / script), *map(str, args)]
    print("  " + shlex.join(command), flush=True)
    if not dry_run:
        # post-process.sh invokes python. Keep it in the caller's environment.
        env = os.environ.copy()
        env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env["PATH"]
        subprocess.run(command, cwd=runtime, env=env, check=True)


def run_fpga(root, cases, *, dry_run=False, process_only=False, methods=None,
             crosscheck=False, image_source="prebuild", scope="fpga", stop=None):
    """Check the whole batch before programming the board, then run one method at a time."""
    if scope not in ("main", "fpga"):
        raise ValueError(f"Unknown FPGA scope: {scope}")
    if crosscheck:
        if tuple(cases) != ("scenario-2",) or (methods and tuple(methods) != CROSSCHECK_METHODS):
            raise ValueError("FPGA crosscheck requires scenario-2/bbm and scenario-2/dt")
        methods = CROSSCHECK_METHODS
        scope = "crosscheck"
    if image_source not in IMAGE_SOURCES:
        raise ValueError(f"Unknown FPGA image source: {image_source}")

    runtime = runtime_directory(root, dry_run)
    jobs = []
    for case in cases:
        directory = (root / "results" / CROSSCHECK / "fpga" if crosscheck
                     else root / "fpga/results" / case)
        for method in methods or VARIANTS[case]:
            if method not in VARIANTS[case]:
                raise ValueError(f"Unknown FPGA method for {case}: {method}")
            output = directory / method
            images = root / "bitstreams" / case / method / image_source
            signals = signals_for(case, method, scope)
            if not dry_run:
                check_output(output)
                if process_only:
                    check_files(output / "run", (f"{signal}.csv" for signal in signals))
                else:
                    check_files(images, PAIR)
            jobs.append((images, output, signals))

    if not dry_run:
        if not (runtime / "post-process.sh").is_file():
            raise FileNotFoundError("Initialize the FPGA scripts with git submodule update --init -- fpga "
                                    "or provide bitstreams/runtime/")
        if not process_only:
            check_files(runtime, ("run.sh", "hbswitch_dbg.tcl"))
            if not shutil.which("vivado"):
                raise FileNotFoundError("Set up Vivado on PATH before running FPGA experiments")

    count = 0 if process_only else sum(len(signals) for _, _, signals in jobs)
    print(f"FPGA: {count} ILA captures required.", flush=True)
    for images, output, signals in jobs:
        if stop is not None and stop.is_set():
            return
        raw = output / "run"
        if not process_only:
            run_script(runtime, dry_run, "run.sh", "-o", raw, "--image-dir", images, *signals)
        run_script(runtime, dry_run, "post-process.sh", "-i", raw, "-o", output)
        if not dry_run:
            check_files(output, decoded_files(signals))
