"""Write scenario-level FPGA summaries after method tasks complete."""

from scripts.layout import FPGA_SUPPLEMENT, PORT_SUMMARY

from . import VARIANTS
from .measurements import port_config


def summary_path(root, scenario):
    return root / "results" / FPGA_SUPPLEMENT / scenario / PORT_SUMMARY


def _missing_port_inputs(root, scenario):
    config = port_config(scenario)
    directory = summary_path(root, scenario).parent
    missing = []
    for method, _ in config["methods"]:
        for name in ("port.csv", "voq_len.csv"):
            path = directory / method / name
            if not path.is_file() or not path.stat().st_size:
                missing.append(path)
    return missing


def summarize_scenario(root, scenario, *, dry_run=False):
    """Refresh the Figure 31 table when every configured method has its traces."""
    if scenario not in VARIANTS:
        raise ValueError(f"Unknown FPGA scenario: {scenario}")
    target = summary_path(root, scenario)
    if dry_run:
        print(f"  Write {target} when all methods have port and queue measurements.", flush=True)
        return False

    missing = _missing_port_inputs(root, scenario)
    if missing:
        names = ", ".join(str(path) for path in missing)
        print(f"  Deferring {target}. Missing port measurements: {names}.", flush=True)
        return False

    from .port_summary import write_port_summary

    write_port_summary(target, scenario)
    print(f"  Wrote {target}", flush=True)
    return True


__all__ = ["summarize_scenario", "summary_path"]
