"""Unit tests for wlr-randr and niri display backends."""

from __future__ import annotations

import json

import pytest
from display_switch.backends import detect_backend
from display_switch.backends.niri import build_niri_cmds, parse_niri_outputs_json
from display_switch.backends.wlr_randr import build_wlr_randr_cmd, parse_wlr_randr_json
from display_switch.models import OutputConfig


def test_parse_wlr_randr_json_handles_disabled_null_scale() -> None:
    sample = json.dumps(
        [
            {
                "name": "eDP-1",
                "make": "BOE",
                "model": "0x0BC9",
                "serial": "1234",
                "enabled": False,
                "scale": None,
                "transform": "normal",
                "position": {"x": 0, "y": 0},
                "modes": [
                    {"width": 2560, "height": 1600, "refresh": 165.0, "preferred": True, "current": False}
                ],
            },
            {
                "name": "HDMI-A-1",
                "make": "LG",
                "model": "ULTRAGEAR",
                "serial": "5678",
                "enabled": True,
                "scale": 1.25,
                "transform": "90",
                "position": {"x": 0, "y": 0},
                "modes": [
                    {"width": 2560, "height": 1440, "refresh": 144.0, "preferred": True, "current": True}
                ],
            },
        ]
    )

    outputs = {o.name: o for o in parse_wlr_randr_json(sample)}
    assert outputs["eDP-1"].enabled is False
    assert outputs["eDP-1"].scale is None
    assert outputs["eDP-1"].effective_logical_size() == (2560, 1600)

    assert outputs["HDMI-A-1"].enabled is True
    assert outputs["HDMI-A-1"].transform == "90"
    assert outputs["HDMI-A-1"].effective_logical_size() == (1152, 2048)


def test_build_wlr_randr_cmd_phases() -> None:
    cfgs = [
        OutputConfig(name="eDP-1", enabled=True, x=0, y=0, mode="2560x1600@165.000", scale=1.5, transform="normal"),
        OutputConfig(name="HDMI-A-1", enabled=False),
    ]

    p1 = build_wlr_randr_cmd(cfgs, include_enable=True, include_attrs=True, include_pos=False)
    assert p1 == [
        "wlr-randr",
        "--output", "eDP-1", "--on", "--mode", "2560x1600@165.000", "--scale", "1.5", "--transform", "normal",
        "--output", "HDMI-A-1", "--off",
    ]

    p2 = build_wlr_randr_cmd(cfgs, include_enable=False, include_attrs=False, include_pos=True)
    assert p2 == ["wlr-randr", "--output", "eDP-1", "--pos", "0,0"]


def test_parse_niri_outputs_json_handles_index_modes_and_disabled_logical() -> None:
    sample = json.dumps(
        {
            "eDP-1": {
                "name": "eDP-1",
                "make": "BOE",
                "model": "Panel",
                "serial": "ABC",
                "modes": [
                    {"width": 2560, "height": 1600, "refresh_rate": 165000, "is_preferred": True}
                ],
                "current_mode": 0,
                "logical": {
                    "x": 0,
                    "y": 0,
                    "width": 1707,
                    "height": 1067,
                    "scale": 1.5,
                    "transform": "Normal",
                },
            },
            "DP-1": {
                "name": "DP-1",
                "make": "Dell",
                "model": "U2723QE",
                "serial": "XYZ",
                "modes": [
                    {"width": 3840, "height": 2160, "refresh_rate": 60000, "is_preferred": True}
                ],
                "current_mode": None,
                "logical": None,
            },
        }
    )

    outputs = {o.name: o for o in parse_niri_outputs_json(sample)}
    assert outputs["eDP-1"].enabled is True
    assert outputs["eDP-1"].logical_width == 1707
    assert outputs["eDP-1"].current_mode is not None
    assert outputs["eDP-1"].current_mode.refresh == pytest.approx(165.0)
    assert outputs["eDP-1"].effective_logical_size() == (1707, 1067)

    assert outputs["DP-1"].enabled is False
    assert outputs["DP-1"].effective_logical_size() == (3840, 2160)


def test_build_niri_cmds_uses_dash_dash_for_positions() -> None:
    cfgs = [
        OutputConfig(name="eDP-1", enabled=True, x=-10, y=0, scale=1.5),
        OutputConfig(name="DP-1", enabled=False),
    ]
    cmds = build_niri_cmds(cfgs)
    assert cmds == [
        ["niri", "msg", "output", "eDP-1", "on"],
        ["niri", "msg", "output", "eDP-1", "scale", "1.5"],
        ["niri", "msg", "output", "eDP-1", "position", "set", "--", "-10", "0"],
        ["niri", "msg", "output", "DP-1", "off"],
    ]


def test_detect_backend_uses_niri_socket(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("NIRI_SOCKET", raising=False)
    assert detect_backend("auto").name == "wlr-randr"

    monkeypatch.setenv("NIRI_SOCKET", "/run/user/1000/niri.wayland-1.sock")
    assert detect_backend("auto").name == "niri"
    assert detect_backend("wlr-randr").name == "wlr-randr"
