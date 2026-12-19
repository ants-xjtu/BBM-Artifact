"""Run each FPGA method serially and publish one complete scenario at a time."""

from dataclasses import dataclass, field
import errno
import hashlib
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
from ..layout import CROSSCHECK, shared_comparison_link
from .measurements import decoded_files, port_config, signals_for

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


def supports_selectors(script):
    # A preview works before the pinned submodule has been initialized.
    return script is None or "proc capture_indices " in script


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
    if supports_selectors(script):
        return script, probe_files(script, debug)
    # Legacy scripts select the optional wbuffer_hit_cnt capture in Tcl.
    script, count = re.subn(r"(?m)^set trace_debug (true|false)$",
                            f"set trace_debug {str(debug).lower()}", script)
    if count != 1:
        raise ValueError("Unexpected trace_debug setting in hbswitch_dbg.tcl")
    return script, probe_files(script, debug)


def probe_files(script, debug):
    """List all available raw files for this image, including optional debug."""
    if supports_selectors(script):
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


def selectors(probes):
    return [Path(name).stem for name in probes]


def expected_tables(probes, selective, output):
    tables = decoded_files(selectors(probes)) if selective else list(DECODED)
    if "port.csv" in tables and (output / "port_throughput.csv").is_file():
        tables.append("port_throughput.csv")
    return tables


def capture(runtime, images, work, profile):
    script, probes = profile
    (work / "fpga").symlink_to(images, target_is_directory=True)
    (work / "hbswitch_dbg.tcl").write_text(script, encoding="utf-8")
    args = selectors(probes) if supports_selectors(script) else []
    run_script(work, runtime / "run.sh", *args)
    (work / "fpga").unlink()
    check_files((work / "results/run").resolve(), probes)


def reuse_capture(raw, destination, probes):
    """Share read-only probes with the last successful run, including older layouts."""
    check_files(raw, probes)
    destination.mkdir(exist_ok=True, parents=True)
    for name in probes:
        try:
            (destination / name).hardlink_to(raw / name)
        except OSError as exc:
            if exc.errno != errno.EXDEV:
                raise
            shutil.copyfile(raw / name, destination / name)


def file_hashes(directory, names):
    hashes = {}
    for name in names:
        with (directory / name).open("rb") as stream:
            hashes[name] = hashlib.file_digest(stream, "sha256").hexdigest()
    return hashes


def file_version(path):
    stat = path.stat()
    return [stat.st_size, stat.st_mtime_ns]


def capture_files(output, probes, tables):
    check_files(output / "run", probes)
    check_files(output, tables)
    files = [*tables, *(f"run/{name}" for name in probes)]
    return {name: file_version(output / name) for name in files}


def saved_record(plan, method, runtime, images):
    """Check provenance before reusing any part of a previous capture."""
    if plan.previous is None:
        return None
    output = plan.previous / method
    try:
        record = json.loads((output / ".capture.json").read_text(encoding="utf-8"))
        expected = (plan.history.name, method, VARIANTS[plan.case][method])
        if (record["case"], record["method"], record["variant"]) != expected:
            return None
        if not isinstance(record["files"], dict):
            return None
        if runtime is not None:
            # Records from before the image split refer to reviewer files.
            if record["mode"] != "prebuilt" or record.get("image_source", "prebuild") != images.name:
                return None
            if any((images / name).exists() for name in PAIR) and record["images"] != file_hashes(images, PAIR):
                return None
            if (runtime / "run.sh").is_file() and record["runtime"] != file_hashes(runtime, RUNTIME):
                return None
        return record
    except (OSError, ValueError, KeyError, TypeError):
        return None


def unchanged(record, output, name):
    try:
        return record["files"][name] == file_version(output / name)
    except (KeyError, OSError):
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


