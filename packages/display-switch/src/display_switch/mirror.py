"""Lifecycle management for detached wl-mirror fullscreen streams."""

from __future__ import annotations

import os
import shutil
import signal
import subprocess
import time

from .models import MirrorSession
from .state import RuntimeState


def is_pid_alive(pid: int) -> bool:
    """Return True if process with PID exists (and is not a zombie)."""
    if pid <= 0:
        return False
    stat_path = f"/proc/{pid}/stat"
    if os.path.exists(stat_path):
        try:
            with open(stat_path, encoding="utf-8") as fh:
                content = fh.read()
            rparen = content.rfind(")")
            if rparen != -1 and len(content) > rparen + 2:
                state_char = content[rparen + 2]
                if state_char == "Z":
                    return False
        except OSError:
            pass
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def get_active_mirror(state: RuntimeState) -> MirrorSession | None:
    """Return the active MirrorSession if at least one tracked wl-mirror PID is alive."""
    if state.mirror is None:
        return None
    live_pids = {
        target: pid for target, pid in state.mirror.pids.items() if is_pid_alive(pid)
    }
    if not live_pids:
        return None
    return MirrorSession(
        source=state.mirror.source,
        targets=[t for t in state.mirror.targets if t in live_pids],
        pids=live_pids,
    )


def stop_mirrors(state: RuntimeState, *, dry_run: bool = False) -> None:
    """Terminate tracked wl-mirror processes and clean up any stray instances."""
    if dry_run:
        state.mirror = None
        return

    if state.mirror is not None:
        for pid in state.mirror.pids.values():
            if not is_pid_alive(pid):
                continue
            try:
                os.kill(pid, signal.SIGTERM)
            except OSError:
                continue

        deadline = time.monotonic() + 0.5
        while time.monotonic() < deadline:
            if not any(is_pid_alive(pid) for pid in state.mirror.pids.values()):
                break
            time.sleep(0.05)

        for pid in state.mirror.pids.values():
            if is_pid_alive(pid):
                try:
                    os.kill(pid, signal.SIGKILL)
                except OSError:
                    pass

    pkill_bin = shutil.which("pkill")
    if pkill_bin is not None:
        subprocess.run(
            [pkill_bin, "-x", "wl-mirror"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
    state.mirror = None


def build_wl_mirror_cmd(source: str, target: str) -> list[str]:
    """Construct the detached wl-mirror command for mirroring source onto target."""
    return [
        "wl-mirror",
        "--scaling",
        "fit",
        "--show-cursor",
        "--fullscreen-output",
        target,
        source,
    ]


def start_mirrors(
    source: str,
    targets: list[str],
    *,
    dry_run: bool = False,
) -> MirrorSession:
    """Launch detached wl-mirror windows for each target output."""
    if dry_run:
        return MirrorSession(source=source, targets=list(targets), pids={})

    pids: dict[str, int] = {}
    for target in targets:
        cmd = build_wl_mirror_cmd(source, target)
        proc = subprocess.Popen(
            cmd,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        pids[target] = proc.pid

    return MirrorSession(source=source, targets=list(targets), pids=pids)
