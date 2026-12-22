"""Execute one FPGA scenario and method, then publish its decoded tables."""

import os
from pathlib import Path
import sys

from scripts.execution.common import execute
from scripts.layout import check_table_path
from . import VARIANTS
from .measurements import signals_for, tables_for
from .summary import summarize_scenario, summary_path


DEFAULT_IMAGES = "rebuild"


def add_image_argument(parser, help_text):
    parser.add_argument("--fpga-images", choices=("prebuild", "rebuild"), default=DEFAULT_IMAGES,
                        help=help_text + " (default: %(default)s).")


def _script_command(fpga, script, *args):
    return ["bash", str(fpga / script), *map(str, args)]


def _execute_script(fpga, dry_run, script, *args):
    env = os.environ.copy()
    env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env["PATH"]
    execute(_script_command(fpga, script, *args), cwd=fpga, dry_run=dry_run, env=env)


def _task_paths(root, task, image_source):
    if task.scenario not in VARIANTS:
        raise ValueError(f"Unknown FPGA scenario: {task.scenario}")
    if task.method not in VARIANTS[task.scenario]:
        raise ValueError(f"Unknown FPGA method {task.method!r} for {task.scenario}")

    fpga = root / "fpga"
    capture_group = "crosscheck" if task.scope == "crosscheck" else task.scenario
    raw = fpga / "results" / capture_group / task.method / "run"
    images = root / "bitstreams" / task.scenario / task.method / image_source
    tables = tables_for(task.scenario, task.method, task.scope)
    outputs = {root / "results" / directory: names for directory, names in tables.items()}
    return fpga, raw, images, outputs


def _check_outputs(outputs):
    for directory, names in outputs.items():
        for name in names:
            check_table_path(directory / name)


def execute_fpga_task(root, task, args, *, last_in_scenario=False):
    """Run the capture and decode for one scenario/method task synchronously."""
    image_source = getattr(args, "fpga_images", DEFAULT_IMAGES)
    dry_run = args.dry_run
    fpga, raw, images, outputs = _task_paths(root, task, image_source)
    signals = signals_for(task.scenario, task.method, outputs)

    summary = summary_path(root, task.scenario) if task.scope == "fpga" else None
    if not dry_run:
        _check_outputs(outputs)
        if summary is not None:
            check_table_path(summary)
    _execute_script(fpga, dry_run, "run.sh", "-o", raw, "--image-dir", images, *signals)

    if summary is not None and not dry_run:
        # Only re-decoding can invalidate the prior all-method summary.
        summary.unlink(missing_ok=True)

    postprocess_args = ["-i", raw]
    for directory, names in outputs.items():
        postprocess_args.extend(("-o", directory, "-f", ",".join(names)))
    _execute_script(fpga, dry_run, "post-process.sh", *postprocess_args)

    if task.scope == "fpga" and last_in_scenario:
        summarize_scenario(root, task.scenario, dry_run=dry_run)


__all__ = ["DEFAULT_IMAGES", "VARIANTS", "add_image_argument", "execute_fpga_task"]
