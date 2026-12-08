"""Unit tests for runtime state memory, mirror PID pruning, and saved profiles."""

from __future__ import annotations

import os
from pathlib import Path

from display_switch.mirror import get_active_mirror
from display_switch.models import MirrorSession, Mode, Output, OutputConfig, Profile
from display_switch.state import (
    RuntimeState,
    delete_profile,
    find_matching_profile,
    load_profiles,
    load_runtime_state,
    save_profile,
    save_runtime_state,
    snapshot_enabled_outputs,
)


def test_runtime_state_preserves_disabled_output_config(tmp_path: Path) -> None:
    state_file = tmp_path / "state.json"
    state = RuntimeState()

    edp_on = Output(
        name="eDP-1",
        enabled=True,
        scale=1.5,
        transform="normal",
        modes=(Mode(2560, 1600, 165.0, preferred=True, current=True),),
    )
    snapshot_enabled_outputs(state, [edp_on])
    save_runtime_state(state, state_file)

    # Later, eDP-1 is disabled and a snapshot runs when only HDMI is on
    edp_off = Output(name="eDP-1", enabled=False, scale=None)
    hdmi_on = Output(
        name="HDMI-A-1",
        enabled=True,
        scale=1.0,
        modes=(Mode(1920, 1080, 60.0, preferred=True, current=True),),
    )
    reloaded = load_runtime_state(state_file)
    snapshot_enabled_outputs(reloaded, [edp_off, hdmi_on])

    assert "eDP-1" in reloaded.saved_outputs
    assert reloaded.saved_outputs["eDP-1"].scale == 1.5
    assert reloaded.saved_outputs["eDP-1"].mode == "2560x1600@165.000"
    assert reloaded.saved_outputs["HDMI-A-1"].mode == "1920x1080@60.000"


def test_profile_save_match_and_delete(tmp_path: Path) -> None:
    prof_file = tmp_path / "profiles.json"
    profile = Profile(
        name="desk",
        outputs=[
            OutputConfig(name="eDP-1", enabled=True, x=0, y=0, scale=1.5),
            OutputConfig(name="HDMI-A-1", enabled=True, x=1707, y=0, scale=1.0),
        ],
        fingerprints={"eDP-1": "serial:A1", "HDMI-A-1": "serial:B2"},
    )
    save_profile(profile, prof_file)
    assert [p.name for p in load_profiles(prof_file)] == ["desk"]

    # Matches even if HDMI port renumbers as long as serial fingerprints match
    reconnected = [
        Output(name="eDP-1", serial="A1"),
        Output(name="HDMI-A-2", serial="B2"),
    ]
    matched = find_matching_profile(reconnected, load_profiles(prof_file))
    assert matched is not None
    assert matched.name == "desk"

    assert delete_profile("desk", prof_file) is True
    assert load_profiles(prof_file) == []


def test_get_active_mirror_prunes_dead_pids() -> None:
    state = RuntimeState(
        mirror=MirrorSession(
            source="eDP-1",
            targets=["HDMI-A-1", "DP-1"],
            pids={"HDMI-A-1": os.getpid(), "DP-1": 99999999},
        )
    )
    active = get_active_mirror(state)
    assert active is not None
    assert active.targets == ["HDMI-A-1"]

    dead_only = RuntimeState(
        mirror=MirrorSession(source="eDP-1", targets=["DP-1"], pids={"DP-1": 99999999})
    )
    assert get_active_mirror(dead_only) is None
