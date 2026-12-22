"""SRAM drop markers for the four bandwidth allocations in Figure 6."""

from scripts.plot.common.fpga.drop_markers import annotate_packet_drops, visible_drops


def customize_buffer(plot, data, scenario):
    times, occupancy = visible_drops(data, scenario)
    if times.size:
        annotate_packet_drops(
            plot, times, occupancy,
            markevery=max(1, times.size // 6),
            target=(times[times.size // 2], occupancy[-1] + 0.1),
            position=(0.3, 0.64),
        )


def customize_2d1s_buffer(plot, data, scenario):
    """Point to the first drop from the left to clear the DRAM peak."""
    times, occupancy = visible_drops(data, scenario)
    if times.size:
        annotate_packet_drops(
            plot, times, occupancy,
            markevery=max(1, times.size // 6),
            target=(times[0], occupancy[0] + 0.1),
            position=(0.35, 0.6),
            ha="right",
        )
