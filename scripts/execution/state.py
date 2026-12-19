"""Per-point ns-3 input fingerprints and atomic completion records."""

from __future__ import annotations

from functools import lru_cache
import hashlib
import json
import os
import stat
from pathlib import Path
from tempfile import NamedTemporaryFile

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
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _hash(path):
    try:
        info = path.stat()
    except FileNotFoundError:
        return None
    return _digest(path, info.st_size, info.st_mtime_ns, info.st_ctime_ns, info.st_ino)


def workload_archive(ns3: Path, kind: str) -> Path:
    """The runners and completion checks must use the same archived inputs."""
    return ns3 / "examples/hybrid-buffer" / BACKBONE / "workload-archive" / kind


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
        traces = workload_archive(ns3, kind) / "50G-400us-400us/prefix-ecmp-8way-timeslice-400us"
        yield from sorted((traces / f"{point}%").glob("trace-*.csv"))
    elif kind == "sndlib":
        yield workload_archive(ns3, kind) / f"50G-{point}%" / "matrix.txt"


def _sha(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _schema1_command(kind, command, runner_hash):
    """Preserve AI completion digests from before the CLI omitted native defaults."""
    if (kind == "leaf-spine-ai" and command == [f"./{PROGRAMS[kind][0]}"] and
            runner_hash == "649fc461ed0312f0852da862469bdae4c28020c0b827f8a28fe2547b39a5d71a"):
        return command + ("--workloads alltoallv --group-mode leaf-balanced64 --alltoallv-skew 0.8 "
                          "--num-rounds 1 --bm-profile-labels 0 --enable-tracing 0").split()
    return command


def signature(ns3: Path, kind: str, method: str, point: int | None, settings: tuple[str, ...],
              *, input_cache=None) -> str:
    """Fingerprint one canonical single-method, single-point invocation."""
    environment = ["NS_ATTRIBUTE_DEFAULT", "NS_GLOBAL_VALUE"]
    if kind == "leaf-spine-ai":
        environment.extend(("RDMA_INITIAL_RATE", "RDMA_WINDOW_BDPS", "RDMA_DATA_TC",
                            "STOP_TIME_MS", "MEASURE_WINDOW_US", "BM_PROFILES"))
    # Exclude scheduler controls and lists. The method and point are explicit.
    ignored = {"--parallel", "--max-parallel", "--bms",
               "--baseline-bm", "--ablation-bm", "--themis-varients-bm", "--loads",
               "--message-size-mb", "--start-load-percent", "--end-load-percent",
               "--step-load-percent", "--run-root", "--results-root"}
    command = []
    args = iter(settings)
    for arg in args:
        if arg.partition("=")[0] in ignored:
            if "=" not in arg:
                next(args, None)
        else:
            command.append(arg)
    # Each backbone load has its own input files, shared across policies.
    if input_cache is None:
        input_cache = {}
    key = (ns3, kind, point if kind in ("mawi-trace", "sndlib") else None)
    if key not in input_cache:
        input_cache[key] = [(str(path.relative_to(ns3)), _hash(path)) for path in _inputs(*key)]
    files = input_cache[key]
    command = _schema1_command(kind, command, files[0][1])
    return _sha([1, kind, method, point, command, {k: os.getenv(k) for k in environment}, files])


def _outputs(directory, kind):
    """Track native results and completion files without parsing measurement data."""
    if kind == MOTIVATION:
        suffix = f"star-sim-test-05-{directory.name}.csv"
        yield directory / "run.log"
        for memory in ("sram", "dram"):
            yield directory / memory / f"{memory}-buffer-usage-{suffix}"
        yield directory / "dram" / f"dram-throughput-{suffix}"
        return
    if kind == "leaf-spine-ai":
        yield directory / "run.log"
        yield directory / "reproducibility-config.txt"
        for pattern in ("ai-flows-*.csv", "ai-jct-*.csv", "switch-summary-*.csv"):
            matches = list(directory.glob(pattern))
            if len(matches) != 1:
                raise ValueError(f"Expected one {pattern} in {directory}")
            yield matches[0]
        return
    if kind == "mawi-trace":
        yield directory / "run-complete.json"
        name = "star-sim-backbone-trace"
    else:
        yield directory / "case.status"
        yield directory / "reproducibility-config.txt"
        yield directory / "input-matrix.txt"
        load = directory.name.replace("%", "pct")
        name = f"star-sim-backbone-matrix-random-brain-{load}-{directory.parent.name}"
    yield directory / "flow-monitor" / f"flow-monitor-{name}.xml"
    yield directory / f"tm-stats-{name}.csv"
    yield directory / "stats" / f"voq-stats-{name}.csv"


def _snapshot(directory, kind):
    versions = {}
    for path in _outputs(directory, kind):
        info = path.stat()
        if not stat.S_ISREG(info.st_mode) or not info.st_size:
            raise ValueError(f"Missing or empty result: {path}")
        versions[str(path.relative_to(directory))] = [info.st_size, info.st_mtime_ns]
    return versions


def _check_completion(directory, kind):
    # A failed native batch can still contain successful points. MAWI writes its
    # run-complete.json only on success. The other runners report status separately.
    if kind == "sndlib":
        if (directory / "case.status").read_text().strip() != "OK":
            raise ValueError("unsuccessful SNDlib run")
    elif kind in ("leaf-spine-ai", MOTIVATION):
        log = directory / "run.log"
        with log.open("rb") as stream:
            stream.seek(max(0, log.stat().st_size - 4096))
            tail = stream.read()
        if b"Simulation Done at sim time:" not in tail or (
                kind == "leaf-spine-ai" and b"[Tracker] All rounds completed." not in tail):
            raise ValueError("incomplete simulation")


def reusable(directory: Path, signature: str, kind: str) -> bool:
    try:
        data = json.loads((directory / MARKER).read_text(encoding="utf-8"))
        return (data["schema"] == 1 and data["kind"] == kind and data["signature"] == signature
                and data["outputs"] == _snapshot(directory, kind))
    except (OSError, ValueError, KeyError, TypeError):
        return False


def record(directory: Path, signature: str, kind: str) -> None:
    try:
        _check_completion(directory, kind)
        outputs = _snapshot(directory, kind)
    except (OSError, ValueError) as error:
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
