"""Per-point ns-3 input fingerprints and atomic completion records."""

from __future__ import annotations

import csv
from datetime import datetime, timedelta
from functools import lru_cache
import hashlib
from importlib import import_module
import json
import math
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from scripts.appendix.crosscheck import summarize as crosscheck
from .planner import MOTIVATION


MARKER = ".bbm-complete.json"
BACKBONE = "star-sim-backbone-tests"
PROGRAMS = {
    "mawi-trace": ("run-star-sim-backbone-pcap-trace.sh", BACKBONE,
                   "star-sim-backbone-trace", "topologyBackBoneStar128x50G.yaml"),
    "sndlib": ("run-star-sim-backbone-traffic-matrix.sh", BACKBONE,
               "star-sim-backbone-matrix", "topologyBackBoneStar128x50G.yaml"),
    "leaf-spine-ai": ("run-leaf-spine-ai-workload-8x16x8-400g.sh", "leaf-spine-ai-workload",
                      "hybrid-buffer-test-leaf-spine-ai-workload", "topology400GLeafSpine8x16x8.yaml"),
    MOTIVATION: ("run-motivation.sh", "star-sim-motivation-tests",
                 MOTIVATION, "topologyMotivation02.yaml"),
}


@lru_cache(maxsize=4096)
def _digest(path, size, modified, changed, inode):
    # A build can replace binaries in the middle of a run. Cache by file version.
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _hash(path):
    try:
        info = path.stat()
    except FileNotFoundError:
        return None
    return _digest(path, info.st_size, info.st_mtime_ns, info.st_ctime_ns, info.st_ino)


@lru_cache(maxsize=4)
def _epochs(root):
    start = datetime(2012, 9, 1)
    return tuple(root / f"demandMatrix_1min_{start + timedelta(hours=i):%Y%m%d-%H%M}_brain.xml"
                 for i in range(720))


def sndlib_matrix_id(ns3: Path) -> str:
    """Scope the native matrix cache to its converter and September XML contents."""
    example = ns3 / "examples/hybrid-buffer"
    epochs = _epochs(example / "sndlib/directed-brain-1hour-over-375day")
    return _sha([_hash(ns3 / PROGRAMS["sndlib"][0]),
                 _hash(example / "tools/convert-sndlib-xml-to-backbone-matrix.py"),
                 *(_hash(path) for path in epochs)])[:24]


def _inputs(ns3, kind, point):
    runner, scenario, program, topology = PROGRAMS[kind]
    example = ns3 / "examples/hybrid-buffer"
    yield ns3 / runner
    yield example / scenario / f"{program}.cc"
    configs = example / scenario / "scenarios"
    yield configs / topology
    # The topology references a separate DRAM timing file relative to its directory.
    yield from sorted(configs.glob("hbm*.yaml"))
    yield example / scenario / "CMakeLists.txt"
    for source in (example / "helper", example / "applications",
                   ns3 / "src/traffic-control/model", ns3 / "src/traffic-control/helper"):
        yield from sorted(p for p in source.glob("*") if p.suffix in (".cc", ".h"))
    yield ns3 / "switch_HBM_config.yaml"
    yield ns3 / "third-party/ramulator/libramulator.so"
    binary = ns3 / "build/examples/hybrid-buffer" / f"ns3.37-{program}"
    profile = "optimized" if os.access(f"{binary}-optimized", os.X_OK) else "default"
    yield Path(f"{binary}-{profile}")
    yield from sorted((ns3 / "build/lib").glob(f"libns3.*-{profile}.so"))
    if kind == "mawi-trace":
        yield example / "tools/run_pcap_trace_pipeline.py"
        traces = example / BACKBONE / "traces/50G-400us-400us/prefix-ecmp-8way-timeslice-400us"
        yield from sorted((traces / f"{point}%").glob("trace-*.csv"))


