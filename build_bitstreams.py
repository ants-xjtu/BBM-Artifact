#!/usr/bin/env python3
"""Rebuild every selected FPGA bitstream and debug probe file from its pinned commit."""

import argparse
from contextlib import nullcontext
from pathlib import Path
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
import json
from tempfile import TemporaryDirectory

import run
from scripts.experiments.fpga.runner import VARIANTS, add_image_argument

PAIR = ("hb_switch.bit", "hb_switch.ltx")


def complete(directory):
    for name in PAIR:
        path = directory / name
        if path.is_symlink() or not path.is_file() or not path.stat().st_size:
            return False
    return True


def preflight(source, builds):
    """Check every requested revision before starting the first long build."""
    if not (source / ".git").exists():
        raise FileNotFoundError("Initialize the FPGA sources with git submodule update --init -- fpga")
    for destination, commit in builds:
        if not re.fullmatch(r"[0-9a-f]{40}", commit):
            raise ValueError(f"Expected a full FPGA commit SHA for {destination}, got {commit!r}")
        if subprocess.run(["git", "cat-file", "-e", f"{commit}^{{commit}}"], cwd=source,
                          stderr=subprocess.DEVNULL).returncode:
            raise FileNotFoundError(f"Missing FPGA commit {commit} for {destination}. "
                                    f"Fetch it with git -C fpga fetch origin {commit}")
        if destination.resolve() != destination:
            raise ValueError(f"Refusing to build through a linked directory: {destination}")
        for name in PAIR:
            target = destination / name
            if target.is_symlink() or (target.exists() and not target.is_file()):
                raise ValueError(f"Expected a regular file at {target}")
    for tool in ("make", "vivado"):
        if not shutil.which(tool):
            raise FileNotFoundError(f"Set up {tool} on PATH before building FPGA bitstreams")


def publish(images, destination, backup):
    """Keep the old pair until both outputs are ready and roll back failed moves."""
    backup.mkdir()
    installed = []
    try:
        for name in PAIR:
            target = destination / name
            if target.exists():
                target.replace(backup / name)
        for name in PAIR:
            target = destination / name
            (images / name).replace(target)
            installed.append(target)
    except (OSError, KeyboardInterrupt):
        for target in installed:
            target.unlink()
        for previous in backup.iterdir():
            previous.replace(destination / previous.name)
        raise


def preserve_reports(run_dir, destination, commit, vivado_run_dir, vivado_jobs):
    """Copy the latest implementation timing and resource reports beside the image."""
    candidates = []
    if run_dir.is_dir():
        for path in run_dir.rglob("*"):
            if not path.is_file() or path.suffix.lower() not in {".rpt", ".rpx"}:
                continue
            name = path.name.lower()
            if any(token in name for token in (
                    "timing", "utilization", "resource", "clock", "route_status",
                    "drc", "methodology", "power", "bus_skew")):
                candidates.append(path)
    report_dir = destination / "reports"
    report_dir.mkdir(parents=True, exist_ok=True)
    for old in report_dir.rglob("*"):
        if old.is_file():
            old.unlink()
    for source in candidates:
        relative = source.relative_to(run_dir)
        target = report_dir / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    (report_dir / "build_meta.json").write_text(json.dumps({
        "commit": commit,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "report_count": len(candidates),
        "vivado_run_dir": str(vivado_run_dir),
        "vivado_jobs": vivado_jobs,
    }, indent=2) + "\n", encoding="utf-8")
    if not candidates:
        raise FileNotFoundError(f"No timing/resource reports found below {run_dir} for {destination}")


def install_flow_makefile(source, checkout):
    """Use the working-tree flow file while keeping the pinned RTL revision."""
    source_makefile = source / "common" / "vivado.mk"
    checkout_makefile = checkout / "common" / "vivado.mk"
    shutil.copy2(source_makefile, checkout_makefile)


