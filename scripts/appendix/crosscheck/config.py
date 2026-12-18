"""Figures 24 and 25 compare both implementations over the same time window."""

CROSSCHECK_METHODS = ("bbm", "dt")
CROSSCHECK_IMPLEMENTATIONS = (("hw", "-", "-HW"), ("sw", "-", ""))
CROSSCHECK_METRICS = (
    ("sram", "SRAM occupancy", "Occupancy (MB)"),
    ("dram", "DRAM occupancy", "Occupancy (MB)"),
    ("read", "DRAM read bandwidth", "Bandwidth (Gbps)"),
    ("write", "DRAM write bandwidth", "Bandwidth (Gbps)"),
)
CROSSCHECK_CONFIG = {
    "name": "differentiation",
    "bin_us": 5,
    "window_us": 300,
    "ticks_us": (0, 100, 200),
    "compact_ticks": True,
}