def _sha(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _schema1_command(ns3, kind, command, runner_hash):
    """Keep existing completion digests when omitting defaults from the CLI.

    Schema 1 stores only a digest. Expand the known defaults for fingerprinting
    only, and only for the exact native scripts that supplied those defaults.
    """
    pinned = {
        "mawi-trace": "6b207e2d3f785a33b01d6f17b6a6601ff5f21c4d21786f1a81d5ae21bc486e8d",
        "sndlib": "89a37bae1ccd643cf4ce4332842f8a6463904ea505761e6f6af8b830f160f0b3",
        "leaf-spine-ai": "649fc461ed0312f0852da862469bdae4c28020c0b827f8a28fe2547b39a5d71a",
    }
    if kind not in pinned or runner_hash != pinned[kind]:
        return command
    base = [f"./{PROGRAMS[kind][0]}"]
    if kind == "leaf-spine-ai" and command == base:
        return base + ("--workloads alltoallv --group-mode leaf-balanced64 --alltoallv-skew 0.8 "
                       "--num-rounds 1 --bm-profile-labels 0 --enable-tracing 0").split()
    shared = ("--enable-baseline --no-summary-data --port-count 128 --flow-start-mode random "
              "--flow-start-mean-us 20 --enable-tracing 1 --pkt-size 996").split()
    if kind == "mawi-trace" and command == base:
        traces = ns3 / "examples/hybrid-buffer" / BACKBONE / "traces"
        options = ("--skip-generate 1 --destination-key prefix-ecmp --ecmp-width 8 "
                   "--hash-time-slice-us 400 --segment-us 400 --input-bin-us 400 "
                   "--link-gbps 50 --num-segments 128").split()
        return [*base, "--trace-root", str(traces), *options, *shared]
    if kind == "sndlib" and len(command) == 3 and command[:2] == [*base, "--epoch-xml"]:
        options = ("--aggregate-epochs --aggregate-epoch-count 720 --epoch-sample-count 1 "
                   "--epoch-duration-us 400 --matrix-mode group_weighted --group-hash-mode direct "
                   "--port-rate-gbps 50").split()
        return [*base, "--kind", "brain", *command[1:], *options, *shared]
    return command


def signature(ns3: Path, kind: str, method: str, point: int | None, settings: tuple[str, ...]) -> str:
    """Fingerprint one canonical single-method, single-point invocation."""
    environment = ["NS_ATTRIBUTE_DEFAULT", "NS_GLOBAL_VALUE"]
    if kind == "leaf-spine-ai":
        environment.extend(("RDMA_INITIAL_RATE", "RDMA_WINDOW_BDPS", "RDMA_DATA_TC",
                            "STOP_TIME_MS", "MEASURE_WINDOW_US", "BM_PROFILES"))
    # Exclude scheduler controls and lists. The method and point are explicit.
    ignored = {"--parallel", "--max-parallel", "--matrix-prepare-parallel", "--bms",
               "--baseline-bm", "--ablation-bm", "--themis-varients-bm", "--loads",
               "--message-size-mb", "--start-load-percent", "--end-load-percent",
               "--step-load-percent", "--matrix-base", "--run-root", "--results-root"}
    command = []
    args = iter(settings)
    for arg in args:
        if arg.partition("=")[0] in ignored:
            if "=" not in arg:
                next(args, None)
        else:
            command.append(arg)
    files = [(str(path.relative_to(ns3)), _hash(path)) for path in _inputs(ns3, kind, point)]
    command = _schema1_command(ns3, kind, command, files[0][1])
    if kind == "sndlib":
        files.append(("sndlib-matrix", sndlib_matrix_id(ns3)))
    return _sha([1, kind, method, point, command, {k: os.getenv(k) for k in environment}, files])


def _config(path):
    return dict(line.split("=", 1) for line in path.read_text(encoding="utf-8").splitlines())


def _sample(path, *fields):
    # Native counter traces can be hundreds of MB. Leave full reduction to processing.
    with path.open(newline="", encoding="ascii") as stream:
        row = next(csv.DictReader(stream, strict=True))
        if None in row or None in row.values() or not all(math.isfinite(float(row[k])) for k in fields):
            raise ValueError(f"invalid data row in {path}")


def _backbone(directory, kind):
    method = directory.parent.name
    if kind == "mawi-trace":
        marker = directory / "run-complete.json"
        data = json.loads(marker.read_text(encoding="utf-8"))
        # The native runner adds reporting fields after signing the original manifest.
        keys = ("schema", "bm", "load_percent", "target_gbps", "command", "binary_sha256",
                "trace_dir", "trace_sha256", "topology_sha256")
        if (data["schema"] != 1 or not data["completed_at"] or data["bm"] != method
                or f'{data["load_percent"]:g}%' != directory.name
                or f"--bm={method}" not in data["command"]
                or data["signature"] != _sha({key: data[key] for key in keys})):
            raise ValueError("inconsistent MAWI completion marker")
        files = [marker]
        name = "star-sim-backbone-trace"
    else:
        status = directory / "case.status"
        config = directory / "reproducibility-config.txt"
        matrix = directory / "input-matrix.txt"
        data = _config(config)
        if (status.read_text().strip() != "OK" or data["case_id"] != method
                or data["simulator_bm"] != method or data["aggregate_epoch_count"] != "720"
                or data["matrix_file_sha256"] != _hash(matrix)):
            raise ValueError("inconsistent SNDlib case")
        files = [status, config, matrix]
        name = f"star-sim-backbone-matrix-random-brain-{directory.name.replace('%', 'pct')}-{method}"

    xml = directory / "flow-monitor" / f"flow-monitor-{name}.xml"
    with xml.open("rb") as stream:
        head = stream.read(4096)
        stream.seek(max(0, xml.stat().st_size - 64))
        if (not all(token in head for token in (b"<FlowMonitor>", b"<FlowStats>", b"<Flow ",
                                               b"txPackets=", b"rxPackets="))
                or not stream.read().rstrip().endswith(b"</FlowMonitor>")):
            raise ValueError("incomplete FlowMonitor data")
    tm = directory / f"tm-stats-{name}.csv"
    voq = directory / "stats" / f"voq-stats-{name}.csv"
    _sample(tm, "time", "sram_buffered_bytes", "dram_buffered_bytes", "total_dropped_pkts")
    _sample(voq, "time", "port", "priority", "sram_unique_dequeue_pkts", "dram_unique_dequeue_pkts")
    return [*files, xml, tm, voq]


def _ai(directory):
    config = directory / "reproducibility-config.txt"
    data = _config(config)
    if any(data[key] != directory.name for key in ("case_id", "leaf_bm", "spine_bm")):
        raise ValueError("inconsistent AI configuration")
    # Reuse the native checks for complete AllToAllV graphs, JCTs and switch counters.
    reader = import_module("ns3.examples.hybrid-buffer.tools.summarize_leaf_spine_ai_workload")
    result = reader.summarize_workload_run(directory)
    if result["status"] != "OK" or result["job_count"] != 2:
        raise ValueError("incomplete AI run")
    files = [config]
    for pattern in ("ai-flows-*.csv", "ai-jct-*.csv", "switch-summary-*.csv"):
        files.extend(directory.glob(pattern))
    log = directory / "run.log"
    if log.exists():
        with log.open("rb") as stream:
            stream.seek(max(0, log.stat().st_size - 4096))
            tail = stream.read()
        if b"[Tracker] All rounds completed." not in tail or b"Simulation Done at sim time:" not in tail:
            raise ValueError("incomplete AI simulation")
        files.append(log)
    return files


def _motivation(directory):
    suffix = f"star-sim-test-05-{directory.name}.csv"
    files = []
    for memory in ("sram", "dram"):
        usage = directory / memory / f"{memory}-buffer-usage-{suffix}"
        crosscheck._occupancy(usage, memory)
        files.append(usage)
    rates = directory / "dram" / f"dram-throughput-{suffix}"
    crosscheck._throughput(rates)
    files.append(rates)
    log = directory / "run.log"
    if log.exists():
        if "Simulation Done at sim time:" not in log.read_text(encoding="utf-8"):
            raise ValueError("incomplete motivation simulation")
        files.append(log)
    return files


def _snapshot(directory, kind):
    if kind in ("mawi-trace", "sndlib"):
        files = _backbone(directory, kind)
    elif kind == "leaf-spine-ai":
        files = _ai(directory)
    elif kind == MOTIVATION:
        files = _motivation(directory)
    else:
        raise ValueError(f"unsupported ns-3 case: {kind}")
    versions = {}
    for path in files:
        stat = path.stat()
        versions[str(path.relative_to(directory))] = [stat.st_size, stat.st_mtime_ns]
    return versions


_INVALID = (OSError, ValueError, TypeError, KeyError, StopIteration, csv.Error)


def valid_outputs(directory: Path, kind: str) -> bool:
    """Validate native data even when it predates the artifact's own marker."""
    try:
        return bool(_snapshot(directory, kind))
    except _INVALID:
        return False


def reusable(directory: Path, signature: str, kind: str) -> bool:
    try:
        data = json.loads((directory / MARKER).read_text(encoding="utf-8"))
        return (data["schema"] == 1 and data["kind"] == kind and data["signature"] == signature
                and data["outputs"] == _snapshot(directory, kind))
    except _INVALID:
        return False


def record(directory: Path, signature: str, kind: str) -> None:
    try:
        outputs = _snapshot(directory, kind)
    except _INVALID as error:
        raise ValueError(f"incomplete {kind} outputs in {directory}: {error}") from error
    data = {"schema": 1, "kind": kind, "signature": signature, "outputs": outputs}
    stream = NamedTemporaryFile("w", dir=directory, encoding="utf-8", delete=False)
    temporary = Path(stream.name)
    try:
        with stream:
            json.dump(data, stream, sort_keys=True, indent=2)
            stream.write("\n")
        temporary.replace(directory / MARKER)
    finally:
        temporary.unlink(missing_ok=True)
