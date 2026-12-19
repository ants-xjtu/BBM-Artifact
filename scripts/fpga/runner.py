"""Run each FPGA method serially and publish one complete scenario at a time."""

from dataclasses import dataclass
import errno
import hashlib
from importlib import import_module
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory, mkdtemp

from ..appendix.crosscheck.config import CROSSCHECK_CONFIG, CROSSCHECK_METHODS
from ..layout import CROSSCHECK

VARIANTS = json.loads(Path(__file__).with_name("variants.json").read_text(encoding="utf-8"))
IMAGE_SOURCES = ("prebuild", "rebuild")
PAIR = ("hb_switch.bit", "hb_switch.ltx")
DECODED = ("ila_raw.csv", "port.csv", "voq_len.csv", "voq_state.csv",
           "sram_buffer_usage.csv", "dram_buffer_usage.csv", "tm_dropped_pkts.csv",
           "sram_voq_len.csv", "dram_voq_len.csv", "dram_total_throughput.csv",
           "dram_write_throughput.csv", "dram_read_throughput.csv")
COMPARISON = ("sram_buffer_usage.csv", "dram_buffer_usage.csv",
              "dram_read_throughput.csv", "dram_write_throughput.csv")
# Keep the raw file contract available offline without executing a saved Tcl script.
SIGNALS = ("sram_usage", "dram_usage", "total_dropped_pkt", "free_sram_cells", "wbuffer_usage",
           "pd_tx", "port_tx", "cell_tx",
           *(f"{name}_{port}" for port in range(8)
             for name in ("sram_voq_len", "dram_voq_len", "voq_len", "dropped_pkt", "voq_state")),
           "buffer_throughput")


def runtime_hashes(filename):
    lines = Path(__file__).with_name(filename).read_text(encoding="utf-8").splitlines()
    return {name: digest for digest, name in (line.split() for line in lines)}


RUNTIME = runtime_hashes("runtime.sha256")
LEGACY_RUNTIME = runtime_hashes("runtime-legacy.sha256")


def verify_hashes(hashes, source, kind):
    # Accept a complete known version, never a mixture of scripts from different releases.
    versions = (RUNTIME, LEGACY_RUNTIME)
    for name, digest in hashes.items():
        versions = tuple(v for v in versions if v.get(name) == digest)
        if not versions:
            raise ValueError(f"FPGA {kind} checksum mismatch: {source / name}")


def check_files(directory, names):
    for name in names:
        path = directory / name
        if not path.is_file() or not path.stat().st_size:
            raise FileNotFoundError(f"Missing or empty FPGA file: {path}")


def load_runtime(root):
    """Use the native FPGA scripts, or a verified bundle for prebuilt runs."""
    source = root / "fpga"
    if (source / "run.sh").is_file():
        check_files(source, RUNTIME)
        return source
    bundled = root / "bitstreams/runtime"
    if not (bundled / "run.sh").is_file():
        raise FileNotFoundError("Initialize FPGA scripts with git submodule update --init -- fpga "
                                "or provide bitstreams/runtime/")
    verify_hashes(file_hashes(bundled, RUNTIME), bundled, "runtime")
    return bundled


def save_decoder(source, run, *, verify):
    """Keep one fallback decoder per scenario for reprocessing without a checkout."""
    backup = run / ".decoder"
    (backup / "scripts").mkdir(parents=True)
    hashes = {}
    for name in RUNTIME:
        if name == "run.sh":
            continue
        content = (source / name).read_bytes()
        # Older captures have a customized Tcl file. Only parse its probe names.
        if verify and name != "hbswitch_dbg.tcl":
            hashes[name] = hashlib.sha256(content).hexdigest()
        (backup / name).write_bytes(content)
    if verify:
        verify_hashes(hashes, source, "decoder")
    # Use native helpers in place. For external bundles and older runs execute
    # only the verified files, without any extra Python modules.
    return backup if verify else source


