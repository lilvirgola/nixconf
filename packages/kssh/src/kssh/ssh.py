"""SSH argument parsing, host canonicalization, and process execution."""

import os
import subprocess

OPT_WITH_ARG = {
    "-b", "-c", "-D", "-E", "-e", "-F", "-I", "-i", "-J", "-L",
    "-l", "-m", "-O", "-o", "-p", "-Q", "-R", "-S", "-W", "-w", "-B", "--kitten",
}


def parse_target(args: list[str]) -> str | None:
    """Extract the positional [USER@]HOST argument from an ssh invocation."""
    skip = False
    for arg in args:
        if skip:
            skip = False
            continue
        if arg in OPT_WITH_ARG:
            skip = True
            continue
        if any(arg.startswith(prefix) for prefix in OPT_WITH_ARG if len(prefix) == 2 and arg != prefix):
            continue
        if arg.startswith("-"):
            continue
        return arg
    return None


def resolve_canonical_host(target: str) -> str | None:
    """Resolve the canonical hostname via `ssh -G`."""
    try:
        proc = subprocess.run(
            ["ssh", "-G", target],
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=2,
        )
        if proc.returncode == 0:
            for line in proc.stdout.splitlines():
                if line.startswith("hostname "):
                    parts = line.split()
                    if len(parts) >= 2:
                        return parts[1]
    except (OSError, subprocess.SubprocessError):
        return None
    return None


def exec_ssh(args: list[str]) -> None:
    """Replace current process with `kitten ssh` (or fallback `ssh`)."""
    try:
        os.execvp("kitten", ["kitten", "ssh", *args])
    except FileNotFoundError:
        os.execvp("ssh", ["ssh", *args])