def scenario_paths(root, case, process_only, *, crosscheck=False):
    results = root / "fpga/results"
    experiment = "crosscheck" if crosscheck else case
    history = results / ".runs" / experiment
    if history.resolve() != history:
        raise ValueError(f"Refusing to publish through a linked results directory for {experiment}")
    if crosscheck:
        current = root / "results" / CROSSCHECK / "fpga/.current"
        # Leave old managed links intact until both independent captures succeed.
        published = None if shared_comparison_link(root / "results") else managed_run(current, history)
    else:
        current = results / case
        published = managed_run(current, history)
    previous = managed_run(history / ".available", history) or published
    if process_only and not previous and not crosscheck:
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
    if directory.resolve() == directory:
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


@dataclass
class MethodPlan:
    images: Path
    acquire: list[str]
    reuse: list[str]
    selective: bool
    record: dict | None

    @property
    def probes(self):
        return [*self.acquire, *self.reuse]


@dataclass
class ScenarioPlan:
    case: str
    current: Path
    history: Path
    previous: Path | None
    pending: dict[str, MethodPlan] = field(default_factory=dict)
    cached: list[str] = field(default_factory=list)
    partial: list[str] = field(default_factory=list)

    @property
    def complete(self):
        return len(self.pending) + len(self.cached) == len(VARIANTS[self.case])

    def raw(self, method):
        if self.previous is None and self.history.name == "crosscheck":
            return self.history / ".available" / method / "run"
        previous = self.previous or self.current
        legacy = self.previous and previous.parent != self.history
        return previous / method / ("results/run" if legacy else "run")


def plan_method(plan, method, runtime, images, scope, selected, force, process_only):
    """Reuse verified probes only within the same experiment."""
    case = plan.case
    debug = VARIANTS[case][method]["trace_debug"]
    template = runtime / "hbswitch_dbg.tcl"
    if not template.is_file() and plan.previous:
        backup = ".decoder" if plan.previous.parent == plan.history else method
        template = plan.previous / backup / "hbswitch_dbg.tcl"
    script = template.read_text(encoding="utf-8") if template.is_file() else None
    selective = supports_selectors(script)
    # The previous runtime always exports a fixed 49/50-probe profile.
    possible = probe_files(script, debug)
    required = ([f"{name}.csv" for name in signals_for(case, method, scope)]
                if selective else possible)
    record = saved_record(plan, method, None if process_only else runtime, images)
    verified = []
    ready = False
    if record:
        output = plan.previous / method
        verified = [name for name in possible if unchanged(record, output, f"run/{name}")]
        tables = expected_tables(required, selective, output)
        ready = set(required).issubset(verified) and all(unchanged(record, output, name) for name in tables)
    if not selected or (ready and not force and not process_only):
        # Carry partial methods forward without publishing an incomplete scenario.
        if ready:
            plan.cached.append(method)
            if selected:
                print(f"Reusing {plan.history.name}/{method} from {plan.previous}", flush=True)
        elif verified or (process_only and plan.raw(method).is_dir()):
            plan.partial.append(method)
        return

    if process_only:
        acquire = []
        # Offline reprocessing also accepts older captures without a marker.
        if not set(required).issubset(verified):
            record = None
            verified = [name for name in possible if (plan.raw(method) / name).is_file()]
        reuse = list(dict.fromkeys([*required, *verified]))
    else:
        acquire = [name for name in required if force or not selective or name not in verified]
        reuse = [name for name in verified if name not in acquire]
    plan.pending[method] = MethodPlan(images, acquire, reuse, selective, record)