def build(source, destination, commit, vivado_jobs):
    destination.mkdir(parents=True, exist_ok=True)
    vivado_run_dir = destination.resolve() / "vivado-runs"
    if vivado_run_dir.is_symlink() or (vivado_run_dir.exists() and not vivado_run_dir.is_dir()):
        raise ValueError(f"Expected a regular directory at {vivado_run_dir}")
    if vivado_run_dir.is_dir():
        shutil.rmtree(vivado_run_dir)
    # Keep the checkout on the destination filesystem so publication uses renames.
    with TemporaryDirectory(prefix=".build-", dir=destination) as tmp:
        checkout = Path(tmp) / "source"
        subprocess.run(["git", "clone", "--quiet", "--local", "--no-hardlinks",
                        "--no-checkout", source, checkout], check=True)
        subprocess.run(["git", "checkout", "--quiet", "--detach", commit], cwd=checkout, check=True)
        install_flow_makefile(source, checkout)
        build_log = checkout / "build.log"
        try:
            with build_log.open("w", encoding="utf-8") as log:
                subprocess.run(["make", f"VIVADO_RUN_DIR={vivado_run_dir}",
                                f"VIVADO_JOBS={vivado_jobs}",
                                "all"],
                               cwd=checkout, check=True,
                               stdout=log, stderr=subprocess.STDOUT)
        except subprocess.CalledProcessError as exc:
            try:
                preserve_reports(vivado_run_dir, destination, commit,
                                 vivado_run_dir, vivado_jobs)
            except FileNotFoundError:
                destination.joinpath("reports").mkdir(parents=True, exist_ok=True)
            if build_log.is_file():
                shutil.copy2(build_log, destination / "reports" / "build.log")
            raise RuntimeError(f"Build failed for {destination} at {commit}: {exc}. "
                               f"See {destination / 'reports' / 'build.log'}") from exc
        images = checkout / "fpga"
        if not complete(images):
            raise FileNotFoundError(f"FPGA build {commit} did not produce a nonempty {PAIR[0]} "
                                    f"and {PAIR[1]} for {destination}")
        publish(images, destination, Path(tmp) / "previous")
        preserve_reports(vivado_run_dir, destination, commit,
                         vivado_run_dir, vivado_jobs)
        if build_log.is_file():
            shutil.copy2(build_log, destination / "reports" / "build.log")


def build_selected(args):
    source = run.ROOT / "fpga"
    builds = []
    cases = (args.case,) if args.case else VARIANTS
    for case in cases:
        methods = (args.method,) if args.method else VARIANTS[case]
        for method in methods:
            variant = VARIANTS[case][method]
            destination = run.ROOT / "bitstreams" / case / method / args.fpga_images
            builds.append((destination, variant["commit"]))
            if args.dry_run:
                print(f"{variant['branch']} @ {variant['commit']}: make all -> "
                      f"{destination}/hb_switch.{{bit,ltx}}; "
                      f"Vivado runs -> {destination / 'vivado-runs'}; "
                      f"jobs={args.jobs}")
    if args.dry_run:
        return

    preflight(source, builds)
    for index, (destination, commit) in enumerate(builds, 1):
        print(f"[{index}/{len(builds)}] {commit}: make all -> {destination}", flush=True)
        build(source, destination, commit, args.jobs)
        print(f"Saved {PAIR[0]} and {PAIR[1]} in {destination}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--case", choices=VARIANTS, help="Build only this FPGA scenario.")
    parser.add_argument("--method", help="Build one method in the selected scenario.")
    parser.add_argument("--jobs", type=int, default=12,
                        help="Parallel Vivado child runs (default: %(default)s).")
    add_image_argument(parser, "Replace the bitstream and probes in this directory after a successful build")
    parser.add_argument("--dry-run", action="store_true", help="Show the plan without Git or Vivado.")
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    if args.method is not None and args.method not in VARIANTS.get(args.case, {}):
        parser.error("--method requires a valid method for a single FPGA scenario")

    try:
        with nullcontext() if args.dry_run else run.exclusive_run():
            build_selected(args)
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
        print(f"build_bitstreams.py: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
