"""Niri Wayland compositor display backend via `niri msg`."""

from __future__ import annotations

import json
import subprocess

from ..models import Mode, Output, OutputConfig, normalize_transform


def _normalize_refresh(raw_refresh: float | None) -> float | None:
    if raw_refresh is None:
        return None
    val = float(raw_refresh)
    # Niri IPC reports refresh_rate in millihertz (e.g. 60000 -> 60.000 Hz)
    if val > 1000.0:
        return val / 1000.0
    return val


def parse_niri_outputs_json(raw: str) -> list[Output]:
    """Parse `niri msg -j outputs` dictionary JSON into Output objects."""
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise TypeError("Expected JSON object from niri msg -j outputs")

    outputs: list[Output] = []
    for key_name, item in data.items():
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or key_name)

        modes_raw = item.get("modes") or item.get("available_modes") or ()
        current_mode_ref = item.get("current_mode")
        current_idx = current_mode_ref if isinstance(current_mode_ref, int) else None

        modes: list[Mode] = []
        for idx, mode_raw in enumerate(modes_raw):
            if not isinstance(mode_raw, dict):
                continue
            width = int(mode_raw.get("width", 0))
            height = int(mode_raw.get("height", 0))
            if width <= 0 or height <= 0:
                continue
            refresh = _normalize_refresh(mode_raw.get("refresh_rate"))
            is_preferred = bool(
                mode_raw.get("is_preferred", mode_raw.get("preferred", False))
            )
            is_current = bool(mode_raw.get("is_current", False)) or (
                current_idx is not None and idx == current_idx
            )
            modes.append(
                Mode(
                    width=width,
                    height=height,
                    refresh=refresh,
                    preferred=is_preferred,
                    current=is_current,
                )
            )

        if not modes and isinstance(current_mode_ref, dict):
            cw = int(current_mode_ref.get("width", 0))
            ch = int(current_mode_ref.get("height", 0))
            if cw > 0 and ch > 0:
                modes.append(
                    Mode(
                        width=cw,
                        height=ch,
                        refresh=_normalize_refresh(current_mode_ref.get("refresh_rate")),
                        preferred=True,
                        current=True,
                    )
                )

        logical = item.get("logical")
        enabled = isinstance(logical, dict)
        x = int(logical.get("x", 0)) if enabled else 0
        y = int(logical.get("y", 0)) if enabled else 0
        logical_w = int(logical["width"]) if enabled and logical.get("width") else None
        logical_h = int(logical["height"]) if enabled and logical.get("height") else None
        raw_scale = logical.get("scale") if enabled else None
        scale = float(raw_scale) if raw_scale is not None else None

        raw_transform = (
            logical.get("transform") if enabled and logical.get("transform") else item.get("transform")
        )
        transform = normalize_transform(raw_transform)

        outputs.append(
            Output(
                name=name,
                make=str(item.get("make") or ""),
                model=str(item.get("model") or ""),
                serial=str(item.get("serial") or ""),
                enabled=enabled,
                x=x,
                y=y,
                scale=scale,
                transform=transform,
                modes=tuple(modes),
                logical_width=logical_w,
                logical_height=logical_h,
            )
        )

    return outputs


def build_niri_cmds(
    configs: list[OutputConfig],
    *,
    include_enable: bool = True,
    include_attrs: bool = True,
    include_pos: bool = True,
) -> list[list[str]]:
    """Build ordered `niri msg output` commands for the requested phase."""
    cmds: list[list[str]] = []
    for cfg in configs:
        if include_enable:
            cmds.append(["niri", "msg", "output", cfg.name, "on" if cfg.enabled else "off"])

        if not cfg.enabled:
            continue

        if include_attrs:
            if cfg.mode:
                cmds.append(["niri", "msg", "output", cfg.name, "mode", cfg.mode])
            if cfg.scale is not None:
                cmds.append(["niri", "msg", "output", cfg.name, "scale", f"{cfg.scale:g}"])
            if cfg.transform:
                cmds.append(["niri", "msg", "output", cfg.name, "transform", cfg.transform])

        if include_pos:
            cmds.append(
                [
                    "niri",
                    "msg",
                    "output",
                    cfg.name,
                    "position",
                    "set",
                    "--",
                    str(cfg.x),
                    str(cfg.y),
                ]
            )

    return cmds


class NiriBackend:
    """Niri IPC backend using `niri msg`."""

    name = "niri"

    def list_outputs(self) -> list[Output]:
        proc = subprocess.run(
            ["niri", "msg", "-j", "outputs"],
            capture_output=True,
            text=True,
            check=True,
        )
        return parse_niri_outputs_json(proc.stdout)

    def _run_phase(
        self,
        configs: list[OutputConfig],
        *,
        include_enable: bool,
        include_attrs: bool,
        include_pos: bool,
        dry_run: bool,
    ) -> list[list[str]]:
        cmds = build_niri_cmds(
            configs,
            include_enable=include_enable,
            include_attrs=include_attrs,
            include_pos=include_pos,
        )
        if not dry_run:
            for cmd in cmds:
                subprocess.run(cmd, check=True)
        return cmds

    def apply_enable_and_attrs(
        self,
        configs: list[OutputConfig],
        *,
        dry_run: bool = False,
    ) -> list[list[str]]:
        return self._run_phase(
            configs,
            include_enable=True,
            include_attrs=True,
            include_pos=False,
            dry_run=dry_run,
        )

    def apply_positions(
        self,
        configs: list[OutputConfig],
        *,
        dry_run: bool = False,
    ) -> list[list[str]]:
        return self._run_phase(
            configs,
            include_enable=False,
            include_attrs=False,
            include_pos=True,
            dry_run=dry_run,
        )

    def apply_all(
        self,
        configs: list[OutputConfig],
        *,
        dry_run: bool = False,
    ) -> list[list[str]]:
        return self._run_phase(
            configs,
            include_enable=True,
            include_attrs=True,
            include_pos=True,
            dry_run=dry_run,
        )