def capture_script(template, debug):
    # The native Tcl programs device zero repeatedly. Never guess among boards.
    selection = "open_hw_target [lindex [get_hw_targets] 0]"
    if selection not in template:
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
    if "proc capture_indices " in script:
        return script, probe_files(script, debug)
    # Legacy scripts select the optional wbuffer_hit_cnt capture in Tcl.
    script, count = re.subn(r"(?m)^set trace_debug (true|false)$",
                            f"set trace_debug {str(debug).lower()}", script)
    if count != 1:
        raise ValueError("Unexpected trace_debug setting in hbswitch_dbg.tcl")
    return script, probe_files(script, debug)


def probe_files(script, debug):
    """Require every selected probe, including the optional debug capture."""
    if "proc capture_indices " in script:
        names = (*SIGNALS, "wbuffer_hit_cnt") if debug else SIGNALS
        return [f"{name}.csv" for name in names]
    probes = {int(i): name for i, name in re.findall(r'set map\((\d+)\) "(\w+)"', script)}
    indices = range(3, 53 if debug else 52)
    if not set(indices).issubset(probes):
        raise ValueError("Incomplete ILA probe map in hbswitch_dbg.tcl")
    return [f"{probes[i]}.csv" for i in indices]


def run_script(work, *args):
    # post-process.sh invokes "python". Use the same environment as run.py.
    env = os.environ.copy()
    env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env["PATH"]
    command = ["bash", *args]
    print("+", shlex.join(map(str, command)), flush=True)
    subprocess.run(command, cwd=work, env=env, check=True)


def capture(runtime, images, work, profile):
    script, probes = profile
    (work / "fpga").symlink_to(images, target_is_directory=True)
    (work / "hbswitch_dbg.tcl").write_text(script, encoding="utf-8")
    # The new runner captures all 50 signals by default. Two designs omit index 52.
    selectors = SIGNALS if "proc capture_indices " in script and len(probes) == len(SIGNALS) else ()
    run_script(work, runtime / "run.sh", *selectors)
    (work / "fpga").unlink()
    check_files((work / "results/run").resolve(), probes)


def reuse_capture(raw, destination, probes):
    """Share read-only probes with the last successful run, including older layouts."""
    check_files(raw, probes)
    destination.mkdir()
    for name in probes:
        try:
            (destination / name).hardlink_to(raw / name)
        except OSError as exc:
            if exc.errno != errno.EXDEV:
                raise
            shutil.copyfile(raw / name, destination / name)


def process_capture(runtime, work, decoded):
    run_script(work, runtime / "post-process.sh", "-o", decoded)
    check_files(decoded, DECODED)


def file_hashes(directory, names):
    hashes = {}
    for name in names:
        with (directory / name).open("rb") as stream:
            hashes[name] = hashlib.file_digest(stream, "sha256").hexdigest()
    return hashes


def capture_files(output, variant):
    """Require the expected raw and decoded files, including the optional ILA probe."""
    template = (output.parent / ".decoder/hbswitch_dbg.tcl").read_text(encoding="utf-8")
    probes = probe_files(template, variant["trace_debug"])
    check_files(output / "run", probes)
    check_files(output, DECODED)
    files = [*DECODED, *(f"run/{name}" for name in probes)]
    signatures = {}
    for name in files:
        stat = (output / name).stat()
        signatures[name] = [stat.st_size, stat.st_mtime_ns]
    return signatures


def reusable(case, method, previous, runtime, images):
    """A published decoder-only legacy run has no proof of firmware identity."""
    if previous is None:
        return False
    output = previous / method
    variant = VARIANTS[case][method]
    try:
        record = json.loads((output / ".capture.json").read_text(encoding="utf-8"))
        if (record["case"], record["method"], record["variant"]) != (case, method, variant):
            return False
        if runtime is not None:
            # Old prebuilt records predate the split. Never reuse a local rebuild
            # for a reviewer run, even when the images have since been removed.
            if record["mode"] != "prebuilt" or record.get("image_source", "prebuild") != images.name:
                return False
            if any((images / name).exists() for name in PAIR) and record["images"] != file_hashes(images, PAIR):
                return False
            if (runtime / "run.sh").is_file() and record["runtime"] != file_hashes(runtime, RUNTIME):
                return False
        return record["files"] == capture_files(output, variant)
    except (OSError, ValueError, KeyError, TypeError):
        return False


