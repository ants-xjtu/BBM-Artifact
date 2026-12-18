"""Migration and SRAM saturation annotations for Figures 3(a) and 4(a)."""

from scripts.common.fpga.drop_markers import annotate_packet_drops
from scripts.motivation.migration import annotate_migration, migration_point


def customize_dt_buffer(plot, data, scenario):
    time_us, sram_mb = migration_point(data, 35)
    annotate_migration(plot, time_us, 1.2, "Migrate to DRAM", (time_us + 5, sram_mb - 0.8))

    # Figure 3(a) marks the part of the trace where SRAM is saturated.
    times = data["sram_time_us"]
    occupancy = data["sram_usage_mb"]
    full = (occupancy > 1.78) & times.between(0, scenario.max_time_us)
    if full.any():
        times, occupancy = times[full], occupancy[full]
        annotate_packet_drops(
            plot, times, occupancy,
            markevery=510,
            target=(times.iloc[0] - 2, occupancy.iloc[0]),
            position=(0.01, 0.9),
        )


def customize_2d2s_buffer(plot, data, scenario):
    plot.ax.legend(loc="upper right", bbox_to_anchor=(1, 0.8))
    time_us, sram_mb = migration_point(data, 35)
    # Keep the label above the legend even when the measured SRAM peak shifts.
    annotate_migration(
        plot, time_us, sram_mb + 0.1, "2 queues migrate to DRAM",
        (time_us + 8, 0.91 * scenario.max_buffer_mb),
    )
