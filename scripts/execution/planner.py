"""Expand paper selections into ordered batches without touching either platform."""

from dataclasses import dataclass
from itertools import product

from scripts.appendix.crosscheck.config import CROSSCHECK_METHODS
from scripts.cases import BACKBONE, FPGA, NS3_CASES, ns3_groups
from scripts.evaluation.ablation.summarize import METHODS as ABLATION
from scripts.evaluation.ns3 import ai, backbone, themis
from scripts.fpga.runner import VARIANTS

MOTIVATION = "star-sim-motivation-02"


@dataclass(frozen=True)
class Task:
    group: str
    scenario: str
    methods: tuple[str, ...]
    points: tuple[int | None, ...] = (None,)

    @property
    def platform(self):
        return "fpga" if self.scenario in FPGA else "ns3"

    def grid(self):
        return product(self.methods, self.points)


def workload_task(group, scenario):
    if group == "themis-sweep":
        methods = themis.METHODS
    elif scenario in BACKBONE:
        methods = tuple(dict.fromkeys((*backbone.METHODS, *ABLATION)))
    else:
        methods = tuple(key for key, _ in ai.METHODS)
    points = backbone.LOADS if scenario in BACKBONE else ai.MESSAGE_SIZES
    return Task(group, scenario, methods, points)


def build_plan(case, scenes, method=None, platform=None):
    """Run main workloads and FPGA scenarios before the sweep and crosscheck."""
    tasks = []
    workloads = [s for s in scenes if s in NS3_CASES]
    groups = ns3_groups(case)
    if "ns3-main" in groups:
        tasks.extend(workload_task("ns3-main", s) for s in workloads)
    for scenario in scenes:
        if scenario in FPGA:
            methods = (method,) if method else VARIANTS[scenario]
            tasks.extend(Task("fpga", scenario, (name,)) for name in methods)
    if "themis-sweep" in groups:
        tasks.extend(workload_task("themis-sweep", s) for s in workloads)
    if "crosscheck" in scenes:
        if platform != "fpga":
            tasks.append(Task("crosscheck", MOTIVATION, CROSSCHECK_METHODS))
        if platform != "ns3":
            tasks.append(Task("crosscheck", "scenario-2", CROSSCHECK_METHODS))
    return tasks


def batches(task, pending):
    """Batch only identical missing grids. MAWI accepts a contiguous range."""
    grids = {}
    for method in task.methods:
        points = tuple(p for p in task.points if (method, p) in pending)
        if points:
            grids.setdefault(points, []).append(method)
    for points, methods in grids.items():
        start = 0
        if task.scenario == "mawi-trace":
            for i in range(1, len(points)):
                if points[i] != points[i - 1] + 10:
                    yield Task(task.group, task.scenario, tuple(methods), points[start:i])
                    start = i
        yield Task(task.group, task.scenario, tuple(methods), points[start:])
