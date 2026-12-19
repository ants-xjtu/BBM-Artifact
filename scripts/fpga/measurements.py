"""Map the FPGA figures to native ILA signal names and decoded tables."""

from importlib import import_module

from ..appendix.crosscheck.config import CROSSCHECK_METHODS

USAGE = ("sram_usage", "dram_usage")
# Both read and write rates come from the same packed ILA signal.
COMPARISON_SIGNALS = (*USAGE, "buffer_throughput")


def port_config(case):
    return import_module(f"scripts.appendix.fpga-supplement.{case}.config").PORT_UTILIZATION_CONFIG


def signals_for(case, method, scope):
    """Return one selector per board capture, in a stable order."""
    if scope == "crosscheck":
        return COMPARISON_SIGNALS

    ports = port_config(case)["active_ports"]
    bbm = method == "bbm"
    # Figures 3–7 and 10–13. Figure 11 uses per-queue DRAM occupancy only.
    signals = [] if bbm and case == "scenario-2" else list(USAGE)
    if not bbm and case != "scenario-1":
        signals.append("total_dropped_pkt")
    if bbm or case == "scenario-1":
        signals.append("buffer_throughput")
    if bbm and case in ("scenario-2", "scenario-3"):
        signals.extend(f"dram_voq_len_{p}" for p in ports)
    if not bbm and case in ("scenario-1", "scenario-4"):
        # Migration time is the latest of the queues' first transitions. In dt-2d2s,
        # queues 0 and 1 are pinned to SRAM and never transition.
        movable = (2, 3) if method == "dt-2d2s" else ports
        signals.extend(f"voq_state_{p}" for p in movable)

    if scope in ("fpga", "all"):
        # Figure 31 needs the measured backlog, even where Figures 32–34
        # also use separate SRAM and DRAM occupancy measurements.
        signals.extend(("port_tx", "cell_tx"))
        signals.extend(f"voq_len_{p}" for p in ports)
        if bbm and case != "scenario-4":
            for p in ports:
                signals.extend((f"sram_voq_len_{p}", f"dram_voq_len_{p}"))
    if scope == "all" and case == "scenario-2" and method in CROSSCHECK_METHODS:
        signals.extend(COMPARISON_SIGNALS)
    return tuple(dict.fromkeys(signals))


def decoded_files(signals):
    """The native decoder only emits tables for signals in the merged trace."""
    names = {"ila_raw.csv"}
    for signal in signals:
        if signal == "buffer_throughput":
            names.update(f"dram_{op}_throughput.csv" for op in ("read", "write", "total"))
        elif signal in USAGE:
            names.add(signal.replace("_usage", "_buffer_usage.csv"))
        elif signal == "total_dropped_pkt":
            names.add("tm_dropped_pkts.csv")
        elif signal in ("port_tx", "cell_tx"):
            names.add("port.csv")
        elif signal.startswith(("sram_voq_len_", "dram_voq_len_", "voq_len_", "voq_state_")):
            names.add(signal.rsplit("_", 1)[0] + ".csv")
    return sorted(names)