def managed_run(link, history):
    if link.is_symlink():
        target = link.resolve()
        if target.parent != history or not target.name.startswith("run-"):
            raise ValueError(f"Unexpected FPGA run link: {link} -> {target}")
        if target.is_dir():
            return target
    elif link.exists():
        raise ValueError(f"Move the existing FPGA capture aside before running: {link}")
    return None


def scenario_paths(root, case, process_only):
    results = root / "fpga/results"
    current = results / case
    history = results / ".runs" / case
    if history.resolve() != history:
        raise ValueError(f"Refusing to publish through a linked results directory for {case}")
    published = managed_run(current, history)
    previous = managed_run(history / ".available", history) or published
    if process_only and not previous:
        # Older runner versions saved per-method scripts and results/run/.
        legacy = root / "results/fpga-runs" / case / "current"
        previous = managed_run(legacy, legacy.parent)
    return current, history, previous


def switch_link(link, run):
    """Atomically update one pointer after validating the whole snapshot."""
    link.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".publish-", dir=link.parent) as tmp:
        pending = Path(tmp) / "link"
        pending.symlink_to(os.path.relpath(run, link.parent), target_is_directory=True)
        pending.replace(link)


def validate_comparison(directory, methods=CROSSCHECK_METHODS):
    """Use the same window and readers as Figures 24 and 25, without ns-3."""
    from ..appendix.crosscheck import data

    window = CROSSCHECK_CONFIG["window_us"]
    for method in methods:
        for memory in ("sram", "dram"):
            data.window_occupancy(data.hardware_occupancy(directory / method, memory), window)
        for op in ("read", "write"):
            path = directory / method / f"dram_{op}_throughput.csv"
            data.bin_bandwidth(data.hardware_intervals(path), window, CROSSCHECK_CONFIG["bin_us"])


def manual_comparison(root, force=False):
    """Preserve hand-supplied exports, including links to external datasets."""
    directory = root / "results" / CROSSCHECK / "fpga"
    history = root / "fpga/results/.runs/scenario-2"
    if directory.resolve() == directory:
        managed_run(directory / ".current", history)
        for method in CROSSCHECK_METHODS:
            folder = directory / method
            if folder.is_symlink() or (folder.exists() and not folder.is_dir()):
                break
            if any(not (path.name in COMPARISON and path.is_symlink() and
                        path.readlink() == Path("../.current") / method / path.name)
                   for path in folder.glob("*.csv")):
                break
        else:
            return False
    if force:
        raise ValueError(f"Move the manual FPGA comparison aside before using --force: {directory}")
    try:
        validate_comparison(directory)
    except (OSError, ValueError, KeyError, AttributeError) as exc:
        raise ValueError(f"Cannot overwrite incomplete manual FPGA comparison at {directory}: {exc}") from exc
    print(f"Reusing manual FPGA comparison at {directory}", flush=True)
    return True


def link_comparison(root, run):
    # Keep the tracked .gitkeep files and swap the pair through one shared pointer.
    directory = root / "results" / CROSSCHECK / "fpga"
    validate_comparison(run)
    for method in CROSSCHECK_METHODS:
        folder = directory / method
        folder.mkdir(parents=True, exist_ok=True)
        for name in COMPARISON:
            destination = folder / name
            if not destination.is_symlink():
                destination.symlink_to(Path("../.current") / method / name)
    switch_link(directory / ".current", run)
    print(f"Published FPGA comparison from {run} to {directory}", flush=True)