def plan_fpga(root, cases, dry_run, process_only, methods, force, scope, image_source):
    """Preflight all selected methods before programming the first FPGA."""
    source = root / "fpga"
    runtime = source
    if not process_only and not (source / "run.sh").is_file() and (root / "bitstreams/runtime/run.sh").is_file():
        runtime = root / "bitstreams/runtime"
    plans = {}
    profiles = set()
    rounds = 0
    for case in cases:
        comparison = scope == "crosscheck"
        current, history, previous = scenario_paths(root, case, process_only, crosscheck=comparison)
        plan = ScenarioPlan(case, current, history, previous)
        plans[case] = plan
        for method, variant in VARIANTS[case].items():
            if comparison and method not in CROSSCHECK_METHODS:
                continue
            images = root / "bitstreams" / case / method / image_source
            selected = methods is None or method in methods
            plan_method(plan, method, runtime, images, scope, selected, force, process_only)
            if method not in plan.pending:
                continue
            job = plan.pending[method]
            if job.acquire:
                profiles.add(variant["trace_debug"])
                rounds += len(job.acquire)
                print(f"{history.name}/{method} ({image_source}): {images}/hb_switch.{{bit,ltx}} "
                      f"({len(job.acquire)} captures)", flush=True)
                if dry_run:
                    args = selectors(job.acquire) if job.selective else []
                    print("  " + shlex.join(["bash", str(runtime / "run.sh"), *args]))
                else:
                    check_files(images, PAIR)
            else:
                raw = plan.raw(method)
                print(f"{history.name}/{method} (process-only): {raw}", flush=True)
                if not dry_run and not raw.is_dir():
                    raise FileNotFoundError(f"No saved FPGA run at {raw}. Run --case {history.name} first.")
            if dry_run:
                stage = history / "run-<id>"
                decoder = runtime
                if runtime != source or (not (source / "post-process.sh").is_file() and previous):
                    decoder = stage / ".decoder"
                print(f"  bash {decoder / 'post-process.sh'} -o {stage / '.work-<id>' / method}")
        if dry_run:
            destination = current if plan.complete else history / ".available"
            if scope == "crosscheck":
                destination = root / "results" / CROSSCHECK / "fpga"
            print(f"  Publish validated results at {destination}")
    print(f"FPGA: {rounds} ILA captures required.", flush=True)
    return plans, profiles


def validate_ports(case, directory, methods):
    from ..common.fpga.port_utilization_data import load_port_cycle_data

    config = port_config(case)
    selected = [pair for pair in config["methods"] if pair[0] in methods]
    load_port_cycle_data({**config, "methods": selected}, directory)


def run_method(case, method, runtime, decoder, run, plan, scripts, scope, ready):
    """Capture only missing signals, then decode the union in isolation."""
    variant = VARIANTS[case][method]
    job = plan.pending[method]
    record = job.record
    with TemporaryDirectory(prefix=".work-", dir=run) as tmp:
        work = Path(tmp)
        output = work / method
        output.mkdir()
        (work / "scripts").symlink_to(decoder / "scripts", target_is_directory=True)
        (work / "results").symlink_to(output, target_is_directory=True)
        if job.acquire:
            images = job.images
            record = {"case": plan.history.name, "method": method, "variant": variant, "mode": "prebuilt",
                      "image_source": images.name,
                      "images": file_hashes(images, PAIR), "runtime": file_hashes(runtime, RUNTIME)}
            script, _ = scripts[variant["trace_debug"]]
            capture(runtime, images, work, (script, job.acquire))
        # run.sh replaces run/*.csv. Link older probes only after it returns.
        if job.reuse:
            reuse_capture(plan.raw(method), output / "run", job.reuse)
        run_script(work, decoder / "post-process.sh", "-o", output)
        files = capture_files(output, job.probes, expected_tables(job.probes, job.selective, output))
        if scope == "fpga":
            # Figure 31 also requires equal capture lengths across methods.
            for name in ready:
                (work / name).symlink_to(run / name, target_is_directory=True)
            validate_ports(case, work, [*ready, method])
        if scope == "crosscheck":
            validate_comparison(work, (method,))
        if record:
            record["files"] = files
            (output / ".capture.json").write_text(json.dumps(record), encoding="utf-8")
        # Keep the previous method intact until the new one has passed validation.
        if (run / method).exists():
            (run / method).rename(work / ".previous")
        output.rename(run / method)


