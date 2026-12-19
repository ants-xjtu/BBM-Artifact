"""Run each FPGA method serially and publish one complete scenario at a time."""

from contextlib import ExitStack
import hashlib
from importlib import import_module
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import mkdtemp

from ..layout import FPGA_EVALUATION, FPGA_SUPPLEMENT, MOTIVATION, has_capture
from .build import build_bitstream

VARIANTS = json.loads(Path(__file__).with_name("variants.json").read_text(encoding="utf-8"))
PAIR = ("hb_switch.bit", "hb_switch.ltx")
RUNTIME = {name: digest for digest, name in
           (line.split() for line in Path(__file__).with_name("runtime.sha256").read_text().splitlines())}


def check_files(directory, names):
    for name in names:
        path = directory / name
        if not path.is_file() or not path.stat().st_size:
            raise FileNotFoundError(f"Missing or empty FPGA file: {path}")


def load_runtime(root):
    """Use the submodule scripts or a verified copy bundled with the images."""
    source = root / "fpga"
    bundled = not (source / "run.sh").is_file()
    if bundled:
        source = root / "bitstreams/runtime"
        if not (source / "run.sh").is_file():
            raise FileNotFoundError("Initialize FPGA scripts with git submodule update --init -- fpga "
                                    "or provide bitstreams/runtime/")
    files = {}
    for name, digest in RUNTIME.items():
        content = (source / name).read_bytes()
        if bundled and hashlib.sha256(content).hexdigest() != digest:
            raise ValueError(f"FPGA runtime checksum mismatch: {source / name}")
        files[name] = content
    return files


def capture_script(template, debug):
    # The native Tcl programs device zero repeatedly. Never guess among boards.
    selection = "open_hw_target [lindex [get_hw_target] 0]"
    if template.count(selection) != 1:
        raise ValueError("Unexpected hardware selection in hbswitch_dbg.tcl")
    template = template.replace("get_hw_devices -verbose\n", "")
    script = template.replace(selection, """set targets [get_hw_targets]
if {[llength $targets] != 1} { error "Expected one FPGA hardware target" }
open_hw_target [lindex $targets 0]
set devices [get_hw_devices]
if {[llength $devices] != 1 || ![string match -nocase xcu50* [get_property PART [lindex $devices 0]]]} {
    error "Expected one XCU50 device"
}""")
    # Only two designs disable the optional wbuffer_hit_cnt capture.
    script, count = re.subn(r"(?m)^set trace_debug (true|false)$",
                            f"set trace_debug {str(debug).lower()}", script)
    if count != 1:
        raise ValueError("Unexpected trace_debug setting in hbswitch_dbg.tcl")
    return script, probe_files(script, debug)


def probe_files(script, debug):
    """Require every selected probe, including the optional debug capture."""
    probes = {int(i): name for i, name in re.findall(r'set map\((\d+)\) "(\w+)"', script)}
    indices = range(3, 53 if debug else 52)
    if not set(indices).issubset(probes):
        raise ValueError("Incomplete ILA probe map in hbswitch_dbg.tcl")
    return [f"{probes[i]}.csv" for i in indices]


def run_script(work, *args):
    # post-process.sh invokes "python". Use the same environment as run.py.
    env = os.environ.copy()
    env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env["PATH"]
    subprocess.run(["bash", *args], cwd=work, env=env, check=True)


def capture(runtime, images, work, profile):
    # Both native scripts use paths relative to cwd. The Tcl also consults
    # [info script], so put a real copy in the private working directory.
    (work / "scripts").mkdir(parents=True)
    (work / "fpga").symlink_to(images, target_is_directory=True)
    for name, content in runtime.items():
        (work / name).write_bytes(content)
    script, probes = profile
    (work / "hbswitch_dbg.tcl").write_text(script, encoding="utf-8")
    run_script(work, "run.sh")
    check_files(work / "results/run", probes)


def saved_run(current):
    """Only reuse the last published run. A newer directory may be incomplete."""
    if not current.is_dir():
        raise FileNotFoundError(f"No saved FPGA run at {current}. Run --case {current.parent.name} first.")
    run = current.resolve(strict=True)
    if run.parent != current.parent or not run.name.startswith("run-"):
        raise ValueError(f"Unexpected FPGA run link: {current} -> {run}")
    return run


def reuse_capture(previous, work, debug):
    """Keep the new run self-contained without duplicating large raw traces."""
    script = (previous / "hbswitch_dbg.tcl").read_text(encoding="utf-8")
    probes = probe_files(script, debug)
    raw = previous / "results/run"
    check_files(raw, probes)
    (work / "scripts").mkdir(parents=True)
    (work / "hbswitch_dbg.tcl").write_text(script, encoding="utf-8")
    # Run only the known decoder files, never arbitrary code from a results tree.
    for name, digest in RUNTIME.items():
        if name == "post-process.sh" or name.startswith("scripts/"):
            content = (previous / name).read_bytes()
            if hashlib.sha256(content).hexdigest() != digest:
                raise ValueError(f"FPGA decoder checksum mismatch: {previous / name}")
            (work / name).write_bytes(content)
    destination = work / "results/run"
    destination.mkdir(parents=True)
    for name in probes:
        (destination / name).hardlink_to(raw / name)


