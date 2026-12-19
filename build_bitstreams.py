#!/usr/bin/env python3
"""Build pinned FPGA bitstreams and debug probes in each method's rebuild directory."""

import argparse
from contextlib import nullcontext
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

import run
from scripts.fpga.runner import PAIR, VARIANTS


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


def build(source, destination, commit):
    destination.mkdir(parents=True, exist_ok=True)
    # Keep the checkout on the destination filesystem so publication uses renames.
    with TemporaryDirectory(prefix=".build-", dir=destination) as tmp:
        checkout = Path(tmp) / "source"
        subprocess.run(["git", "clone", "--quiet", "--local", "--no-hardlinks",
                        "--no-checkout", source, checkout], check=True)
        subprocess.run(["git", "checkout", "--quiet", "--detach", commit], cwd=checkout, check=True)
        try:
            subprocess.run(["make", "all"], cwd=checkout, check=True)
        except subprocess.CalledProcessError as exc:
            raise RuntimeError(f"Build failed for {destination} at {commit}: {exc}") from exc
        images = checkout / "fpga"
        if not complete(images):
            raise FileNotFoundError(f"FPGA build {commit} did not produce a nonempty {PAIR[0]} "
                                    f"and {PAIR[1]} for {destination}")
        publish(images, destination, Path(tmp) / "previous")


def build_selected(args):
    source = run.ROOT / "fpga"
    builds = []
    cases = (args.case,) if args.case else VARIANTS
    for case in cases:
        methods = (args.method,) if args.method else VARIANTS[case]
        for method in methods:
            variant = VARIANTS[case][method]
            destination = run.ROOT / "bitstreams" / case / method / "rebuild"
            if not args.force and complete(destination):
                print(f"Skipping existing pair in {destination}", flush=True)
                continue
            builds.append((destination, variant["commit"]))
            if args.dry_run:
                print(f"{variant['branch']} @ {variant['commit']}: make all -> "
                      f"{destination}/hb_switch.{{bit,ltx}}")
    if args.dry_run or not builds:
        return

    preflight(source, builds)
    for index, (destination, commit) in enumerate(builds, 1):
        print(f"[{index}/{len(builds)}] {commit}: make all -> {destination}", flush=True)
        build(source, destination, commit)
        print(f"Saved {PAIR[0]} and {PAIR[1]} in {destination}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--case", choices=VARIANTS, help="Build only this FPGA scenario.")
    parser.add_argument("--method", help="Build one method in the selected scenario.")
    parser.add_argument("--force", action="store_true", help="Replace existing pairs in rebuild/ only.")
    parser.add_argument("--dry-run", action="store_true", help="Show the plan without Git or Vivado.")
    args = parser.parse_args()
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