def run_fpga(root, cases, *, dry_run=False, process_only=False, methods=None,
             force=False, crosscheck=False, image_source="prebuild", scope="fpga", stop=None):
    """Collect or reuse methods. Only complete snapshots become public scenarios."""
    if force and process_only:
        raise ValueError("--force cannot be used with --process-only")
    if image_source not in IMAGE_SOURCES:
        raise ValueError(f"Unknown FPGA image source: {image_source}")
    if scope not in ("main", "fpga"):
        raise ValueError(f"Unknown FPGA scope: {scope}")
    if crosscheck:
        scope = "crosscheck"
        if tuple(cases) != ("scenario-2",) or (methods and tuple(methods) != CROSSCHECK_METHODS):
            raise ValueError("FPGA crosscheck requires scenario-2/bbm and scenario-2/dt")
        methods = CROSSCHECK_METHODS
        if manual_comparison(root, force):
            return
    if methods is not None and (len(cases) != 1 or not methods or
                                not set(methods).issubset(VARIANTS[cases[0]])):
        raise ValueError("Select valid FPGA methods for a single scenario")
    plans, profiles = plan_fpga(root, cases, dry_run, process_only, methods, force, scope, image_source)
    if dry_run or (stop is not None and stop.is_set()):
        return

    source = root / "fpga"
    runtime = load_runtime(root) if profiles else source
    scripts = {}
    if profiles:
        template = (runtime / "hbswitch_dbg.tcl").read_text(encoding="utf-8")
        scripts = {debug: capture_script(template, debug) for debug in profiles}
        if not shutil.which("vivado"):
            raise FileNotFoundError("Set up Vivado on PATH before running FPGA experiments")

    for case, plan in plans.items():
        if stop is not None and stop.is_set():
            return
        current, history, previous = plan.current, plan.history, plan.previous
        pending, cached = list(plan.pending), plan.cached
        if not pending:
            if crosscheck:
                link_comparison(root, previous)
            elif plan.complete and current.resolve() != previous:
                if scope == "fpga":
                    validate_ports(case, previous, cached)
                switch_link(current, previous)
            continue
        history.mkdir(parents=True, exist_ok=True)
        run = Path(mkdtemp(prefix="run-", dir=history))
        print(f"FPGA run: {run}", flush=True)
        legacy = previous is not None and previous.parent != history
        decoder_source = runtime
        if not (runtime / "post-process.sh").is_file():
            decoder_source = previous / (pending[0] if legacy else ".decoder")
        decoder = save_decoder(decoder_source, run, verify=decoder_source != source)
        if process_only:
            for method, job in plan.pending.items():
                check_files(plan.raw(method), job.reuse)
        for method in cached + plan.partial:
            if legacy:
                reuse_capture(plan.raw(method), run / method / "run", probe_files(
                    (previous / method / "hbswitch_dbg.tcl").read_text(), VARIANTS[case][method]["trace_debug"]))
            else:
                shutil.copytree(previous / method, run / method, copy_function=os.link)
        # When extending an earlier run, an interruption must not hide the
        # original probes of methods that are still waiting for the board.
        save_progress = not process_only and (not force or not previous)
        if save_progress:
            for method in pending[1:]:
                if plan.pending[method].reuse:
                    shutil.copytree(previous / method, run / method, copy_function=os.link)
        ready = list(cached)
        for method in pending:
            # Finish and validate the active method before stopping at this boundary.
            if stop is not None and stop.is_set():
                return
            run_method(case, method, runtime, decoder, run, plan, scripts, scope, ready)
            ready.append(method)
            if save_progress and method != pending[-1]:
                switch_link(history / ".available", run)

        if crosscheck:
            link_comparison(root, run)
        switch_link(history / ".available", run)
        if plan.complete and not crosscheck:
            switch_link(current, run)
            print(f"Published {case} measurements to {current}", flush=True)
        else:
            print(f"Saved validated FPGA methods at {run}", flush=True)
