"""Run FPGA experiments with the pinned designs and named statistics."""

import json
from pathlib import Path


VARIANTS = json.loads(Path(__file__).with_name("variants.json").read_text(encoding="utf-8"))


__all__ = ["VARIANTS"]
