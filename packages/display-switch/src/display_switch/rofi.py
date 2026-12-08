"""Adaptive Rofi UI supporting 1, 2, and N connected displays plus saved profiles."""

from __future__ import annotations

import html
import os
import subprocess
from dataclasses import dataclass

from .controller import DisplayController
from .geometry import sort_outputs_default
from .mirror import get_active_mirror, stop_mirrors
from .models import VALID_TRANSFORMS, Output
from .state import load_runtime_state, save_runtime_state


@dataclass(frozen=True)
class MenuRow:
    """Single clickable item in a Rofi dmenu list."""

    key: str
    title: str
    detail: str

    def format_pango(self) -> str:
        safe_title = html.escape(self.title)
        safe_detail = html.escape(self.detail)
        return (
            f"<span color='#89b4fa'><b>{safe_title:<22}</b></span>  "
            f"<span color='#cdd6f4'>{safe_detail}</span>"
        )


def _rofi_base_cmd(prompt: str, mesg: str, *, allow_custom: bool = False) -> list[str]:
    cmd = [
        "rofi",
        "-dmenu",
        "-i",
        "-markup-rows",
        "-p",
        prompt,
        "-mesg",
        mesg,
    ]
    if not allow_custom:
        cmd.append("-no-custom")
    theme = os.environ.get("DISPLAY_SWITCH_ROFI_THEME")
    if theme:
        cmd.extend(["-theme", theme])
    return cmd