def publish_crosscheck(root, dry_run=False):
    """Bind a just-completed scenario 2 without recapturing or decoding it."""
    if dry_run:
        print("Reuse scenario-2/bbm and scenario-2/dt for the FPGA comparison")
        return
    if not manual_comparison(root):
        current, history, _ = scenario_paths(root, "scenario-2", False)
        run = managed_run(current, history)
        if not run:
            raise FileNotFoundError(f"No complete FPGA scenario at {current}")
        link_comparison(root, run)


@dataclass
class ScenarioPlan:
    current: Path
    history: Path
    previous: Path | None
    pending: list[str]
    cached: list[str]
    images: dict[str, Path]

    @property
    def complete(self):
        return len(self.pending) + len(self.cached) == len(VARIANTS[self.current.name])


def plan_fpga(root, cases, dry_run, process_only, methods, force, crosscheck, image_source):
    """Preflight all selected methods before programming the first FPGA."""
    source = root / "fpga"
    runtime = source
    if not process_only and not (source / "run.sh").is_file() and (root / "bitstreams/runtime/run.sh").is_file():
        runtime = root / "bitstreams/runtime"
    plans = {}
    profiles = set()
    for case in cases:
        current, history, previous = scenario_paths(root, case, process_only)
        requested = methods or tuple(VARIANTS[case])
        legacy = previous is not None and previous.parent != history
        plan = ScenarioPlan(current, history, previous, [], [], {})
        plans[case] = plan
        for method, variant in VARIANTS[case].items():
            selected = method in requested
            images = root / "bitstreams" / case / method / image_source
            if not selected or (not process_only and not force):
                if reusable(case, method, previous, None if process_only else runtime, images):
                    plan.cached.append(method)
                    if selected:
                        print(f"Reusing {case}/{method} from {previous}", flush=True)
                    continue
                if not selected:
                    continue
            plan.pending.append(method)
            if process_only:
                raw = (previous or current) / method / ("results/run" if legacy else "run")
                print(f"{case}/{method} (process-only): {raw}", flush=True)
                if not dry_run and not raw.is_dir():
                    raise FileNotFoundError(f"No saved FPGA run at {raw}. Run --case {case} first.")
            else:
                profiles.add(variant["trace_debug"])
                plan.images[method] = images
                print(f"{case}/{method} ({image_source}): {images}/hb_switch.{{bit,ltx}}", flush=True)
                if dry_run:
                    print(f"  bash {runtime / 'run.sh'}")
                else:
                    check_files(images, PAIR)
            if dry_run:
                stage = history / "run-<id>"
                decoder = runtime
                if runtime != source or (process_only and not (source / "post-process.sh").is_file()
                                         and previous):
                    decoder = stage / ".decoder"
                print(f"  bash {decoder / 'post-process.sh'} -o {stage / method}")
        if dry_run:
            destination = current if plan.complete else history / ".available"
            if crosscheck:
                destination = root / "results" / CROSSCHECK / "fpga"
            print(f"  Publish validated results at {destination}")
    return plans, profiles


def run_method(case, method, runtime, decoder, run, plan, process_only, scripts):
    """Run native tools in an isolated working directory for one method."""
    variant = VARIANTS[case][method]
    output = run / method
    output.mkdir()
    debug = variant["trace_debug"]
    # Native scripts resolve ./scripts and ./results/run from their cwd.
    with TemporaryDirectory(prefix=".work-", dir=run) as tmp:
        work = Path(tmp)
        (work / "scripts").symlink_to(decoder / "scripts", target_is_directory=True)
        (work / "results").symlink_to(output, target_is_directory=True)
        if process_only:
            print(f"Reprocessing {case}/{method}", flush=True)
            legacy = plan.previous.parent != plan.history
            raw = plan.previous / method / ("results/run" if legacy else "run")
            template = (decoder / "hbswitch_dbg.tcl").read_text(encoding="utf-8")
            reuse_capture(raw, output / "run", probe_files(template, debug))
            metadata = plan.previous / method / ".capture.json"
            record = json.loads(metadata.read_text(encoding="utf-8")) if metadata.is_file() else None
        else:
            print(f"Running {case}/{method}", flush=True)
            images = plan.images[method]
            record = {"case": case, "method": method, "variant": variant, "mode": "prebuilt",
                      "image_source": images.name,
                      "images": file_hashes(images, PAIR), "runtime": file_hashes(runtime, RUNTIME)}
            capture(runtime, images, work, scripts[debug])
        process_capture(decoder, work, output)
    return record