def process_capture(work, decoded):
    run_script(work, "post-process.sh", "-o", decoded)
    check_files(decoded, ("ila_raw.csv", "port.csv", "voq_len.csv", "voq_state.csv",
                          "sram_buffer_usage.csv", "dram_buffer_usage.csv", "tm_dropped_pkts.csv",
                          "sram_voq_len.csv", "dram_voq_len.csv", "dram_total_throughput.csv",
                          "dram_write_throughput.csv", "dram_read_throughput.csv"))


def result_links(results, case):
    """Protect manual captures and keep all published methods on the same run."""
    output = results / MOTIVATION / case
    current = results / "fpga-runs" / case / "current"
    if output.resolve() != output or current.parent.resolve() != current.parent:
        raise ValueError(f"Refusing to publish through a linked results directory for {case}")
    if current.exists() and not current.is_symlink():
        raise ValueError(f"Expected a runner-managed link at {current}")
    links = {}
    for method in VARIANTS[case]:
        link = output / method
        target = Path(os.path.relpath(current / "decoded" / method, output))
        if link.is_symlink() and link.readlink() == target:
            continue
        if link.is_symlink() or link.exists():
            raise ValueError(f"Move the existing FPGA capture aside before running: {link}")
        links[link] = target
    if (output / "port-utilization.tsv").exists():
        raise ValueError(f"Move {output / 'port-utilization.tsv'} aside to use new port measurements")
    for section in (FPGA_EVALUATION, FPGA_SUPPLEMENT):
        for name in (case, case.replace("scenario-", "case-")):
            directory = results / section / name
            if has_capture(directory):
                raise ValueError(f"Move existing measurements in {directory} aside to plot this run")
    return current, links


def run_fpga(root, cases, mode, dry_run=False, *, process_only=False):
    """Resolve only the requested designs, then run every method in each case."""
    results = root / "results"
    source = root / "fpga"
    profiles = set()
    for case in cases:
        for method, variant in VARIANTS[case].items():
            if process_only:
                raw = results / "fpga-runs" / case / "current" / method / "results/run"
                print(f"{case}/{method} (process-only): {raw}", flush=True)
                if dry_run:
                    print(f"  bash post-process.sh -o <run>/decoded/{method}")
                continue
            profiles.add(variant["trace_debug"])
            images = "<temporary-checkout>/fpga" if mode == "build" else root / "bitstreams" / case / method
            print(f"{case}/{method} ({mode}): {images}/hb_switch.{{bit,ltx}}", flush=True)
            if dry_run:
                if mode == "build":
                    print(f"  {variant['branch']}: git checkout --detach {variant['commit']} && make all")
                print(f"  bash run.sh && bash post-process.sh -o <run>/decoded/{method}")
            elif mode == "prebuilt":
                check_files(images, PAIR)
    if dry_run:
        return
    from ..common.fpga.port_utilization_data import load_port_cycle_data

    outputs = {case: result_links(results, case) for case in cases}
    if process_only:
        previous = {case: saved_run(current) for case, (current, _) in outputs.items()}
    else:
        runtime = load_runtime(root)
        template = runtime.pop("hbswitch_dbg.tcl").decode("utf-8")
        scripts = {debug: capture_script(template, debug) for debug in profiles}
        if not shutil.which("vivado"):
            raise FileNotFoundError("Set up Vivado on PATH before running FPGA experiments")

    for case, (current, links) in outputs.items():
        current.parent.mkdir(parents=True, exist_ok=True)
        run = Path(mkdtemp(prefix="run-", dir=current.parent))
        print(f"FPGA run: {run}", flush=True)
        for method, variant in VARIANTS[case].items():
            work = run / method
            if process_only:
                print(f"Reprocessing {case}/{method}", flush=True)
                reuse_capture(previous[case] / method, work, variant["trace_debug"])
            else:
                print(f"Running {case}/{method}", flush=True)
                with ExitStack() as stack:
                    if mode == "build":
                        images = stack.enter_context(build_bitstream(source, variant["commit"]))
                        # Remove the capture link before its temporary target disappears.
                        stack.callback((work / "fpga").unlink, missing_ok=True)
                    else:
                        images = root / "bitstreams" / case / method
                    capture(runtime, images, work, scripts[variant["trace_debug"]])
            process_capture(work, run / "decoded" / method)

        # Reuse the plotter's checks for sample alignment, queue coverage and
        # comparable capture lengths before switching the whole scenario.
        config = import_module(f"scripts.appendix.fpga-supplement.{case}.config")
        load_port_cycle_data(config.PORT_UTILIZATION_CONFIG, run / "decoded")
        output = results / MOTIVATION / case
        output.mkdir(parents=True, exist_ok=True)
        for link, target in links.items():
            link.symlink_to(target, target_is_directory=True)
        pending = run.parent / f".{run.name}"
        pending.symlink_to(run.name, target_is_directory=True)
        pending.replace(current)
        print(f"Published {case} measurements to {output}", flush=True)