def prompt_menu(prompt: str, mesg: str, rows: list[MenuRow]) -> str | None:
    """Display a Rofi menu and return the chosen MenuRow.key or None on Esc."""
    if not rows:
        return None

    rendered = "\n".join(row.format_pango() for row in rows) + "\n"
    cmd = [*_rofi_base_cmd(prompt, mesg), "-format", "i"]
    proc = subprocess.run(cmd, input=rendered, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        return None
    raw_idx = proc.stdout.strip()
    if not raw_idx.isdigit():
        return None
    idx = int(raw_idx)
    if 0 <= idx < len(rows):
        return rows[idx].key
    return None


def prompt_text(prompt: str, mesg: str, suggestions: list[str] | None = None) -> str | None:
    """Prompt the user for text input via Rofi (with optional autocomplete suggestions)."""
    payload = "\n".join(suggestions or [])
    if payload:
        payload += "\n"
    cmd = _rofi_base_cmd(prompt, mesg, allow_custom=True)
    proc = subprocess.run(cmd, input=payload, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        return None
    value = proc.stdout.strip()
    return value or None


def is_rofi_running() -> bool:
    proc = subprocess.run(["pgrep", "-x", "rofi"], stdout=subprocess.DEVNULL, check=False)
    return proc.returncode == 0


def toggle_off_rofi() -> bool:
    """Close an already-open Rofi window (for SUPER + P toggle behavior)."""
    if is_rofi_running():
        subprocess.run(["pkill", "-x", "rofi"], check=False)
        return True
    return False


def _pick_output(
    outputs: list[Output],
    prompt: str,
    mesg: str,
    *,
    exclude: set[str] | None = None,
) -> str | None:
    candidates = [o for o in outputs if not exclude or o.name not in exclude]
    rows = [
        MenuRow(
            key=out.name,
            title=out.name,
            detail=f"{out.label} ({'on' if out.enabled else 'off'})",
        )
        for out in candidates
    ]
    return prompt_menu(prompt, mesg, rows)


def _run_profiles_submenu(controller: DisplayController, mesg: str) -> None:
    while True:
        profiles = controller.list_profiles()
        rows: list[MenuRow] = [
            MenuRow(
                key=f"apply:{p.name}",
                title=f"Apply: {p.name}",
                detail=", ".join(cfg.name for cfg in p.outputs if cfg.enabled) or "disabled",
            )
            for p in profiles
        ]
        rows.append(MenuRow(key="save", title="Save Current", detail="Save active layout as profile"))
        if profiles:
            rows.append(MenuRow(key="delete", title="Delete Profile...", detail="Remove a saved profile"))
        rows.append(MenuRow(key="back", title="Back", detail="Return to main display menu"))

        choice = prompt_menu("Profiles", mesg, rows)
        if choice is None or choice == "back":
            return
        if choice.startswith("apply:"):
            controller.apply_profile(choice.removeprefix("apply:"))
            return
        if choice == "save":
            suggestions = [p.name for p in profiles]
            name = prompt_text(
                "Save Profile",
                "Type profile name (e.g. desk, presentation, docked)",
                suggestions=suggestions,
            )
            if name:
                controller.save_current_profile(name)
            return
        if choice == "delete":
            del_rows = [
                MenuRow(
                    key=p.name,
                    title=p.name,
                    detail=", ".join(cfg.name for cfg in p.outputs if cfg.enabled) or "empty",
                )
                for p in profiles
            ]
            target = prompt_menu("Delete Profile", "Select profile to delete", del_rows)
            if target:
                controller.delete_saved_profile(target)
                continue
            return


def _run_configure_output_submenu(
    controller: DisplayController,
    outputs: list[Output],
    mesg: str,
) -> None:
    target = _pick_output(outputs, "Configure Output", mesg)
    if not target:
        return
    out = next(o for o in outputs if o.name == target)
    scale_label = f"{out.scale:g}" if out.scale else "default"
    rows = [
        MenuRow(
            key="toggle",
            title="Disable Output" if out.enabled else "Enable Output",
            detail=f"Currently {'enabled' if out.enabled else 'disabled'}",
        ),
        MenuRow(key="scale", title="Set Scale...", detail=f"Current: {scale_label}"),
        MenuRow(key="transform", title="Set Rotation...", detail=f"Current: {out.transform}"),
        MenuRow(key="mode", title="Set Resolution...", detail=out.current_mode.spec() if out.current_mode else "preferred"),
    ]
    action = prompt_menu(f"Output: {target}", html.escape(out.label), rows)
    if not action:
        return
    if action == "toggle":
        controller.configure_output(target, enabled=not out.enabled)
    elif action == "scale":
        scale_rows = [
            MenuRow(key=s, title=f"{s}x", detail=f"Apply scale {s} to {target}")
            for s in ("1", "1.25", "1.5", "1.75", "2")
        ]
        chosen = prompt_menu(f"Scale: {target}", "Choose logical UI scale", scale_rows)
        if chosen:
            controller.configure_output(target, enabled=True, scale=float(chosen))
    elif action == "transform":
        rot_rows = [
            MenuRow(key=t, title=t, detail=f"Rotate/flip {target} -> {t}")
            for t in VALID_TRANSFORMS
        ]
        chosen = prompt_menu(f"Rotation: {target}", "Choose output transform", rot_rows)
        if chosen:
            controller.configure_output(target, enabled=True, transform=chosen)
    elif action == "mode":
        seen_specs: set[str] = set()
        mode_rows: list[MenuRow] = []
        for m in out.modes:
            spec = m.spec()
            if spec in seen_specs:
                continue
            seen_specs.add(spec)
            tags = [t for t, flag in (("current", m.current), ("preferred", m.preferred)) if flag]
            mode_rows.append(MenuRow(key=spec, title=spec, detail=", ".join(tags) or "available"))
        chosen = prompt_menu(f"Mode: {target}", "Choose display resolution & refresh", mode_rows)
        if chosen:
            controller.configure_output(target, enabled=True, mode=chosen)


def _run_two_monitor_menu(controller: DisplayController, outputs: list[Output], desc: str) -> None:
    ordered = sort_outputs_default(outputs)
    primary, secondary = ordered[0], ordered[1]
    mesg = f"<b>SUPER + P</b> • Current: {html.escape(desc)} ({html.escape(controller.backend.name)})"

    rows = [
        MenuRow(key="mirror_p_to_s", title="Mirror (Primary)", detail=f"Duplicate {primary.name} -> {secondary.name}"),
        MenuRow(key="mirror_s_to_p", title="Mirror (External)", detail=f"Duplicate {secondary.name} -> {primary.name}"),
        MenuRow(key="extend_right", title="Extend Right", detail=f"{primary.name} (left) + {secondary.name} (right)"),
        MenuRow(key="extend_left", title="Extend Left", detail=f"{secondary.name} (left) + {primary.name} (right)"),
        MenuRow(key="extend_vertical", title="Extend Above / Below...", detail="Stack monitors vertically"),
        MenuRow(key="only_p", title=f"Only {primary.name}", detail=primary.label),
        MenuRow(key="only_s", title=f"Only {secondary.name}", detail=secondary.label),
        MenuRow(key="configure", title="Configure Output...", detail="Toggle, scale, rotate, or set resolution"),
        MenuRow(key="profiles", title="Profiles...", detail="Apply, save, or delete display profiles"),
    ]

    choice = prompt_menu("Display", mesg, rows)
    if not choice:
        return
    if choice == "mirror_p_to_s":
        controller.apply_mirror(primary.name, [secondary.name])
    elif choice == "mirror_s_to_p":
        controller.apply_mirror(secondary.name, [primary.name])
    elif choice == "extend_right":
        controller.apply_extend([primary.name, secondary.name])
    elif choice == "extend_left":
        controller.apply_extend([secondary.name, primary.name])
    elif choice == "extend_vertical":
        v_rows = [
            MenuRow(key="above", title="External Above", detail=f"{secondary.name} above {primary.name}"),
            MenuRow(key="below", title="External Below", detail=f"{secondary.name} below {primary.name}"),
        ]
        rel = prompt_menu("Vertical Stack", mesg, v_rows)
        if rel:
            controller.apply_place_relative(primary.name, secondary.name, rel)
    elif choice == "only_p":
        controller.apply_single(primary.name)
    elif choice == "only_s":
        controller.apply_single(secondary.name)
    elif choice == "configure":
        _run_configure_output_submenu(controller, ordered, mesg)
    elif choice == "profiles":
        _run_profiles_submenu(controller, mesg)


def _run_multi_monitor_menu(controller: DisplayController, outputs: list[Output], desc: str) -> None:
    ordered = sort_outputs_default(outputs)
    mesg = (
        f"<b>SUPER + P</b> • {len(ordered)} displays • "
        f"Current: {html.escape(desc)} ({html.escape(controller.backend.name)})"
    )

    rows = [
        MenuRow(
            key="extend_all",
            title="Extend All",
            detail=" | ".join(o.name for o in ordered),
        ),
        MenuRow(
            key="arrange_order",
            title="Arrange Left -> Right...",
            detail="Pick display order step by step",
        ),
        MenuRow(
            key="place_relative",
            title="Place Monitor Relative...",
            detail="Place one display left/right/above/below another",
        ),
        MenuRow(
            key="mirror",
            title="Mirror...",
            detail="Duplicate one source display to selected/all others",
        ),
        MenuRow(
            key="only_single",
            title="Only Single Monitor...",
            detail="Turn off all other connected displays",
        ),
        MenuRow(
            key="configure",
            title="Configure Output...",
            detail="Toggle on/off, scale, rotate, or set resolution",
        ),
        MenuRow(
            key="profiles",
            title="Profiles...",
            detail="Apply, save, or delete display profiles",
        ),
    ]

    choice = prompt_menu("Display", mesg, rows)
    if not choice:
        return
    if choice == "extend_all":
        controller.apply_extend([o.name for o in ordered])
    elif choice == "arrange_order":
        chosen_order: list[str] = []
        remaining = list(ordered)
        while remaining:
            step_num = len(chosen_order) + 1
            pick_rows = [
                MenuRow(key=o.name, title=o.name, detail=o.label)
                for o in remaining
            ]
            picked = prompt_menu(
                f"Position #{step_num}",
                f"Order so far: {' | '.join(chosen_order) or '(none)'}",
                pick_rows,
            )
            if not picked:
                return
            chosen_order.append(picked)
            remaining = [o for o in remaining if o.name != picked]
        controller.apply_extend(chosen_order)
    elif choice == "place_relative":
        target = _pick_output(ordered, "Monitor to Move", "Step 1: Select target display")
        if not target:
            return
        rel_rows = [
            MenuRow(key="left", title="Left of", detail=f"Place {target} to the left of anchor"),
            MenuRow(key="right", title="Right of", detail=f"Place {target} to the right of anchor"),
            MenuRow(key="above", title="Above", detail=f"Place {target} directly above anchor"),
            MenuRow(key="below", title="Below", detail=f"Place {target} directly below anchor"),
        ]
        relation = prompt_menu("Placement", f"Step 2: Where should {target} go?", rel_rows)
        if not relation:
            return
        anchor = _pick_output(
            ordered,
            "Anchor Monitor",
            f"Step 3: Place {target} {relation} which display?",
            exclude={target},
        )
        if anchor:
            controller.apply_place_relative(anchor, target, relation)
    elif choice == "mirror":
        source = _pick_output(ordered, "Mirror Source", "Step 1: Choose source display")
        if not source:
            return
        others = [o for o in ordered if o.name != source]
        target_rows = [
            MenuRow(
                key="__all__",
                title="All Other Monitors",
                detail=", ".join(o.name for o in others),
            ),
            *[MenuRow(key=o.name, title=o.name, detail=o.label) for o in others],
        ]
        target_choice = prompt_menu("Mirror Target", f"Step 2: Mirror {source} onto...", target_rows)
        if not target_choice:
            return
        targets = [o.name for o in others] if target_choice == "__all__" else [target_choice]
        keep_extended = [o.name for o in others if o.name not in targets]
        controller.apply_mirror(source, targets, keep_extended=keep_extended)
    elif choice == "only_single":
        single = _pick_output(ordered, "Only Monitor", "Disable all other connected displays")
        if single:
            controller.apply_single(single)
    elif choice == "configure":
        _run_configure_output_submenu(controller, ordered, mesg)
    elif choice == "profiles":
        _run_profiles_submenu(controller, mesg)


def run_rofi_menu(controller: DisplayController) -> int:
    """Entry point for `display-switch` / `display-switch menu`."""
    if toggle_off_rofi():
        return 0

    outputs, _active_mirror, desc = controller.status()
    if not outputs:
        controller.notify("No displays detected")
        return 1

    if len(outputs) == 1:
        only = outputs[0]
        state = load_runtime_state(controller.runtime_state_path)
        if get_active_mirror(state) is not None or not only.enabled:
            controller.apply_single(only.name)
        else:
            stop_mirrors(state, dry_run=controller.dry_run)
            save_runtime_state(state, controller.runtime_state_path)
            controller.notify(f"No external monitor detected ({only.name} only)")
        return 0

    if len(outputs) == 2:
        _run_two_monitor_menu(controller, outputs, desc)
    else:
        _run_multi_monitor_menu(controller, outputs, desc)
    return 0
