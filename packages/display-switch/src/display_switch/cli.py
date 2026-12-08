"""CLI entry point and subcommand definitions for display-switch."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections.abc import Sequence

from .backends import detect_backend
from .controller import ActionResult, DisplayController
from .models import VALID_TRANSFORMS
from .rofi import run_rofi_menu


def build_parser() -> argparse.ArgumentParser:
    """Build argument parser with menu fallback and full CLI subcommands."""
    parser = argparse.ArgumentParser(
        prog="display-switch",
        description="Modular Wayland multi-monitor layout, cursor-isolated mirror, and profile switcher.",
    )
    parser.add_argument(
        "--backend",
        choices=("auto", "wlr-randr", "niri"),
        default="auto",
        help="Compositor backend (default: auto via NIRI_SOCKET / wlr-randr)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Plan changes and print compositor commands without applying them",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Suppress desktop notifications",
    )

    sub = parser.add_subparsers(dest="command")

    sub.add_parser("menu", help="Open adaptive Rofi menu (default when no subcommand given)")

    status_p = sub.add_parser("status", help="Show connected displays and active layout")
    status_p.add_argument("--json", action="store_true", help="Print status as JSON")

    only_p = sub.add_parser("only", help="Enable a single display and turn off all others")
    only_p.add_argument("output", help="Target output name (e.g. eDP-1, HDMI-A-1)")

    extend_p = sub.add_parser("extend", help="Arrange displays edge-to-edge left-to-right")
    extend_p.add_argument("outputs", nargs="+", help="Ordered list of outputs from left to right")
    extend_p.add_argument(
        "--align",
        choices=("center", "top", "bottom"),
        default="center",
        help="Vertical alignment when monitor heights differ (default: center)",
    )

    place_p = sub.add_parser("place", help="Place one monitor relative to another")
    place_p.add_argument("target", help="Output to position")
    rel_group = place_p.add_mutually_exclusive_group(required=True)
    rel_group.add_argument("--left-of", dest="left_of", metavar="ANCHOR")
    rel_group.add_argument("--right-of", dest="right_of", metavar="ANCHOR")
    rel_group.add_argument("--above", dest="above", metavar="ANCHOR")
    rel_group.add_argument("--below", dest="below", metavar="ANCHOR")
    place_p.add_argument(
        "--align",
        choices=("center", "top", "bottom"),
        default="center",
        help="Cross-axis alignment (default: center)",
    )

    mirror_p = sub.add_parser("mirror", help="Mirror a source output with cursor isolation")
    mirror_p.add_argument("source", help="Source output to mirror from")
    mirror_p.add_argument(
        "targets",
        nargs="*",
        help="Target output(s) to mirror onto (defaults to all other connected outputs)",
    )
    mirror_p.add_argument(
        "--keep-extended",
        nargs="*",
        default=[],
        help="Additional outputs to keep extended alongside source",
    )
    mirror_p.add_argument(
        "--align",
        choices=("center", "top", "bottom"),
        default="center",
    )

    out_p = sub.add_parser("output", help="Configure a single output's state/scale/rotation/mode")
    out_p.add_argument("name", help="Output name")
    state_group = out_p.add_mutually_exclusive_group()
    state_group.add_argument("--on", dest="enabled", action="store_const", const=True)
    state_group.add_argument("--off", dest="enabled", action="store_const", const=False)
    out_p.add_argument("--scale", type=float, default=None, help="Display scale factor (e.g. 1.5)")
    out_p.add_argument(
        "--transform",
        choices=VALID_TRANSFORMS,
        default=None,
        help="Rotation/flip transform",
    )
    out_p.add_argument("--mode", default=None, help="Mode string (e.g. 1920x1080@60.000)")
    out_p.add_argument(
        "--align",
        choices=("center", "top", "bottom"),
        default="center",
    )

    prof_p = sub.add_parser("profile", help="Manage saved display profiles")
    prof_sub = prof_p.add_subparsers(dest="profile_cmd", required=True)
    prof_sub.add_parser("list", help="List saved profiles")
    prof_save = prof_sub.add_parser("save", help="Save current layout as a named profile")
    prof_save.add_argument("name")
    prof_apply = prof_sub.add_parser("apply", help="Apply a saved profile")
    prof_apply.add_argument("name")
    prof_del = prof_sub.add_parser("delete", help="Delete a saved profile")
    prof_del.add_argument("name")

    auto_p = sub.add_parser(
        "auto",
        help="Apply matching saved profile for connected monitors (or extend all)",
    )
    auto_p.add_argument(
        "--align",
        choices=("center", "top", "bottom"),
        default="center",
    )

    return parser


def _print_result(result: ActionResult, *, dry_run: bool) -> None:
    prefix = "[dry-run] " if dry_run else ""
    print(f"{prefix}{result.summary}")
    if dry_run:
        for cmd in result.commands:
            print(f"  cmd: {' '.join(cmd)}")
        for cmd in result.mirror_commands:
            print(f"  mirror: {' '.join(cmd)}")


def _handle_status(controller: DisplayController, as_json: bool) -> int:
    outputs, active_mirror, desc = controller.status()
    if as_json:
        payload = {
            "backend": controller.backend.name,
            "layout": desc,
            "mirror": active_mirror.to_dict() if active_mirror else None,
            "outputs": [
                {
                    "name": o.name,
                    "label": o.label,
                    "enabled": o.enabled,
                    "position": {"x": o.x, "y": o.y},
                    "logical_size": list(o.effective_logical_size()),
                    "scale": o.scale,
                    "transform": o.transform,
                    "current_mode": o.current_mode.spec() if o.current_mode else None,
                    "fingerprint": o.fingerprint,
                }
                for o in outputs
            ],
        }
        print(json.dumps(payload, indent=2))
        return 0

    print(f"Backend: {controller.backend.name}")
    print(f"Layout:  {desc}")
    for o in outputs:
        w, h = o.effective_logical_size()
        state = "on " if o.enabled else "off"
        scale = f"@{o.scale:g}x" if o.scale else ""
        rot = f" rot={o.transform}" if o.transform != "normal" else ""
        print(f"  - {o.name:12s} [{state}] {w}x{h}{scale}{rot} at ({o.x},{o.y})  {o.label}")
    return 0


def run_cli(
    argv: Sequence[str] | None = None,
    *,
    controller: DisplayController | None = None,
) -> int:
    """Parse arguments and execute the requested command."""
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)

    if controller is None:
        backend = detect_backend(args.backend)
        controller = DisplayController(
            backend,
            dry_run=args.dry_run,
            quiet=args.quiet,
        )

    cmd = args.command or "menu"
    if cmd == "menu":
        return run_rofi_menu(controller)
    if cmd == "status":
        return _handle_status(controller, args.json)
    if cmd == "only":
        _print_result(controller.apply_single(args.output), dry_run=args.dry_run)
        return 0
    if cmd == "extend":
        _print_result(controller.apply_extend(args.outputs, align=args.align), dry_run=args.dry_run)
        return 0
    if cmd == "place":
        if args.left_of:
            anchor, rel = args.left_of, "left"
        elif args.right_of:
            anchor, rel = args.right_of, "right"
        elif args.above:
            anchor, rel = args.above, "above"
        else:
            anchor, rel = args.below, "below"
        _print_result(
            controller.apply_place_relative(anchor, args.target, rel, align=args.align),
            dry_run=args.dry_run,
        )
        return 0
    if cmd == "mirror":
        _print_result(
            controller.apply_mirror(
                args.source,
                args.targets or None,
                keep_extended=args.keep_extended or None,
                align=args.align,
            ),
            dry_run=args.dry_run,
        )
        return 0
    if cmd == "output":
        _print_result(
            controller.configure_output(
                args.name,
                enabled=args.enabled,
                mode=args.mode,
                scale=args.scale,
                transform=args.transform,
                align=args.align,
            ),
            dry_run=args.dry_run,
        )
        return 0
    if cmd == "profile":
        if args.profile_cmd == "list":
            profiles = controller.list_profiles()
            if not profiles:
                print("No saved profiles.")
                return 0
            for p in profiles:
                enabled = ", ".join(c.name for c in p.outputs if c.enabled)
                mirror_info = f" [mirror: {p.mirror[0]} -> {', '.join(p.mirror[1])}]" if p.mirror else ""
                print(f"{p.name}: {enabled}{mirror_info}")
            return 0
        if args.profile_cmd == "save":
            controller.save_current_profile(args.name)
            print(f"Saved profile '{args.name}'")
            return 0
        if args.profile_cmd == "apply":
            _print_result(controller.apply_profile(args.name), dry_run=args.dry_run)
            return 0
        if args.profile_cmd == "delete":
            removed = controller.delete_saved_profile(args.name)
            if not removed:
                print(f"Profile not found: {args.name}", file=sys.stderr)
                return 1
            print(f"Deleted profile '{args.name}'")
            return 0
    if cmd == "auto":
        _print_result(controller.apply_auto(align=args.align), dry_run=args.dry_run)
        return 0

    parser.error(f"Unhandled command: {cmd}")
    return 2


def main(argv: Sequence[str] | None = None) -> int:
    try:
        return run_cli(argv)
    except (OSError, subprocess.SubprocessError, TypeError, ValueError) as exc:
        print(f"display-switch: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
