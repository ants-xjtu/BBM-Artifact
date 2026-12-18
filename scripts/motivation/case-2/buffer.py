from scripts.common.fpga.drop_markers import annotate_packet_drops


LARGE_DRAM_MAX_BUFFER_MB = 4.5


def customize_dt_buffer(plot, data, scenario):
    annotate_packet_drops(
        plot,
        data,
        scenario,
        annotation_xytext=(0.3, 0.45),
        max_markers=2,
    )


def customize_large_dram_buffer(plot, data, scenario):
    customize_dt_buffer(plot, data, scenario)
    plot.ax.set_ylim(0, LARGE_DRAM_MAX_BUFFER_MB)


def customize_small_dram_buffer(plot, data, scenario):
    customize_dt_buffer(plot, data, scenario)
