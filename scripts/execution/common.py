"""Synchronous command execution shared by both platform runners."""

import shlex
import subprocess


def execute(command, *, cwd, dry_run, env=None):
    args = list(map(str, command))
    print("+", shlex.join(args), flush=True)
    if not dry_run:
        subprocess.run(args, cwd=cwd, check=True, env=env)
