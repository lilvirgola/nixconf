"""Dynamic feature module discovery from nixos/features/*/*.nix."""

import re
from dataclasses import dataclass
from pathlib import Path

FEATURE_CATEGORY_ORDER = ["core", "system", "services", "apps"]


@dataclass(frozen=True)
class FeatureInfo:
    """Discovered NixOS feature module exported under flake.nixosModules."""

    module_name: str
    category: str
    file_path: Path
    description: str


def _extract_leading_comment(file_path: Path) -> str:
    """Return the first top-level comment line if present."""
    try:
        for line in file_path.read_text(encoding="utf-8", errors="ignore").splitlines()[:5]:
            stripped = line.strip()
            if stripped.startswith("#"):
                text = stripped.lstrip("#").strip()
                if text:
                    return text
    except OSError:
        return ""
    return ""


def discover_features(repo_dir: Path) -> list[FeatureInfo]:
    """Discover all flake.nixosModules.<name> exports under nixos/features/."""
    features_dir = repo_dir / "nixos" / "features"
    if not features_dir.is_dir():
        return []

    categories: list[str] = []
    seen_cats: set[str] = set()
    for cat in FEATURE_CATEGORY_ORDER:
        if (features_dir / cat).is_dir():
            categories.append(cat)
            seen_cats.add(cat)
    for entry in sorted(features_dir.iterdir(), key=lambda p: p.name):
        if entry.is_dir() and not entry.name.startswith((".", "_")) and entry.name not in seen_cats:
            categories.append(entry.name)
            seen_cats.add(entry.name)

    features: list[FeatureInfo] = []
    seen_modules: set[str] = set()

    for category in categories:
        cat_dir = features_dir / category
        for nix_file in sorted(cat_dir.glob("*.nix"), key=lambda p: p.name):
            if nix_file.name.startswith("_"):
                continue
            try:
                content = nix_file.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue

            comment = _extract_leading_comment(nix_file)
            matches = re.findall(r"flake\.nixosModules\.([A-Za-z0-9_-]+)\s*=", content)
            for mod_name in matches:
                if mod_name in seen_modules:
                    continue
                seen_modules.add(mod_name)
                features.append(
                    FeatureInfo(
                        module_name=mod_name,
                        category=category,
                        file_path=nix_file,
                        description=comment or f"{category}/{nix_file.stem}",
                    )
                )

    return features
