"""Select native FPGA CSVs by figure and derive the ILA probes they require."""

from importlib import import_module

from scripts.layout import CROSSCHECK, FPGA_EVALUATION, FPGA_SUPPLEMENT, MOTIVATION

USAGE = ("sram_buffer_usage.csv", "dram_buffer_usage.csv")
BANDWIDTH = ("dram_read_throughput.csv", "dram_write_throughput.csv")
PORTS = ("port.csv", "port_throughput.csv", "voq_len.csv")
QUEUES = ("sram_voq_len.csv", "dram_voq_len.csv")

# Figures 3–7. The first scenario infers reads from total requests minus writes.
BASELINES = {
    "scenario-1": (*USAGE, "dram_write_throughput.csv", "dram_total_throughput.csv", "voq_state.csv"),
    "scenario-2": (*USAGE, "tm_dropped_pkts.csv"),
    "scenario-3": (*USAGE, "tm_dropped_pkts.csv"),
    "scenario-4": (*USAGE, "tm_dropped_pkts.csv", "voq_state.csv"),
}
# Figures 10–13. Figures 11 and 12 also use the queue trace shown in the appendix.
BBM = {
    "scenario-1": (*USAGE, *BANDWIDTH),
    "scenario-2": (*BANDWIDTH, "dram_voq_len.csv"),
    "scenario-3": (*USAGE, "dram_write_throughput.csv", "dram_voq_len.csv"),
    "scenario-4": (*USAGE, *BANDWIDTH),
}


def tables_for(case, method, scope):
    """Keep the complete table set for each raw capture, including appendix traces."""
    if scope == "crosscheck":
        return {CROSSCHECK / "fpga" / method: (*USAGE, *BANDWIDTH)}
    if scope != "fpga":
        raise ValueError(f"Unknown FPGA scope: {scope}")
    if method == "bbm":
        tables = {FPGA_EVALUATION / case / method: BBM[case]}
    else:
        tables = {MOTIVATION / case / method: BASELINES[case]}
    queues = QUEUES if method == "bbm" and case != "scenario-4" else ()
    tables[FPGA_SUPPLEMENT / case / method] = (*PORTS, *queues)
    return tables


def port_config(case):
    """Use the Figure 31 port selection for both capture and summarization."""
    config = import_module(f"scripts.plot.appendix.fpga-supplement.{case}.config")
    return config.PORT_UTILIZATION_CONFIG


def signals_for(case, method, tables):
    """Capture each probe once, even when multiple figures share the decoded data."""
    ports = port_config(case)["active_ports"]
    # Queues 0 and 1 of dt-2d2s are pinned to SRAM and never migrate.
    movable = (2, 3) if method == "dt-2d2s" else ports
    probes = {
        "sram_buffer_usage.csv": ("sram_usage",),
        "dram_buffer_usage.csv": ("dram_usage",),
        "tm_dropped_pkts.csv": ("total_dropped_pkt",),
        "voq_state.csv": tuple(f"voq_state_{p}" for p in movable),
        "port.csv": ("port_tx", "cell_tx"),
        "port_throughput.csv": ("port_tx", "cell_tx"),
        **{name: ("buffer_throughput",) for name in (*BANDWIDTH, "dram_total_throughput.csv")},
        **{f"{key}.csv": tuple(f"{key}_{p}" for p in ports)
           for key in ("voq_len", "sram_voq_len", "dram_voq_len")},
    }
    selected = [probe for names in tables.values() for name in names for probe in probes[name]]
    return tuple(dict.fromkeys(selected))
