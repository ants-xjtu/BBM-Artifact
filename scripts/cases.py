"""Case selection shared by the experiment and plotting commands."""

BACKBONE = ("sndlib", "mawi-trace")
NS3_CASES = (*BACKBONE, "leaf-spine-ai")
# Scenario selectors and their original combined capture directory names.
FPGA = {
    "scenario-1": "pathological",
    "scenario-2": "differentiation",
    "scenario-3": "granularity",
    "scenario-4": "reactive",
}


def add_case_argument(parser, cases):
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument("--case", choices=(*cases, "all"), action="append",
                           help="Select one case or all cases.")
    selection.add_argument("--list", action="store_true", help="List supported cases and exit.")


def selected_cases(parser, args, cases):
    if args.list:
        print(*cases, "all", sep="\n")
        parser.exit()
    if len(args.case) != 1:
        parser.error("Specify --case only once. Use --case all to select every case.")
    name, = args.case
    return cases if name == "all" else (name,)
