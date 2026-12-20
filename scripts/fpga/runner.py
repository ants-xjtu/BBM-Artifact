"""Collect raw FPGA probes and send each plotter its selected native CSVs."""

import hashlib
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys

from ..appendix.crosscheck.config import CROSSCHECK_METHODS
from ..layout import CROSSCHECK, FPGA_SUPPLEMENT, PORT_SUMMARY, check_table_path
from .measurements import PORTS, signals_for, tables_for

VARIANTS = json.loads(Path(__file__).with_name("variants.json").read_text(encoding="utf-8"))
IMAGE_SOURCES = ("prebuild", "rebuild")
PAIR = ("hb_switch.bit", "hb_switch.ltx")


def check_files(directory, names, *, measurements=True):
    for name in names:
        path = directory / name
        if measurements:
            check_table_path(path)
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


def protect_capture(raw, outputs):
    # run.sh replaces the CSVs here. Older checkouts linked this directory to saved runs.
    if raw.resolve() != raw or (raw.exists() and not raw.is_dir()):
        raise ValueError(f"Expected a regular FPGA output directory: {raw}")
    if raw.is_dir():
        return
    # Leave standalone exports alone when there is no corresponding capture to replace.
    for directory, names in outputs.items():
        if not (directory / "run").is_dir():
            for name in names:
                if (directory / name).exists():
                    raise ValueError(f"Move the existing FPGA export aside before capturing: {directory / name}")


def run_script(runtime, dry_run, script, *args):
    command = ["bash", str(runtime / script), *map(str, args)]
    print("  " + shlex.join(command), flush=True)
    if not dry_run:
        # post-process.sh invokes python. Keep it in the caller's environment.
        env = os.environ.copy()
        env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env["PATH"]
        subprocess.run(command, cwd=runtime, env=env, check=True)


def summarize_ports(target, case, methods, dry_run):
    if dry_run:
        print(f"  Write {target} when all methods have port measurements.", flush=True)
        return

    # A single-method refresh can reuse the other methods from this scenario.
    pending = []
    for method in VARIANTS[case]:
        try:
            check_files(target.parent / method, PORTS)
        except FileNotFoundError:
            if not methods or method in methods:
                raise
            pending.append(method)
    if pending:
        print(f"  Deferring {target}. Missing port measurements for {', '.join(pending)}.", flush=True)
        return

    from ..common.fpga.summarize import write_port_summary

    write_port_summary(target, case)
    print(f"  Wrote {target}", flush=True)


def run_fpga(root, cases, *, dry_run=False, process_only=False, methods=None,
             crosscheck=False, image_source="prebuild", scope="fpga", stop=None):
    """Check the whole batch before programming the board, then run one method at a time."""
    if crosscheck:
        methods = CROSSCHECK_METHODS
        scope = "crosscheck"

    runtime = runtime_directory(root, dry_run)
    jobs = {}
    count = 0
    for case in cases:
        jobs[case] = []
        selected = methods or VARIANTS[case]
        directory = root / "fpga/results" / ("crosscheck" if crosscheck else case)
        if scope == "fpga" and not dry_run:
            supplement = root / "results" / FPGA_SUPPLEMENT / case
            check_table_path(supplement / PORT_SUMMARY)
            # Selected methods are checked with the other decoder destinations below.
            for method in VARIANTS[case].keys() - set(selected):
                for name in PORTS:
                    check_table_path(supplement / method / name)
        for method in selected:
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
                for destination, names in outputs.items():
                    for name in names:
                        check_table_path(destination / name)
                if process_only:
                    # A partial set of per-port probes can still decode to a single table.
                    check_files(raw, (f"{signal}.csv" for signal in signals))
                else:
                    protect_capture(raw, outputs)
                    check_files(images, PAIR, measurements=False)
                    # The checksummed fallback bundle predates automatic VIO map selection.
                    if runtime == root / "bitstreams/runtime" and (
                        b"vio_stats_v" in (images / "hb_switch.ltx").read_bytes()
                    ):
                        raise ValueError(f"{images} uses a newer probe map. Use the updated fpga/ "
                                         "capture scripts for this image.")
            jobs[case].append((images, raw, signals, outputs))
            if not process_only:
                count += len(signals)

    if not dry_run and not (runtime / "post-process.sh").is_file():
        raise FileNotFoundError("Initialize the FPGA scripts with git submodule update --init -- fpga "
                                "or provide bitstreams/runtime/")

    print(f"FPGA: {count} ILA captures required.", flush=True)
    for case, batch in jobs.items():
        summary = root / "results" / FPGA_SUPPLEMENT / case / PORT_SUMMARY
        for index, (images, raw, signals, outputs) in enumerate(batch):
            if stop is not None and stop.is_set():
                return
            if not process_only:
                run_script(runtime, dry_run, "run.sh", "-o", raw, "--image-dir", images, *signals)
            if scope == "fpga" and not dry_run and index == 0:
                # Decoding replaces the source CSVs even if a later method fails.
                summary.unlink(missing_ok=True)
            args = ["-i", raw]
            for directory, names in outputs.items():
                args.extend(["-o", directory, "-f", ",".join(names)])
            run_script(runtime, dry_run, "post-process.sh", *args)
        if scope == "fpga":
            summarize_ports(summary, case, methods, dry_run)
