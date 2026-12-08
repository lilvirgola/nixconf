"""High-level orchestration for display topology changes, 2-phase commits, and profiles."""

from __future__ import annotations

import shutil
import subprocess
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from .backends import DisplayBackend
from .geometry import (
    describe_current_layout,
    plan_extend_strip,
    plan_mirror,
    plan_place_relative,
    plan_single,
    sort_outputs_by_position,
    sort_outputs_default,
)
from .mirror import get_active_mirror, start_mirrors, stop_mirrors
from .models import (
    MirrorSession,
    Output,
    OutputConfig,
    Profile,
    normalize_transform,
)
from .state import (
    RuntimeState,
    delete_profile,
    find_matching_profile,
    load_profiles,
    load_runtime_state,
    save_profile,
    save_runtime_state,
    snapshot_enabled_outputs,
)


@dataclass
class ActionResult:
    """Result summary returned by controller actions."""

    summary: str
    commands: list[list[str]]
    mirror_commands: list[list[str]]


class DisplayController:
    """Coordinates geometry planning, runtime state, compositor backends, and wl-mirror."""

    def __init__(
        self,
        backend: DisplayBackend,
        *,
        runtime_state_path: Path | None = None,
        profiles_path: Path | None = None,
        dry_run: bool = False,
        quiet: bool = False,
        settle_delay: float = 0.08,
        mirror_delay: float = 0.15,
    ) -> None:
        self.backend = backend
        self.runtime_state_path = runtime_state_path
        self.profiles_path = profiles_path
        self.dry_run = dry_run
        self.quiet = quiet
        self.settle_delay = settle_delay
        self.mirror_delay = mirror_delay

    def notify(self, message: str) -> None:
        """Send a desktop notification when available and not suppressed."""
        if self.dry_run or self.quiet:
            return
        if shutil.which("notify-send") is None:
            return
        subprocess.run(
            ["notify-send", "Display Switch", message],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )

    def _load_state(self) -> RuntimeState:
        return load_runtime_state(self.runtime_state_path)

    def _save_state(self, state: RuntimeState) -> None:
        if not self.dry_run:
            save_runtime_state(state, self.runtime_state_path)

    def list_outputs(self) -> list[Output]:
        return sort_outputs_default(self.backend.list_outputs())

    def status(self) -> tuple[list[Output], MirrorSession | None, str]:
        outputs = self.list_outputs()
        state = self._load_state()
        active_mirror = get_active_mirror(state)
        desc = describe_current_layout(outputs, active_mirror)
        return outputs, active_mirror, desc

    def list_profiles(self) -> list[Profile]:
        return load_profiles(self.profiles_path)

    def _wait_for_enabled_outputs(self, desired_enabled: set[str]) -> list[Output]:
        latest = self.backend.list_outputs()
        if not desired_enabled:
            return latest
        for _ in range(5):
            enabled_names = {o.name for o in latest if o.enabled}
            if desired_enabled.issubset(enabled_names):
                return latest
            time.sleep(self.settle_delay)
            latest = self.backend.list_outputs()
        return latest

    def _apply_configs_two_phase(
        self,
        configs: list[OutputConfig],
        current_outputs: list[Output],
        *,
        recompute_fn: Callable[[list[Output]], list[OutputConfig]] | None = None,
    ) -> list[list[str]]:
        by_name = {o.name: o for o in current_outputs}
        needs_two_phase = any(
            cfg.enabled
            and (
                not by_name[cfg.name].enabled
                or cfg.mode is not None
                or cfg.scale is not None
                or cfg.transform is not None
            )
            for cfg in configs
            if cfg.name in by_name
        )

        if not needs_two_phase or self.dry_run:
            return self.backend.apply_all(configs, dry_run=self.dry_run)

        cmds: list[list[str]] = []
        cmds.extend(self.backend.apply_enable_and_attrs(configs, dry_run=False))
        desired_enabled = {cfg.name for cfg in configs if cfg.enabled}
        live_outputs = self._wait_for_enabled_outputs(desired_enabled)
        if recompute_fn is not None:
            configs = recompute_fn(live_outputs)
        cmds.extend(self.backend.apply_positions(configs, dry_run=False))
        return cmds

    def apply_single(self, target_name: str) -> ActionResult:
        outputs = self.list_outputs()
        state = self._load_state()
        snapshot_enabled_outputs(state, outputs)
        stop_mirrors(state, dry_run=self.dry_run)

        configs = plan_single(outputs, target_name, saved_hints=state.saved_outputs)
        cmds = self._apply_configs_two_phase(configs, outputs)
        self._save_state(state)

        summary = f"Only {target_name}"
        self.notify(summary)
        return ActionResult(summary=summary, commands=cmds, mirror_commands=[])

    def apply_extend(
        self,
        ordered_names: list[str] | None = None,
        *,
        align: str = "center",
    ) -> ActionResult:
        outputs = self.list_outputs()
        state = self._load_state()
        snapshot_enabled_outputs(state, outputs)
        stop_mirrors(state, dry_run=self.dry_run)

        order = ordered_names or [o.name for o in sort_outputs_default(outputs)]
        configs = plan_extend_strip(
            outputs,
            order,
            align=align,
            saved_hints=state.saved_outputs,
        )
        cmds = self._apply_configs_two_phase(
            configs,
            outputs,
            recompute_fn=lambda live: plan_extend_strip(
                live,
                order,
                align=align,
                saved_hints=state.saved_outputs,
            ),
        )
        self._save_state(state)

        summary = f"Extend ({' | '.join(order)})"
        self.notify(summary)
        return ActionResult(summary=summary, commands=cmds, mirror_commands=[])

    def apply_place_relative(
        self,
        anchor_name: str,
        target_name: str,
        relation: str,
        *,
        align: str = "center",
    ) -> ActionResult:
        outputs = self.list_outputs()
        state = self._load_state()
        snapshot_enabled_outputs(state, outputs)
        stop_mirrors(state, dry_run=self.dry_run)

        configs = plan_place_relative(
            outputs,
            anchor_name=anchor_name,
            target_name=target_name,
            relation=relation,
            align=align,
            saved_hints=state.saved_outputs,
        )
        cmds = self._apply_configs_two_phase(
            configs,
            outputs,
            recompute_fn=lambda live: plan_place_relative(
                live,
                anchor_name=anchor_name,
                target_name=target_name,
                relation=relation,
                align=align,
                saved_hints=state.saved_outputs,
            ),
        )
        self._save_state(state)

        summary = f"Placed {target_name} {relation} of {anchor_name}"
        self.notify(summary)
        return ActionResult(summary=summary, commands=cmds, mirror_commands=[])

    def apply_mirror(
        self,
        source_name: str,
        target_names: list[str] | None = None,
        *,
        keep_extended: list[str] | None = None,
        align: str = "center",
    ) -> ActionResult:
        outputs = self.list_outputs()
        state = self._load_state()
        snapshot_enabled_outputs(state, outputs)
        stop_mirrors(state, dry_run=self.dry_run)

        targets = (
            list(target_names)
            if target_names
            else [o.name for o in outputs if o.name != source_name]
        )
        if not targets:
            return self.apply_single(source_name)

        configs = plan_mirror(
            outputs,
            source_name=source_name,
            target_names=targets,
            keep_extended=keep_extended,
            align=align,
            saved_hints=state.saved_outputs,
        )
        cmds = self._apply_configs_two_phase(
            configs,
            outputs,
            recompute_fn=lambda live: plan_mirror(
                live,
                source_name=source_name,
                target_names=targets,
                keep_extended=keep_extended,
                align=align,
                saved_hints=state.saved_outputs,
            ),
        )

        if not self.dry_run and self.mirror_delay > 0:
            time.sleep(self.mirror_delay)

        from .mirror import build_wl_mirror_cmd

        mirror_cmds = [build_wl_mirror_cmd(source_name, target) for target in targets]
        state.mirror = start_mirrors(source_name, targets, dry_run=self.dry_run)
        self._save_state(state)

        summary = f"Mirror ({source_name} -> {', '.join(targets)})"
        self.notify(summary)
        return ActionResult(summary=summary, commands=cmds, mirror_commands=mirror_cmds)

    def configure_output(
        self,
        target_name: str,
        *,
        enabled: bool | None = None,
        mode: str | None = None,
        scale: float | None = None,
        transform: str | None = None,
        align: str = "center",
    ) -> ActionResult:
        outputs = self.list_outputs()
        by_name = {o.name: o for o in outputs}
        if target_name not in by_name:
            raise ValueError(f"Unknown output: {target_name}")

        state = self._load_state()
        snapshot_enabled_outputs(state, outputs)
        stop_mirrors(state, dry_run=self.dry_run)

        target_out = by_name[target_name]
        desired_enabled = target_out.enabled if enabled is None else enabled
        norm_transform = normalize_transform(transform) if transform is not None else None

        active_order = [o.name for o in sort_outputs_by_position(outputs) if o.enabled]
        if desired_enabled and target_name not in active_order:
            active_order.append(target_name)
        elif not desired_enabled and target_name in active_order:
            active_order.remove(target_name)

        if not active_order:
            raise ValueError("Cannot disable the last active output.")

        hint = state.saved_outputs.get(target_name)
        eff_mode = mode if mode is not None else (None if target_out.enabled else (hint.mode if hint else None))
        eff_scale = scale if scale is not None else (None if target_out.enabled else (hint.scale if hint else None))
        eff_transform = (
            norm_transform
            if norm_transform is not None
            else (None if target_out.enabled else (hint.transform if hint else None))
        )

        # Preserve explicit attributes for target while keeping other active outputs packed cleanly
        configs = plan_extend_strip(
            outputs,
            active_order,
            align=align,
            saved_hints=state.saved_outputs,
        )
        patched: list[OutputConfig] = []
        for cfg in configs:
            if cfg.name == target_name and desired_enabled:
                patched.append(
                    OutputConfig(
                        name=cfg.name,
                        enabled=True,
                        x=cfg.x,
                        y=cfg.y,
                        mode=eff_mode,
                        scale=eff_scale,
                        transform=eff_transform,
                    )
                )
            else:
                patched.append(cfg)

        cmds = self._apply_configs_two_phase(
            patched,
            outputs,
            recompute_fn=lambda live: plan_extend_strip(
                live,
                active_order,
                align=align,
                saved_hints=state.saved_outputs,
            ),
        )

        if not self.dry_run:
            snapshot_enabled_outputs(state, self.backend.list_outputs())
        self._save_state(state)

        summary = f"Updated {target_name}"
        self.notify(summary)
        return ActionResult(summary=summary, commands=cmds, mirror_commands=[])

    def save_current_profile(self, name: str) -> Profile:
        outputs = self.list_outputs()
        state = self._load_state()
        active_mirror = get_active_mirror(state)

        configs: list[OutputConfig] = []
        fingerprints: dict[str, str] = {}
        for output in outputs:
            fingerprints[output.name] = output.fingerprint
            if output.enabled:
                configs.append(
                    OutputConfig(
                        name=output.name,
                        enabled=True,
                        x=output.x,
                        y=output.y,
                        mode=output.current_mode.spec() if output.current_mode else None,
                        scale=output.scale,
                        transform=output.transform,
                    )
                )
            else:
                configs.append(OutputConfig(name=output.name, enabled=False))

        mirror_spec = (
            (active_mirror.source, list(active_mirror.targets))
            if active_mirror is not None
            else None
        )
        profile = Profile(
            name=name,
            outputs=configs,
            mirror=mirror_spec,
            fingerprints=fingerprints,
        )
        if not self.dry_run:
            save_profile(profile, self.profiles_path)
            self.notify(f"Saved profile '{name}'")
        return profile

    def delete_saved_profile(self, name: str) -> bool:
        if self.dry_run:
            return True
        removed = delete_profile(name, self.profiles_path)
        if removed:
            self.notify(f"Deleted profile '{name}'")
        return removed

    def _remap_profile_to_outputs(
        self,
        profile: Profile,
        outputs: list[Output],
    ) -> tuple[list[OutputConfig], tuple[str, list[str]] | None]:
        connected_by_name = {o.name: o for o in outputs}
        connected_by_fp = {o.fingerprint: o.name for o in outputs}

        name_map: dict[str, str] = {}
        for cfg in profile.outputs:
            if cfg.name in connected_by_name:
                name_map[cfg.name] = cfg.name
            else:
                fp = profile.fingerprints.get(cfg.name)
                if fp and fp in connected_by_fp:
                    name_map[cfg.name] = connected_by_fp[fp]

        remapped: list[OutputConfig] = []
        seen_live: set[str] = set()
        for cfg in profile.outputs:
            live_name = name_map.get(cfg.name)
            if live_name is None or live_name in seen_live:
                continue
            seen_live.add(live_name)
            remapped.append(
                OutputConfig(
                    name=live_name,
                    enabled=cfg.enabled,
                    x=cfg.x,
                    y=cfg.y,
                    mode=cfg.mode,
                    scale=cfg.scale,
                    transform=cfg.transform,
                )
            )

        for output in outputs:
            if output.name not in seen_live:
                remapped.append(OutputConfig(name=output.name, enabled=False))

        mirror = None
        if profile.mirror is not None:
            src, targets = profile.mirror
            live_src = name_map.get(src)
            live_targets = [name_map[t] for t in targets if t in name_map and name_map[t] != live_src]
            if live_src and live_targets:
                mirror = (live_src, live_targets)

        return remapped, mirror

    def apply_profile(self, name: str) -> ActionResult:
        profiles = self.list_profiles()
        profile = next((p for p in profiles if p.name == name), None)
        if profile is None:
            raise ValueError(f"Profile not found: {name}")

        outputs = self.list_outputs()
        state = self._load_state()
        snapshot_enabled_outputs(state, outputs)
        stop_mirrors(state, dry_run=self.dry_run)

        configs, mirror = self._remap_profile_to_outputs(profile, outputs)
        if not any(cfg.enabled for cfg in configs):
            raise ValueError(f"Profile '{name}' matches no connected outputs.")

        cmds = self._apply_configs_two_phase(configs, outputs)
        mirror_cmds: list[list[str]] = []

        if mirror is not None:
            if not self.dry_run and self.mirror_delay > 0:
                time.sleep(self.mirror_delay)
            from .mirror import build_wl_mirror_cmd

            src, targets = mirror
            mirror_cmds = [build_wl_mirror_cmd(src, target) for target in targets]
            state.mirror = start_mirrors(src, targets, dry_run=self.dry_run)

        self._save_state(state)
        summary = f"Applied profile '{name}'"
        self.notify(summary)
        return ActionResult(summary=summary, commands=cmds, mirror_commands=mirror_cmds)

    def apply_auto(self, *, align: str = "center") -> ActionResult:
        outputs = self.list_outputs()
        profiles = self.list_profiles()
        match = find_matching_profile(outputs, profiles)
        if match is not None:
            return self.apply_profile(match.name)
        if len(outputs) == 1:
            return self.apply_single(outputs[0].name)
        return self.apply_extend([o.name for o in sort_outputs_default(outputs)], align=align)
