"""Themis identifiers shared by ns-3 evaluation and appendix readers."""


BASELINE = (8, 0.25)
ORIGINAL = "themis"
GROUPS = {
    "fixed-in0p25": tuple((out, 0.25) for out in (2, 4, 8, 16)),
    "fixed-out8": tuple((8, inp) for inp in (0.125, 0.25, 0.5, 1.0)),
    "fixed-ratio32": ((4, 0.125), BASELINE, (16, 0.5)),
    "varying-ratio": ((2, 1.0), (4, 0.5), BASELINE, (16, 0.125)),
}
PLOTTED_PAIRS = tuple(dict.fromkeys(pair for pairs in GROUPS.values() for pair in pairs))


def key(pair):
    """Translate a paper label to the BM identifier used by the simulator."""
    if pair == ORIGINAL:
        return ORIGINAL
    out, inp = pair
    return f"themis-sbm-o{out:g}-i{inp:g}".replace(".", "p")


def legend_label(pair):
    if pair == ORIGINAL:
        return "Original Themis"
    return f"Themis-sbm ({pair[0]:g}/{pair[1]:g})"


METHODS = (ORIGINAL, *(key(pair) for pair in PLOTTED_PAIRS))
