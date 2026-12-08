"""Pure multi-monitor geometry and layout calculation engine."""

from __future__ import annotations

from collections.abc import Mapping

from .models import MirrorSession, Output, OutputConfig, SavedOutputConfig

MIRROR_GAP = 10000
VALID_ALIGNMENTS = ("center", "top", "bottom")


def sort_outputs_default(outputs: list[Output]) -> list[Output]:
    """Order outputs deterministically: internal panel(s) first, then alphabetical."""
    return sorted(outputs, key=lambda o: (not o.is_internal, o.name))


def sort_outputs_by_position(outputs: list[Output]) -> list[Output]:
    """Order enabled outputs visually left-to-right / top-to-bottom, then disabled."""
    enabled = sorted((o for o in outputs if o.enabled), key=lambda o: (o.x, o.y, o.name))
    disabled = sort_outputs_default([o for o in outputs if not o.enabled])
    return [*enabled, *disabled]


def _restore_attrs(
    output: Output,
    saved_hints: Mapping[str, SavedOutputConfig] | None,
) -> tuple[str | None, float | None, str | None]:
    """Return attributes to apply when re-enabling a disabled output."""
    if output.enabled:
        return None, None, None
    hint = saved_hints.get(output.name) if saved_hints else None
    if hint is None:
        return None, None, None
    return hint.mode, hint.scale, hint.transform


def _hint_for(
    output: Output,
    saved_hints: Mapping[str, SavedOutputConfig] | None,
) -> SavedOutputConfig | None:
    return saved_hints.get(output.name) if saved_hints else None


