"""wlroots / MangoWM display backend via wlr-randr."""

from __future__ import annotations

import json
import subprocess

from ..models import Mode, Output, OutputConfig, normalize_transform


def parse_wlr_randr_json(raw: str) -> list[Output]:
    """Parse `wlr-randr --json` output into normalized Output objects."""
    data = json.loads(raw)
    if not isinstance(data, list):
        raise TypeError("Expected JSON list from wlr-randr --json")

    outputs: list[Output] = []
    for item in data:
        if not isinstance(item, dict) or not item.get("name"):
            continue
        modes: list[Mode] = []
        for mode_raw in item.get("modes") or ():
            if not isinstance(mode_raw, dict):
                continue
            width = int(mode_raw.get("width", 0))
            height = int(mode_raw.get("height", 0))
            if width <= 0 or height <= 0:
                continue
            refresh_raw = mode_raw.get("refresh")
            refresh = float(refresh_raw) if refresh_raw is not None else None
            modes.append(
                Mode(
                    width=width,
                    height=height,
                    refresh=refresh,
                    preferred=bool(mode_raw.get("preferred", False)),
                    current=bool(mode_raw.get("current", False)),
                )
            )

        pos = item.get("position") or {}
        raw_scale = item.get("scale")
        scale = float(raw_scale) if raw_scale is not None else None
        transform = normalize_transform(item.get("transform"))

        outputs.append(
            Output(
                name=str(item["name"]),
                make=str(item.get("make") or ""),
                model=str(item.get("model") or ""),
                serial=str(item.get("serial") or ""),
                description=str(item.get("description") or ""),
                enabled=bool(item.get("enabled", False)),
                x=int(pos.get("x", 0)),
                y=int(pos.get("y", 0)),
                scale=scale,
                transform=transform,
                modes=tuple(modes),
            )
        )
    return outputs


def build_wlr_randr_cmd(
    configs: list[OutputConfig],
    *,
    include_enable: bool = True,
    include_attrs: bool = True,
    include_pos: bool = True,
) -> list[str]:
    """Build a single atomic `wlr-randr` CLI invocation for the requested phase."""
    cmd: list[str] = ["wlr-randr"]
    has_output_args = False

    for cfg in configs:
        if not include_enable and not cfg.enabled:
            continue

        args: list[str] = []
        if include_enable:
            args.append("--on" if cfg.enabled else "--off")

        if cfg.enabled:
            if include_attrs:
                if cfg.mode:
                    args.extend(["--mode", cfg.mode])
                if cfg.scale is not None:
                    args.extend(["--scale", f"{cfg.scale:g}"])
                if cfg.transform:
                    args.extend(["--transform", cfg.transform])
            if include_pos:
                args.extend(["--pos", f"{cfg.x},{cfg.y}"])

        if args:
            cmd.extend(["--output", cfg.name, *args])
            has_output_args = True

    return cmd if has_output_args else []


class WlrRandrBackend:
    """wlr-output-management backend using `wlr-randr`."""

    name = "wlr-randr"

    def list_outputs(self) -> list[Output]:
        proc = subprocess.run(
            ["wlr-randr", "--json"],
            capture_output=True,
            text=True,
            check=True,
        )
        return parse_wlr_randr_json(proc.stdout)

    def _run_phase(
        self,
        configs: list[OutputConfig],
        *,
        include_enable: bool,
        include_attrs: bool,
        include_pos: bool,
        dry_run: bool,
    ) -> list[list[str]]:
        cmd = build_wlr_randr_cmd(
            configs,
            include_enable=include_enable,
            include_attrs=include_attrs,
            include_pos=include_pos,
        )
        if not cmd:
            return []
        if not dry_run:
            subprocess.run(cmd, check=True)
        return [cmd]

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
