"""Migration and packet-drop annotations for the reactive policies in Figure 7."""

from scripts.common.fpga.drop_markers import annotate_packet_drops, visible_drops
from scripts.motivation.migration import annotate_migration, migration_point


MIGRATION_LINE_SPACING = 1.2


def customize_dt_buffer(plot, data, scenario):
    time_us, sram_mb = migration_point(data, 19)
    plot.ax.set_xlim(left=-30)
    annotate_migration(
        plot, time_us, sram_mb, "Migrate", (time_us - 10, sram_mb + 0.3),
        ha="right", linespacing=MIGRATION_LINE_SPACING,
    )
    times, occupancy = visible_drops(data, scenario)
    if times.size:
        annotate_packet_drops(
            plot, times, occupancy,
            markevery=max(1, times.size // 3),
            target=(times[times.size // 2], occupancy[0] + 0.1),
            position=(0.3, 0.8),
        )


def customize_2d_buffer(plot, data, scenario):
    time_us, sram_mb = migration_point(data, 4)
    plot.ax.set_xlim(left=-40)
    annotate_migration(
        plot, time_us, sram_mb, "Migrate", (time_us - 8, sram_mb + 0.5),
        ha="right", linespacing=MIGRATION_LINE_SPACING,
    )
    times, occupancy = visible_drops(data, scenario)
    if times.size:
        annotate_packet_drops(
            plot, times, occupancy,
            markevery=max(1, times.size // 3),
            target=(times[0], occupancy[0]),
            position=(0.1, 0.95),
        )
