"""End-to-end controller & CLI regression tests using a fake display backend."""

from __future__ import annotations

from pathlib import Path

import pytest
from display_switch.backends import DisplayBackend
from display_switch.cli import run_cli
from display_switch.controller import DisplayController
from display_switch.geometry import MIRROR_GAP
from display_switch.models import Mode, Output, OutputConfig, SavedOutputConfig
from display_switch.state import RuntimeState, save_runtime_state


class FakeBackend(DisplayBackend):
    """In-memory backend simulating two-phase enable -> measure -> place behavior."""

    name = "fake"

    def __init__(self, initial_outputs: list[Output]) -> None:
        self._outputs = {o.name: o for o in initial_outputs}
        self.calls: list[tuple[str, list[OutputConfig]]] = []

    def list_outputs(self) -> list[Output]:
        return list(self._outputs.values())

    def _update_outputs(self, configs: list[OutputConfig], *, apply_pos: bool) -> None:
        for cfg in configs:
            prev = self._outputs[cfg.name]
            scale = cfg.scale if cfg.scale is not None else (prev.scale if prev.enabled else 1.0)
            transform = cfg.transform if cfg.transform is not None else prev.transform
            x = cfg.x if apply_pos else prev.x
            y = cfg.y if apply_pos else prev.y
            modes = tuple(
                Mode(
                    width=m.width,
                    height=m.height,
                    refresh=m.refresh,
                    preferred=m.preferred,
                    current=cfg.enabled and (m.preferred or m.current),
                )
                for m in prev.modes
            )
            self._outputs[cfg.name] = Output(
                name=prev.name,
                make=prev.make,
                model=prev.model,
                serial=prev.serial,
                enabled=cfg.enabled,
                x=x,
                y=y,
                scale=scale if cfg.enabled else None,
                transform=transform,
                modes=modes,
            )

    def apply_enable_and_attrs(self, configs: list[OutputConfig], *, dry_run: bool = False) -> list[list[str]]:
        self.calls.append(("enable_attrs", list(configs)))
        if not dry_run:
            self._update_outputs(configs, apply_pos=False)
        return [["enable_attrs"]]

    def apply_positions(self, configs: list[OutputConfig], *, dry_run: bool = False) -> list[list[str]]:
        self.calls.append(("positions", list(configs)))
        if not dry_run:
            self._update_outputs(configs, apply_pos=True)
        return [["positions"]]

    def apply_all(self, configs: list[OutputConfig], *, dry_run: bool = False) -> list[list[str]]:
        self.calls.append(("all", list(configs)))
        if not dry_run:
            self._update_outputs(configs, apply_pos=True)
        return [["all"]]


def test_extend_after_only_external_restores_scale_and_places_accurately(tmp_path: Path) -> None:
    """Regression test: Only HDMI-A-1 -> Extend Right restores eDP-1 scale=1.5 -> HDMI at x=1707."""
    state_file = tmp_path / "state.json"
    profiles_file = tmp_path / "profiles.json"

    # Prior runtime state remembers eDP-1 was at scale 1.5 before Only HDMI-A-1 disabled it
    save_runtime_state(
        RuntimeState(saved_outputs={"eDP-1": SavedOutputConfig(mode="2560x1600@165.000", scale=1.5, transform="normal")}),
        state_file,
    )

    edp_disabled = Output(
        name="eDP-1",
        enabled=False,
        scale=None,
        modes=(Mode(2560, 1600, 165.0, preferred=True, current=False),),
    )
    hdmi_only = Output(
        name="HDMI-A-1",
        enabled=True,
        x=0,
        y=0,
        scale=1.0,
        modes=(Mode(1920, 1080, 60.0, preferred=True, current=True),),
    )
    backend = FakeBackend([edp_disabled, hdmi_only])
    ctrl = DisplayController(
        backend,
        runtime_state_path=state_file,
        profiles_path=profiles_file,
        quiet=True,
        settle_delay=0.0,
        mirror_delay=0.0,
    )

    ctrl.apply_extend(["eDP-1", "HDMI-A-1"])
    live = {o.name: o for o in backend.list_outputs()}

    assert live["eDP-1"].enabled is True
    assert live["eDP-1"].scale == pytest.approx(1.5)
    assert live["eDP-1"].x == 0
    assert live["HDMI-A-1"].x == 1707
    # Must have executed two-phase commit because eDP-1 started disabled
    assert [call[0] for call in backend.calls] == ["enable_attrs", "positions"]


def test_mirror_stops_previous_session_and_isolates_cursor(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    edp = Output(
        name="eDP-1",
        enabled=True,
        x=0,
        y=0,
        scale=1.0,
        modes=(Mode(1920, 1080, 60.0, preferred=True, current=True),),
    )
    hdmi = Output(
        name="HDMI-A-1",
        enabled=True,
        x=1920,
        y=0,
        scale=1.0,
        modes=(Mode(1920, 1080, 60.0, preferred=True, current=True),),
    )
    backend = FakeBackend([edp, hdmi])
    launched: list[list[str]] = []

    class DummyProc:
        pid = 42424

    def fake_popen(cmd: list[str], **_kwargs: object) -> DummyProc:
        launched.append(cmd)
        return DummyProc()

    monkeypatch.setattr("display_switch.mirror.subprocess.Popen", fake_popen)
    monkeypatch.setattr("display_switch.mirror.subprocess.run", lambda *_a, **_kw: None)

    ctrl = DisplayController(
        backend,
        runtime_state_path=tmp_path / "state.json",
        profiles_path=tmp_path / "profiles.json",
        quiet=True,
        settle_delay=0.0,
        mirror_delay=0.0,
    )
    res = ctrl.apply_mirror("eDP-1", ["HDMI-A-1"])
    live = {o.name: o for o in backend.list_outputs()}

    assert live["HDMI-A-1"].x >= 1920 + MIRROR_GAP
    assert live["HDMI-A-1"].y >= 1080 + MIRROR_GAP
    assert launched == [
        ["wl-mirror", "--scaling", "fit", "--show-cursor", "--fullscreen-output", "HDMI-A-1", "eDP-1"]
    ]
    assert res.summary == "Mirror (eDP-1 -> HDMI-A-1)"


def test_cli_dry_run_does_not_mutate_backend(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    edp = Output(
        name="eDP-1",
        enabled=True,
        x=0,
        y=0,
        scale=1.0,
        modes=(Mode(1920, 1080, 60.0, preferred=True, current=True),),
    )
    hdmi = Output(
        name="HDMI-A-1",
        enabled=True,
        x=1920,
        y=0,
        scale=1.0,
        modes=(Mode(1920, 1080, 60.0, preferred=True, current=True),),
    )
    backend = FakeBackend([edp, hdmi])
    ctrl = DisplayController(
        backend,
        runtime_state_path=tmp_path / "state.json",
        profiles_path=tmp_path / "profiles.json",
        dry_run=True,
        quiet=True,
    )

    rc = run_cli(["--dry-run", "extend", "HDMI-A-1", "eDP-1"], controller=ctrl)
    assert rc == 0
    out = capsys.readouterr().out
    assert "[dry-run] Extend (HDMI-A-1 | eDP-1)" in out
    # Backend coordinates remain unchanged in dry-run
    assert {o.name: o.x for o in backend.list_outputs()} == {"eDP-1": 0, "HDMI-A-1": 1920}
