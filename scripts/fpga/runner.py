"""Collect raw FPGA probes and send each plotter its selected native CSVs."""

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
from .measurements import signals_for, tables_for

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


def check_output(raw, outputs):
    # Old checkouts can contain links to historical captures, including individual CSVs.
    for path in (raw, *outputs):
        if path.resolve() != path or (path.exists() and not path.is_dir()):
            raise ValueError(f"Expected a regular FPGA output directory: {path}")
    for directory, names in outputs.items():
        for name in names:
            table = directory / name
            if table.is_symlink() or (table.exists() and not table.is_file()):
                raise ValueError(f"Expected a regular FPGA output file: {table}")
            if table.exists() and not raw.is_dir() and not (directory / "run").is_dir():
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
        directory = root / "fpga/results" / ("crosscheck" if crosscheck else case)
        for method in methods or VARIANTS[case]:
            if method not in VARIANTS[case]:
                raise ValueError(f"Unknown FPGA method for {case}: {method}")
            raw = directory / method / "run"
            if crosscheck and process_only and not raw.exists():
                # Previously the comparison stored its raw probes beside the decoded tables.
                legacy = root / "results" / CROSSCHECK / "fpga" / method / "run"
                if legacy.is_dir():
                    raw = legacy
            images = root / "bitstreams" / case / method / image_source
            tables = tables_for(case, method, scope)
            signals = signals_for(case, method, tables)
            outputs = {root / "results" / path: names for path, names in tables.items()}
            if not dry_run:
                check_output(raw, outputs)
                if process_only:
                    check_files(raw, (f"{signal}.csv" for signal in signals))
                else:
                    check_files(images, PAIR)
            jobs.append((images, raw, signals, outputs))

    if not dry_run:
        if not (runtime / "post-process.sh").is_file():
            raise FileNotFoundError("Initialize the FPGA scripts with git submodule update --init -- fpga "
                                    "or provide bitstreams/runtime/")
        if not process_only:
            check_files(runtime, ("run.sh", "hbswitch_dbg.tcl"))
            if not shutil.which("vivado"):
                raise FileNotFoundError("Set up Vivado on PATH before running FPGA experiments")

    count = 0 if process_only else sum(len(signals) for _, _, signals, _ in jobs)
    print(f"FPGA: {count} ILA captures required.", flush=True)
    for images, raw, signals, outputs in jobs:
        if stop is not None and stop.is_set():
            return
        if not process_only:
            run_script(runtime, dry_run, "run.sh", "-o", raw, "--image-dir", images, *signals)
        args = ["-i", raw]
        for directory, names in outputs.items():
            args.extend(["-o", directory, "-f", ",".join(names)])
        run_script(runtime, dry_run, "post-process.sh", *args)
        if not dry_run:
            for directory, names in outputs.items():
                check_files(directory, names)
