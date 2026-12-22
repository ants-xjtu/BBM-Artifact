"""Turn selected experiments into one task per native run script invocation."""

from scripts.cases import CROSSCHECK_METHODS, fpga_experiments, ns3_experiments
from scripts.experiments.ns3.config import methods_for
from .tasks import FPGATask, NS3Task


def build_plan(case, scenes, method=None, platform=None):
    """Preserve the order of experiments within each platform."""
    tasks = []
    if platform != "fpga":
        for group, workload in ns3_experiments(case, scenes):
            methods = CROSSCHECK_METHODS if group == "crosscheck" else methods_for(group, workload)
            tasks.append(NS3Task(group, workload, methods))
    if platform != "ns3":
        tasks.extend(FPGATask(*experiment) for experiment in fpga_experiments(scenes, method))
    return tasks
