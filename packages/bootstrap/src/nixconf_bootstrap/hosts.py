"""Dynamic host discovery and metadata parsing from nixos/hosts/*."""

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from nixconf_bootstrap.ui import CATEGORY_ORDER


@dataclass(frozen=True)
class HostInfo:
    """Discovered metadata and provisioning capabilities for a NixOS host."""

    name: str
    path: Path
    description: str
    category: str
    arch: str
    installable: bool
    has_disko: bool
    disko_native: bool
    has_hardware_nix: bool
    disko_device: str | None
    summary: list[str] = field(default_factory=list)
    modules: list[str] = field(default_factory=list)
    imports_hardware: bool = False

    @property
    def storage_mode(self) -> str:
        """Return human-readable storage mode label for display tables."""
        if self.disko_native:
            return "disko"
        if self.has_hardware_nix and self.has_disko:
            return "hardware.nix (+disko)"
        if self.has_hardware_nix or self.imports_hardware:
            return "hardware.nix"
        return "image/custom"

    @property
    def needs_hardware_scan(self) -> bool:
        """Whether this host consumes a nixos-generate-config hardware.nix module."""
        return not self.disko_native and (self.has_hardware_nix or self.imports_hardware)


def host_module_prefix(host_name: str) -> str:
    """Convert a kebab-case host name to camelCase prefix (e.g. vm-minimal -> vmMinimal)."""
    parts = [p for p in re.split(r"[^A-Za-z0-9]+", host_name) if p]
    if not parts:
        return "host"
    return parts[0] + "".join(part[:1].upper() + part[1:] for part in parts[1:])


def parse_disko_device(disko_path: Path) -> str | None:
    """Extract the primary block device path declared in _disko.nix."""
    if not disko_path.is_file():
        return None
    try:
        text = disko_path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return None
    match = re.search(r'device\s*=\s*"([^"]+)"', text)
    return match.group(1) if match else None


def parse_configuration_nix(config_path: Path, host_name: str | None = None) -> dict[str, object]:
    """Inspect a host configuration.nix for platform, disko, hardware, and feature imports."""
    result: dict[str, object] = {
        "arch": "x86_64-linux",
        "imports_disko": False,
        "imports_hardware": False,
        "modules": [],
    }
    if not config_path.is_file():
        return result
    try:
        text = config_path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return result

    arch_match = re.search(r'nixpkgs\.hostPlatform\s*=\s*(?:lib\.mkDefault\s+)?"([^"]+)"', text)
    if arch_match:
        result["arch"] = arch_match.group(1)

    result["imports_disko"] = bool(
        re.search(r'inputs\.disko\.nixosModules\.disko|\./_disko\.nix', text)
    )

    resolved_name = host_name or config_path.parent.name
    expected_hw_module = f"{host_module_prefix(resolved_name)}Hardware"
    modules = re.findall(r'self\.nixosModules\.([A-Za-z0-9_-]+)', text)
    unique_modules: list[str] = []
    imports_hardware = False
    for mod in modules:
        if mod == expected_hw_module:
            imports_hardware = True
            continue
        if mod not in unique_modules:
            unique_modules.append(mod)

    result["imports_hardware"] = imports_hardware
    result["modules"] = unique_modules
    return result


def _infer_category(name: str, arch: str, modules: list[str]) -> str:
    """Infer a sensible category when host.json omits one."""
    lower = name.lower()
    if lower == "iso":
        return "Images"
    if "vm" in lower:
        return "VMs"
    if arch.startswith("aarch64") or lower in {"server", "raspberrypi", "rpi"}:
        return "Servers & SBC"
    if "desktop" in modules or "mangowm" in modules or "niri" in modules:
        return "Workstations"
    return "Other"


def discover_hosts(repo_dir: Path) -> list[HostInfo]:
    """Discover all host definitions under <repo_dir>/nixos/hosts/."""
    hosts_dir = repo_dir / "nixos" / "hosts"
    if not hosts_dir.is_dir():
        return []

    discovered: list[HostInfo] = []
    for entry in sorted(hosts_dir.iterdir(), key=lambda p: p.name):
        if not entry.is_dir() or entry.name.startswith((".", "_")):
            continue
        default_nix = entry / "default.nix"
        config_nix = entry / "configuration.nix"
        if not (default_nix.is_file() and config_nix.is_file()):
            continue

        parsed = parse_configuration_nix(config_nix, entry.name)
        modules = list(parsed["modules"])  # type: ignore[arg-type]
        inferred_arch = str(parsed["arch"])
        imports_disko = bool(parsed["imports_disko"])
        imports_hardware = bool(parsed["imports_hardware"])

        disko_path = entry / "_disko.nix"
        hardware_path = entry / "hardware.nix"
        has_disko = disko_path.is_file()
        has_hardware_nix = hardware_path.is_file()
        disko_native = imports_disko and not imports_hardware
        disko_device = parse_disko_device(disko_path) if has_disko else None

        meta: dict[str, object] = {}
        meta_path = entry / "host.json"
        if meta_path.is_file():
            try:
                raw_meta = json.loads(meta_path.read_text(encoding="utf-8"))
                if isinstance(raw_meta, dict):
                    meta = raw_meta
            except (OSError, json.JSONDecodeError, ValueError):
                meta = {}

        name = str(meta.get("name") or entry.name)
        arch = str(meta.get("arch") or inferred_arch)
        category = str(meta.get("category") or _infer_category(name, arch, modules))
        fallback_desc = f"{name} ({arch}" + (f", {', '.join(modules[:4])}" if modules else "") + ")"
        description = str(meta.get("description") or fallback_desc)
        installable = bool(meta.get("installable", name != "iso"))

        raw_summary = meta.get("summary")
        if isinstance(raw_summary, list):
            summary = [str(item) for item in raw_summary]
        elif modules:
            summary = [f"Enabled modules: {', '.join(modules)}"]
        else:
            summary = []

        discovered.append(
            HostInfo(
                name=name,
                path=entry,
                description=description,
                category=category,
                arch=arch,
                installable=installable,
                has_disko=has_disko,
                disko_native=disko_native,
                has_hardware_nix=has_hardware_nix,
                disko_device=disko_device,
                summary=summary,
                modules=modules,
                imports_hardware=imports_hardware,
            )
        )

    return discovered


def group_hosts_by_category(hosts: list[HostInfo]) -> list[tuple[str, list[HostInfo]]]:
    """Group hosts in canonical CATEGORY_ORDER (plus any custom categories)."""
    grouped: dict[str, list[HostInfo]] = {}
    for host in hosts:
        grouped.setdefault(host.category, []).append(host)

    ordered: list[tuple[str, list[HostInfo]]] = []
    seen: set[str] = set()
    for category in CATEGORY_ORDER:
        if category in grouped:
            ordered.append((category, grouped[category]))
            seen.add(category)
    for category in sorted(grouped):
        if category not in seen:
            ordered.append((category, grouped[category]))
    return ordered
