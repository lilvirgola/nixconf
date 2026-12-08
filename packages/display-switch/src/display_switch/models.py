"""Core data models for Wayland outputs, modes, mirror sessions, and profiles."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

VALID_TRANSFORMS: tuple[str, ...] = (
    "normal",
    "90",
    "180",
    "270",
    "flipped",
    "flipped-90",
    "flipped-180",
    "flipped-270",
)

_TRANSFORM_ALIASES: dict[str, str] = {
    "normal": "normal",
    "0": "normal",
    "90": "90",
    "_90": "90",
    "180": "180",
    "_180": "180",
    "270": "270",
    "_270": "270",
    "flipped": "flipped",
    "flipped90": "flipped-90",
    "flipped-90": "flipped-90",
    "flipped_90": "flipped-90",
    "flipped180": "flipped-180",
    "flipped-180": "flipped-180",
    "flipped_180": "flipped-180",
    "flipped270": "flipped-270",
    "flipped-270": "flipped-270",
    "flipped_270": "flipped-270",
}

_MODE_RE = re.compile(r"^(\d+)x(\d+)(?:@(\d+(?:\.\d+)?))?$")


def normalize_transform(value: str | None) -> str:
    """Normalize compositor transform names (e.g. Niri PascalCase) to canonical form."""
    if not value:
        return "normal"
    cleaned = value.strip().lower()
    if cleaned in _TRANSFORM_ALIASES:
        return _TRANSFORM_ALIASES[cleaned]
    if cleaned.startswith("_") and cleaned[1:] in _TRANSFORM_ALIASES:
        return _TRANSFORM_ALIASES[cleaned[1:]]
    raise ValueError(f"Unsupported transform value: {value!r}")


def is_rotated_90(transform: str) -> bool:
    """Return True if the transform swaps width and height."""
    norm = normalize_transform(transform)
    return norm in {"90", "270", "flipped-90", "flipped-270"}


def parse_mode_dims(mode_spec: str | None) -> tuple[int, int] | None:
    """Extract (width, height) from a mode string like '1920x1080@60.000'."""
    if not mode_spec:
        return None
    match = _MODE_RE.match(mode_spec.strip())
    if not match:
        return None
    return int(match.group(1)), int(match.group(2))


@dataclass(frozen=True)
class Mode:
    """A display resolution and optional refresh rate."""

    width: int
    height: int
    refresh: float | None = None
    preferred: bool = False
    current: bool = False

    def spec(self) -> str:
        """Format mode string for wlr-randr / niri."""
        if self.refresh is not None and self.refresh > 0:
            return f"{self.width}x{self.height}@{self.refresh:.3f}"
        return f"{self.width}x{self.height}"


@dataclass(frozen=True)
class SavedOutputConfig:
    """Remembered attributes for an output across off/on cycles."""

    mode: str | None = None
    scale: float | None = None
    transform: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "mode": self.mode,
            "scale": self.scale,
            "transform": self.transform,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SavedOutputConfig:
        raw_scale = data.get("scale")
        scale = float(raw_scale) if raw_scale is not None else None
        raw_transform = data.get("transform")
        transform = normalize_transform(raw_transform) if raw_transform else None
        return cls(
            mode=data.get("mode"),
            scale=scale,
            transform=transform,
        )


@dataclass(frozen=True)
class Output:
    """Snapshot of a Wayland compositor output."""

    name: str
    make: str = ""
    model: str = ""
    serial: str = ""
    description: str = ""
    enabled: bool = False
    x: int = 0
    y: int = 0
    scale: float | None = None
    transform: str = "normal"
    modes: tuple[Mode, ...] = ()
    logical_width: int | None = None
    logical_height: int | None = None

    @property
    def is_internal(self) -> bool:
        """Return True for built-in laptop/tablet panels."""
        return self.name.startswith(("eDP", "LVDS", "DSI"))

    @property
    def fingerprint(self) -> str:
        """Hardware identifier used to match saved profiles across connector shifts."""
        serial = self.serial.strip()
        if serial and serial.lower() not in {"unknown", "0x00000000", "none"}:
            return f"serial:{serial}"
        make_model = ":".join(part.strip() for part in (self.make, self.model) if part.strip())
        if make_model:
            return f"model:{make_model}"
        return f"name:{self.name}"

    @property
    def label(self) -> str:
        """Concise human-readable output label for menus."""
        if self.is_internal:
            return f"{self.name} · Built-in"
        friendly = " ".join(part.strip() for part in (self.make, self.model) if part.strip())
        if friendly:
            return f"{self.name} · {friendly}"
        return self.name

    @property
    def current_mode(self) -> Mode | None:
        return next((m for m in self.modes if m.current), None)

    @property
    def preferred_mode(self) -> Mode | None:
        return next((m for m in self.modes if m.preferred), None)

    def _find_mode_dims(self, hint: SavedOutputConfig | None) -> tuple[int, int]:
        if self.current_mode is not None:
            return self.current_mode.width, self.current_mode.height
        if hint and hint.mode:
            hint_base = hint.mode.split("@", 1)[0]
            for mode in self.modes:
                if mode.spec() == hint.mode or f"{mode.width}x{mode.height}" == hint_base:
                    return mode.width, mode.height
            parsed = parse_mode_dims(hint.mode)
            if parsed is not None:
                return parsed
        if self.preferred_mode is not None:
            return self.preferred_mode.width, self.preferred_mode.height
        if self.modes:
            return self.modes[0].width, self.modes[0].height
        return (1920, 1080)

    def effective_logical_size(self, hint: SavedOutputConfig | None = None) -> tuple[int, int]:
        """Compute effective logical (width, height) accounting for scale and rotation."""
        if self.enabled and self.logical_width and self.logical_height:
            return (self.logical_width, self.logical_height)

        phys_w, phys_h = self._find_mode_dims(hint)
        scale = (
            self.scale
            if self.scale is not None and self.scale > 0
            else (hint.scale if hint and hint.scale is not None and hint.scale > 0 else 1.0)
        )
        transform = (
            self.transform
            if self.enabled
            else (hint.transform if hint and hint.transform else self.transform)
        )
        if is_rotated_90(transform):
            phys_w, phys_h = phys_h, phys_w

        return (max(1, round(phys_w / scale)), max(1, round(phys_h / scale)))

    def snapshot_config(self) -> SavedOutputConfig:
        """Capture current mode/scale/transform while enabled."""
        return SavedOutputConfig(
            mode=self.current_mode.spec() if self.current_mode else None,
            scale=self.scale,
            transform=self.transform,
        )


@dataclass(frozen=True)
class OutputConfig:
    """Target configuration for a single output."""

    name: str
    enabled: bool
    x: int = 0
    y: int = 0
    mode: str | None = None
    scale: float | None = None
    transform: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "enabled": self.enabled,
            "x": self.x,
            "y": self.y,
            "mode": self.mode,
            "scale": self.scale,
            "transform": self.transform,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> OutputConfig:
        raw_scale = data.get("scale")
        raw_transform = data.get("transform")
        return cls(
            name=str(data["name"]),
            enabled=bool(data["enabled"]),
            x=int(data.get("x", 0)),
            y=int(data.get("y", 0)),
            mode=data.get("mode"),
            scale=float(raw_scale) if raw_scale is not None else None,
            transform=normalize_transform(raw_transform) if raw_transform else None,
        )


@dataclass
class MirrorSession:
    """Currently active wl-mirror session."""

    source: str
    targets: list[str]
    pids: dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "targets": list(self.targets),
            "pids": dict(self.pids),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> MirrorSession:
        return cls(
            source=str(data["source"]),
            targets=[str(t) for t in data.get("targets", [])],
            pids={str(k): int(v) for k, v in data.get("pids", {}).items()},
        )


@dataclass
class Profile:
    """Saved multi-monitor profile stored under ~/.config/display-switch/profiles.json."""

    name: str
    outputs: list[OutputConfig]
    mirror: tuple[str, list[str]] | None = None
    fingerprints: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "name": self.name,
            "outputs": [cfg.to_dict() for cfg in self.outputs],
            "fingerprints": dict(self.fingerprints),
        }
        if self.mirror is not None:
            payload["mirror"] = {"source": self.mirror[0], "targets": list(self.mirror[1])}
        else:
            payload["mirror"] = None
        return payload

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Profile:
        mirror_raw = data.get("mirror")
        mirror = (
            (str(mirror_raw["source"]), [str(t) for t in mirror_raw.get("targets", [])])
            if isinstance(mirror_raw, dict) and mirror_raw.get("source")
            else None
        )
        return cls(
            name=str(data["name"]),
            outputs=[OutputConfig.from_dict(item) for item in data.get("outputs", [])],
            mirror=mirror,
            fingerprints={str(k): str(v) for k, v in data.get("fingerprints", {}).items()},
        )