def _align_offset(max_span: int, span: int, align: str) -> int:
    if align == "top":
        return 0
    if align == "bottom":
        return max(0, max_span - span)
    if align == "center":
        return max(0, (max_span - span) // 2)
    raise ValueError(f"Unsupported alignment: {align!r}")


def plan_single(
    outputs: list[Output],
    target_name: str,
    saved_hints: Mapping[str, SavedOutputConfig] | None = None,
) -> list[OutputConfig]:
    """Enable only target_name at (0, 0) and turn off all other outputs."""
    by_name = {o.name: o for o in outputs}
    if target_name not in by_name:
        raise ValueError(f"Unknown output: {target_name}")

    configs: list[OutputConfig] = []
    for output in outputs:
        if output.name == target_name:
            mode, scale, transform = _restore_attrs(output, saved_hints)
            configs.append(
                OutputConfig(
                    name=output.name,
                    enabled=True,
                    x=0,
                    y=0,
                    mode=mode,
                    scale=scale,
                    transform=transform,
                )
            )
        else:
            configs.append(OutputConfig(name=output.name, enabled=False))
    return configs


def plan_extend_strip(
    outputs: list[Output],
    ordered_names: list[str],
    align: str = "center",
    saved_hints: Mapping[str, SavedOutputConfig] | None = None,
) -> list[OutputConfig]:
    """Lay out ordered_names horizontally left-to-right; disable any unlisted outputs."""
    if not ordered_names:
        raise ValueError("At least one output must be specified for extend.")
    if align not in VALID_ALIGNMENTS:
        raise ValueError(f"Unsupported alignment: {align!r}")

    by_name = {o.name: o for o in outputs}
    seen: set[str] = set()
    ordered_outputs: list[Output] = []
    for name in ordered_names:
        if name not in by_name:
            raise ValueError(f"Unknown output: {name}")
        if name in seen:
            raise ValueError(f"Duplicate output in extend order: {name}")
        seen.add(name)
        ordered_outputs.append(by_name[name])

    sizes = {o.name: o.effective_logical_size(_hint_for(o, saved_hints)) for o in ordered_outputs}
    max_h = max(h for _, h in sizes.values())

    configs_by_name: dict[str, OutputConfig] = {}
    cursor_x = 0
    for output in ordered_outputs:
        width, height = sizes[output.name]
        y = _align_offset(max_h, height, align)
        mode, scale, transform = _restore_attrs(output, saved_hints)
        configs_by_name[output.name] = OutputConfig(
            name=output.name,
            enabled=True,
            x=cursor_x,
            y=y,
            mode=mode,
            scale=scale,
            transform=transform,
        )
        cursor_x += width

    for output in outputs:
        if output.name not in configs_by_name:
            configs_by_name[output.name] = OutputConfig(name=output.name, enabled=False)

    return [configs_by_name[o.name] for o in outputs]


def plan_place_relative(
    outputs: list[Output],
    anchor_name: str,
    target_name: str,
    relation: str,
    align: str = "center",
    saved_hints: Mapping[str, SavedOutputConfig] | None = None,
) -> list[OutputConfig]:
    """Place target_name relative to anchor_name while keeping currently enabled outputs."""
    if relation not in {"left", "right", "above", "below"}:
        raise ValueError(f"Unsupported relation: {relation!r}")
    if align not in VALID_ALIGNMENTS:
        raise ValueError(f"Unsupported alignment: {align!r}")
    if anchor_name == target_name:
        raise ValueError("Anchor and target outputs must be different.")

    by_name = {o.name: o for o in outputs}
    if anchor_name not in by_name:
        raise ValueError(f"Unknown anchor output: {anchor_name}")
    if target_name not in by_name:
        raise ValueError(f"Unknown target output: {target_name}")

    active_names = [o.name for o in outputs if o.enabled or o.name in {anchor_name, target_name}]
    positions: dict[str, tuple[int, int]] = {}
    sizes: dict[str, tuple[int, int]] = {}

    for name in active_names:
        output = by_name[name]
        sizes[name] = output.effective_logical_size(_hint_for(output, saved_hints))
        positions[name] = (output.x, output.y)

    anchor_x, anchor_y = positions[anchor_name]
    anchor_w, anchor_h = sizes[anchor_name]
    target_w, target_h = sizes[target_name]

    if relation == "right":
        tx = anchor_x + anchor_w
        ty = anchor_y + _align_offset(anchor_h, target_h, align) if target_h <= anchor_h else anchor_y - _align_offset(target_h, anchor_h, align)
    elif relation == "left":
        tx = anchor_x - target_w
        ty = anchor_y + _align_offset(anchor_h, target_h, align) if target_h <= anchor_h else anchor_y - _align_offset(target_h, anchor_h, align)
    elif relation == "below":
        tx = anchor_x + _align_offset(anchor_w, target_w, align) if target_w <= anchor_w else anchor_x - _align_offset(target_w, anchor_w, align)
        ty = anchor_y + anchor_h
    else:  # above
        tx = anchor_x + _align_offset(anchor_w, target_w, align) if target_w <= anchor_w else anchor_x - _align_offset(target_w, anchor_w, align)
        ty = anchor_y - target_h

    positions[target_name] = (tx, ty)

    min_x = min(x for x, _ in positions.values())
    min_y = min(y for _, y in positions.values())

    configs: list[OutputConfig] = []
    for output in outputs:
        if output.name not in positions:
            configs.append(OutputConfig(name=output.name, enabled=False))
            continue
        nx = positions[output.name][0] - min_x
        ny = positions[output.name][1] - min_y
        mode, scale, transform = _restore_attrs(output, saved_hints)
        configs.append(
            OutputConfig(
                name=output.name,
                enabled=True,
                x=nx,
                y=ny,
                mode=mode,
                scale=scale,
                transform=transform,
            )
        )
    return configs


def plan_mirror(
    outputs: list[Output],
    source_name: str,
    target_names: list[str],
    keep_extended: list[str] | None = None,
    align: str = "center",
    saved_hints: Mapping[str, SavedOutputConfig] | None = None,
) -> list[OutputConfig]:
    """Configure source (+ optional extended monitors) and isolate mirror sinks behind a 10000px gap."""
    if not target_names:
        raise ValueError("Mirror mode requires at least one target output.")
    if align not in VALID_ALIGNMENTS:
        raise ValueError(f"Unsupported alignment: {align!r}")

    by_name = {o.name: o for o in outputs}
    if source_name not in by_name:
        raise ValueError(f"Unknown mirror source: {source_name}")
    for target in target_names:
        if target not in by_name:
            raise ValueError(f"Unknown mirror target: {target}")
        if target == source_name:
            raise ValueError(f"Mirror source and target cannot be the same: {target}")

    dedup_targets = list(dict.fromkeys(target_names))
    extended_strip = [source_name]
    for name in keep_extended or []:
        if name in by_name and name != source_name and name not in dedup_targets and name not in extended_strip:
            extended_strip.append(name)

    strip_configs = {
        cfg.name: cfg
        for cfg in plan_extend_strip(
            [by_name[n] for n in extended_strip],
            extended_strip,
            align=align,
            saved_hints=saved_hints,
        )
    }

    max_right = 0
    max_bottom = 0
    for name in extended_strip:
        cfg = strip_configs[name]
        w, h = by_name[name].effective_logical_size(_hint_for(by_name[name], saved_hints))
        max_right = max(max_right, cfg.x + w)
        max_bottom = max(max_bottom, cfg.y + h)

    configs_by_name: dict[str, OutputConfig] = dict(strip_configs)
    sink_cursor_x = max_right + MIRROR_GAP
    sink_y = max_bottom + MIRROR_GAP
    for target in dedup_targets:
        out = by_name[target]
        sink_w, _ = out.effective_logical_size(_hint_for(out, saved_hints))
        mode, scale, transform = _restore_attrs(out, saved_hints)
        configs_by_name[target] = OutputConfig(
            name=target,
            enabled=True,
            x=sink_cursor_x,
            y=sink_y,
            mode=mode,
            scale=scale,
            transform=transform,
        )
        sink_cursor_x += sink_w + MIRROR_GAP

    for output in outputs:
        if output.name not in configs_by_name:
            configs_by_name[output.name] = OutputConfig(name=output.name, enabled=False)

    return [configs_by_name[o.name] for o in outputs]


def describe_current_layout(
    outputs: list[Output],
    active_mirror: MirrorSession | None = None,
) -> str:
    """Produce a concise description of the active display topology."""
    if active_mirror is not None:
        targets = ", ".join(active_mirror.targets)
        return f"Mirror ({active_mirror.source} -> {targets})"

    enabled = [o for o in outputs if o.enabled]
    if not enabled:
        return "No active displays"
    if len(enabled) == 1:
        return f"Only {enabled[0].name}"

    xs = {o.x for o in enabled}
    if len(xs) == 1:
        vertical = sorted(enabled, key=lambda o: (o.y, o.name))
        return f"Stacked ({' / '.join(o.name for o in vertical)})"

    horizontal = sorted(enabled, key=lambda o: (o.x, o.y, o.name))
    return f"Extend ({' | '.join(o.name for o in horizontal)})"