def run_fpga(root, cases, *, dry_run=False, process_only=False, methods=None,
             force=False, crosscheck=False, image_source="prebuild"):
    """Collect or reuse methods. Only complete snapshots become public scenarios."""
    if force and process_only:
        raise ValueError("--force cannot be used with --process-only")
    if image_source not in IMAGE_SOURCES:
        raise ValueError(f"Unknown FPGA image source: {image_source}")
    if crosscheck:
        if tuple(cases) != ("scenario-2",) or (methods and tuple(methods) != CROSSCHECK_METHODS):
            raise ValueError("FPGA crosscheck requires scenario-2/bbm and scenario-2/dt")
        methods = CROSSCHECK_METHODS
        if manual_comparison(root, force):
            return
    if methods is not None and (len(cases) != 1 or not methods or
                                not set(methods).issubset(VARIANTS[cases[0]])):
        raise ValueError("Select valid FPGA methods for a single scenario")
    plans, profiles = plan_fpga(root, cases, dry_run, process_only, methods, force, crosscheck, image_source)
    if dry_run:
        return
    from ..common.fpga.port_utilization_data import load_port_cycle_data

    source = root / "fpga"
    runtime = load_runtime(root) if profiles else source
    scripts = {}
    if profiles:
        template = (runtime / "hbswitch_dbg.tcl").read_text(encoding="utf-8")
        scripts = {debug: capture_script(template, debug) for debug in profiles}
        if not shutil.which("vivado"):
            raise FileNotFoundError("Set up Vivado on PATH before running FPGA experiments")

    for case, plan in plans.items():
        current, history, previous = plan.current, plan.history, plan.previous
        pending, cached = plan.pending, plan.cached
        if not pending:
            if crosscheck:
                link_comparison(root, previous)
            elif plan.complete and current.resolve() != previous:
                switch_link(current, previous)
            continue
        history.mkdir(parents=True, exist_ok=True)
        run = Path(mkdtemp(prefix="run-", dir=history))
        print(f"FPGA run: {run}", flush=True)
        legacy = previous is not None and previous.parent != history
        decoder_source = runtime
        if process_only and not (source / "post-process.sh").is_file():
            decoder_source = previous / (pending[0] if legacy else ".decoder")
        decoder = save_decoder(decoder_source, run, verify=decoder_source != source)
        for method in cached:
            shutil.copytree(previous / method, run / method, copy_function=os.link)
        config = import_module(f"scripts.appendix.fpga-supplement.{case}.config").PORT_UTILIZATION_CONFIG
        ready = list(cached)
        for method in pending:
            record = run_method(case, method, runtime, decoder, run, plan, process_only, scripts)
            # Keep validated methods if a later board operation fails. Never switch
            # the public scenario or comparison until its entire set is ready.
            ready.append(method)
            selected = [pair for pair in config["methods"] if pair[0] in ready]
            load_port_cycle_data({**config, "methods": selected}, run)
            if crosscheck:
                validate_comparison(run, (method,))
            if record:
                output = run / method
                record["files"] = capture_files(output, VARIANTS[case][method])
                (output / ".capture.json").write_text(json.dumps(record), encoding="utf-8")
            if not process_only and (not force or not previous) and method != pending[-1]:
                switch_link(history / ".available", run)

        if crosscheck:
            link_comparison(root, run)
        switch_link(history / ".available", run)
        if plan.complete and not crosscheck:
            switch_link(current, run)
            print(f"Published {case} measurements to {current}", flush=True)
        else:
            print(f"Saved validated FPGA methods at {run}", flush=True)
