"""Case selection shared by the experiment and plotting commands."""

from .experiments.fpga import VARIANTS
from .experiments.ns3.config import BACKBONE, MOTIVATION


CROSSCHECK_METHODS = ("bbm", "dt")
NS3_CASES = (*BACKBONE, "leaf-spine-ai")
FPGA = tuple(VARIANTS)
CASES = (*NS3_CASES, *FPGA, "crosscheck")
GROUPS = {
    "ns3-main": NS3_CASES,
    "themis-sweep": NS3_CASES,
    "fpga": FPGA,
    "main": (*NS3_CASES, *FPGA),
    "all": CASES,
}


def add_case_argument(parser):
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument("--case", choices=(*CASES, *GROUPS), action="append",
                           help="Select one group or case. A workload name includes its Themis sweep.")
    selection.add_argument("--list", action="store_true", help="List supported groups and cases and exit.")
    parser.add_argument("--workload", choices=NS3_CASES,
                        help="Limit ns3-main or themis-sweep to one workload.")


def selected_cases(parser, args):
    if args.list:
        print(*GROUPS, *CASES, sep="\n")
        parser.exit()
    if len(args.case) != 1:
        parser.error("Specify --case only once. Use --case all to select every case.")
    args.case, = args.case
    if args.workload:
        if args.case not in ("ns3-main", "themis-sweep"):
            parser.error("--workload requires --case ns3-main or themis-sweep")
        return (args.workload,)
    return GROUPS.get(args.case, (args.case,))


def ns3_groups(case):
    """A legacy workload name and 'all' select both views of the same raw data."""
    if case == "themis-sweep":
        return ("themis-sweep",)
    if case in ("main", "ns3-main"):
        return ("ns3-main",)
    return ("ns3-main", "themis-sweep")


def ns3_experiments(case, scenes):
    """Each selected paper group runs once per workload."""
    for group in ns3_groups(case):
        for workload in scenes:
            if workload in NS3_CASES:
                yield group, workload
    if "crosscheck" in scenes:
        yield "crosscheck", MOTIVATION


def fpga_experiments(scenes, method=None):
    """A scenario/method pair always uses the same capture across paper groups."""
    for scenario in scenes:
        if scenario in FPGA:
            names = (method,) if method else VARIANTS[scenario]
            for name in names:
                yield "fpga", scenario, name
    if "crosscheck" in scenes:
        for name in CROSSCHECK_METHODS:
            yield "crosscheck", "scenario-2", name
