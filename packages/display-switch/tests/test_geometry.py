"""Unit tests for the pure N-monitor geometry and layout engine."""

from __future__ import annotations

import pytest
from display_switch.geometry import (
    MIRROR_GAP,
    describe_current_layout,
    plan_extend_strip,
    plan_mirror,
    plan_place_relative,
    plan_single,
)
from display_switch.models import MirrorSession, Mode, Output, SavedOutputConfig


def _out(
    name: str,
    width: int,
    height: int,
    *,
    enabled: bool = True,
    x: int = 0,
    y: int = 0,
    scale: float | None = 1.0,
    transform: str = "normal",
) -> Output:
    return Output(
        name=name,
        enabled=enabled,
        x=x,
        y=y,
        scale=scale,
        transform=transform,
        modes=(Mode(width=width, height=height, refresh=60.0, preferred=True, current=enabled),),
    )


def test_extend_two_monitors_with_fractional_scale_and_center_align() -> None:
    edp = _out("eDP-1", 2560, 1600, scale=1.5)  # logical 1707x1067
    hdmi = _out("HDMI-A-1", 1920, 1080, scale=1.0)  # logical 1920x1080

    # HDMI on left (height 1080), eDP on right (height 1067 -> centered y = (1080 - 1067) // 2 = 6)
    configs = {c.name: c for c in plan_extend_strip([edp, hdmi], ["HDMI-A-1", "eDP-1"])}
    assert configs["HDMI-A-1"].x == 0
    assert configs["HDMI-A-1"].y == 0
    assert configs["eDP-1"].x == 1920
    assert configs["eDP-1"].y == 6

    # Top alignment puts both at y=0
    top_cfgs = {c.name: c for c in plan_extend_strip([edp, hdmi], ["HDMI-A-1", "eDP-1"], align="top")}
    assert top_cfgs["eDP-1"].y == 0

    # Bottom alignment aligns bottom edges (1080 - 1067 = 13)
    bot_cfgs = {c.name: c for c in plan_extend_strip([edp, hdmi], ["HDMI-A-1", "eDP-1"], align="bottom")}
    assert bot_cfgs["eDP-1"].y == 13


def test_extend_three_monitors_with_rotated_display() -> None:
    edp = _out("eDP-1", 1920, 1080, scale=1.0)
    dp = _out("DP-1", 2560, 1440, scale=1.0)
    hdmi = _out("HDMI-A-1", 1920, 1080, scale=1.0, transform="90")  # logical 1080x1920

    configs = {c.name: c for c in plan_extend_strip([edp, dp, hdmi], ["eDP-1", "DP-1", "HDMI-A-1"])}
    assert configs["eDP-1"].x == 0
    assert configs["eDP-1"].y == (1920 - 1080) // 2
    assert configs["DP-1"].x == 1920
    assert configs["DP-1"].y == (1920 - 1440) // 2
    assert configs["HDMI-A-1"].x == 1920 + 2560
    assert configs["HDMI-A-1"].y == 0


def test_place_relative_normalizes_negative_coordinates() -> None:
    edp = _out("eDP-1", 1920, 1080, x=0, y=0)
    hdmi = _out("HDMI-A-1", 2560, 1440, enabled=False, scale=None)

    configs = {
        c.name: c
        for c in plan_place_relative([edp, hdmi], anchor_name="eDP-1", target_name="HDMI-A-1", relation="above")
    }
    assert configs["HDMI-A-1"].x == 0
    assert configs["HDMI-A-1"].y == 0
    assert configs["eDP-1"].y == 1440
    assert configs["eDP-1"].x == (2560 - 1920) // 2


def test_mirror_isolates_every_sink_by_10000_gap() -> None:
    edp = _out("eDP-1", 1920, 1080)
    hdmi = _out("HDMI-A-1", 1920, 1080)
    dp = _out("DP-1", 2560, 1440)

    configs = {
        c.name: c
        for c in plan_mirror([edp, hdmi, dp], source_name="eDP-1", target_names=["HDMI-A-1", "DP-1"])
    }
    assert configs["eDP-1"].x == 0
    assert configs["eDP-1"].y == 0
    # Source occupies [0..1920) x [0..1080)
    assert configs["HDMI-A-1"].x >= 1920 + MIRROR_GAP
    assert configs["HDMI-A-1"].y >= 1080 + MIRROR_GAP
    # Second mirror sink must be isolated from first mirror sink as well
    assert configs["DP-1"].x >= configs["HDMI-A-1"].x + 1920 + MIRROR_GAP
    assert configs["DP-1"].y >= 1080 + MIRROR_GAP


def test_plan_single_restores_saved_hint_and_disables_others() -> None:
    edp = _out("eDP-1", 2560, 1600, enabled=False, scale=None)
    hdmi = _out("HDMI-A-1", 1920, 1080, enabled=True, x=0, y=0)
    hints = {"eDP-1": SavedOutputConfig(mode="2560x1600@165.000", scale=1.5, transform="normal")}

    configs = {c.name: c for c in plan_single([edp, hdmi], "eDP-1", saved_hints=hints)}
    assert configs["eDP-1"].enabled is True
    assert configs["eDP-1"].scale == pytest.approx(1.5)
    assert configs["eDP-1"].mode == "2560x1600@165.000"
    assert configs["HDMI-A-1"].enabled is False


def test_describe_current_layout_handles_all_topologies() -> None:
    edp = _out("eDP-1", 1920, 1080, x=0, y=0)
    hdmi = _out("HDMI-A-1", 1920, 1080, x=1920, y=0)
    stacked = _out("DP-1", 1920, 1080, x=0, y=1080)

    assert describe_current_layout([edp, _out("HDMI-A-1", 1920, 1080, enabled=False)]) == "Only eDP-1"
    assert describe_current_layout([edp, hdmi]) == "Extend (eDP-1 | HDMI-A-1)"
    assert describe_current_layout([edp, stacked]) == "Stacked (eDP-1 / DP-1)"
    assert (
        describe_current_layout([edp, hdmi], MirrorSession(source="eDP-1", targets=["HDMI-A-1"], pids={"HDMI-A-1": 123}))
        == "Mirror (eDP-1 -> HDMI-A-1)"
    )
