"""SRAM drop markers for the three placement policies in Figure 5."""

from scripts.plot.common.fpga.drop_markers import annotate_packet_drops, visible_drops


def customize_buffer(plot, data, scenario):
    times, occupancy = visible_drops(data, scenario)
    if times.size:
        annotate_packet_drops(
            plot, times, occupancy,
            markevery=max(1, times.size // 2),
            target=(times[-1] + 2, occupancy[-1]),
            position=(0.3, 0.45),
        )
