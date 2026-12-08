"""Runtime output memory and persistent user profiles."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

from .models import MirrorSession, Output, Profile, SavedOutputConfig


def default_runtime_state_path() -> Path:
    """Return runtime state JSON path under $XDG_RUNTIME_DIR."""
    runtime_dir = os.environ.get("XDG_RUNTIME_DIR")
    if runtime_dir:
        base = Path(runtime_dir) / "display-switch"
    else:
        base = Path(f"/tmp/display-switch-{os.getuid()}")
    return base / "state.json"


def default_profiles_path() -> Path:
    """Return persistent profile JSON path under $XDG_CONFIG_HOME."""
    config_home = os.environ.get("XDG_CONFIG_HOME")
    base = Path(config_home) if config_home else Path.home() / ".config"
    return base / "display-switch" / "profiles.json"


@dataclass
class RuntimeState:
    """Ephemeral session state (remembered disabled output attrs + active mirrors)."""

    saved_outputs: dict[str, SavedOutputConfig] = field(default_factory=dict)
    mirror: MirrorSession | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "saved_outputs": {k: v.to_dict() for k, v in self.saved_outputs.items()},
            "mirror": self.mirror.to_dict() if self.mirror is not None else None,
        }

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> RuntimeState:
        saved_raw = data.get("saved_outputs")
        saved_outputs: dict[str, SavedOutputConfig] = {}
        if isinstance(saved_raw, dict):
            for name, cfg in saved_raw.items():
                if isinstance(cfg, dict):
                    saved_outputs[str(name)] = SavedOutputConfig.from_dict(cfg)

        mirror_raw = data.get("mirror")
        mirror = MirrorSession.from_dict(mirror_raw) if isinstance(mirror_raw, dict) else None
        return cls(saved_outputs=saved_outputs, mirror=mirror)


def load_runtime_state(path: Path | None = None) -> RuntimeState:
    """Load runtime state from disk, returning empty state if missing or corrupt."""
    target = path or default_runtime_state_path()
    if not target.exists():
        return RuntimeState()
    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            return RuntimeState.from_dict(raw)
    except (OSError, ValueError, KeyError):
        pass
    return RuntimeState()


def save_runtime_state(state: RuntimeState, path: Path | None = None) -> None:
    """Persist runtime state atomically."""
    target = path or default_runtime_state_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(".tmp")
    tmp.write_text(json.dumps(state.to_dict(), indent=2) + "\n", encoding="utf-8")
    tmp.replace(target)


def snapshot_enabled_outputs(state: RuntimeState, outputs: list[Output]) -> None:
    """Record mode/scale/transform for all currently enabled outputs."""
    for output in outputs:
        if output.enabled:
            state.saved_outputs[output.name] = output.snapshot_config()


def load_profiles(path: Path | None = None) -> list[Profile]:
    """Load all saved profiles from disk."""
    target = path or default_profiles_path()
    if not target.exists():
        return []
    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if not isinstance(raw, dict):
        return []
    profiles_raw = raw.get("profiles", [])
    if not isinstance(profiles_raw, list):
        return []
    profiles: list[Profile] = []
    for item in profiles_raw:
        if isinstance(item, dict) and "name" in item:
            try:
                profiles.append(Profile.from_dict(item))
            except (KeyError, TypeError, ValueError):
                continue
    return profiles


def _write_profiles(profiles: list[Profile], path: Path | None = None) -> None:
    target = path or default_profiles_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = {"profiles": [profile.to_dict() for profile in profiles]}
    tmp = target.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    tmp.replace(target)


def save_profile(profile: Profile, path: Path | None = None) -> list[Profile]:
    """Insert or update a named profile on disk."""
    profiles = [p for p in load_profiles(path) if p.name != profile.name]
    profiles.append(profile)
    profiles.sort(key=lambda p: p.name.lower())
    _write_profiles(profiles, path)
    return profiles


def delete_profile(name: str, path: Path | None = None) -> bool:
    """Delete a saved profile by name; return True if removed."""
    profiles = load_profiles(path)
    filtered = [p for p in profiles if p.name != name]
    if len(filtered) == len(profiles):
        return False
    _write_profiles(filtered, path)
    return True


def find_matching_profile(outputs: list[Output], profiles: list[Profile]) -> Profile | None:
    """Find the saved profile matching currently connected outputs."""
    connected_names = {o.name for o in outputs}
    connected_fps = {o.fingerprint for o in outputs}

    for profile in profiles:
        if {cfg.name for cfg in profile.outputs} == connected_names:
            return profile

    for profile in profiles:
        if profile.fingerprints and set(profile.fingerprints.values()) == connected_fps:
            return profile

    return None
