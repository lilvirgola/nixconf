"""Repository location, cloning, and targeted Git staging."""

import os
import subprocess
import sys
from pathlib import Path

from nixconf_bootstrap.ui import info, success, warn

DEFAULT_REPO_URL = "https://github.com/lilvirgola/nixconf.git"


def is_nixconf_repo(path: Path) -> bool:
    """Return True when path looks like a nixconf flake checkout."""
    return (path / "flake.nix").is_file() and (path / "nixos").is_dir()


def _is_mountpoint(path: Path) -> bool:
    """Check whether path is an active mountpoint."""
    if not path.is_dir():
        return False
    proc = subprocess.run(
        ["mountpoint", "-q", str(path)],
        check=False,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    if proc.returncode == 0:
        return True
    return os.path.ismount(path)


def locate_or_clone_repo(explicit_dir: str | None = None, *, allow_clone: bool = True) -> Path:
    """Locate an existing nixconf checkout or clone it when missing."""
    candidates: list[Path] = []
    if explicit_dir:
        candidates.append(Path(explicit_dir).expanduser())
    env_dir = os.environ.get("NIXCONF_DIR")
    if env_dir:
        candidates.append(Path(env_dir).expanduser())
    candidates.extend([
        Path.cwd(),
        Path.home() / "nixconf",
        Path("/etc/nixos"),
        Path("/mnt/etc/nixos"),
    ])

    for candidate in candidates:
        resolved = candidate.resolve() if candidate.exists() else candidate
        if is_nixconf_repo(resolved):
            return resolved

    if not allow_clone:
        raise FileNotFoundError("Could not locate nixconf repository (expected flake.nix and nixos/).")

    target = Path("/mnt/etc/nixos") if _is_mountpoint(Path("/mnt")) else (Path.home() / "nixconf")
    if explicit_dir:
        target = Path(explicit_dir).expanduser()

    info(f"Repository not found locally. Cloning to {target}...")
    proc = subprocess.run(
        ["git", "clone", DEFAULT_REPO_URL, str(target)],
        check=False,
    )
    if proc.returncode != 0:
        sys.exit(proc.returncode)
    success(f"Cloned repository to {target}")
    return target.resolve()


def list_dirty_files(repo_dir: Path) -> list[str]:
    """Return porcelain status lines for a git repository."""
    if not (repo_dir / ".git").exists():
        return []
    proc = subprocess.run(
        ["git", "-C", str(repo_dir), "status", "--porcelain"],
        check=False,
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        return []
    return [line[3:].strip() for line in proc.stdout.splitlines() if len(line) > 3]


def stage_paths(repo_dir: Path, paths: list[Path]) -> list[str]:
    """Stage only the given paths created/updated by bootstrap without touching other WIP files."""
    if not (repo_dir / ".git").exists():
        return []

    rel_paths: list[str] = []
    repo_resolved = repo_dir.resolve()
    for path in paths:
        if not path.exists():
            continue
        try:
            rel = path.resolve().relative_to(repo_resolved)
        except ValueError:
            continue
        rel_str = rel.as_posix()
        if rel_str not in rel_paths:
            rel_paths.append(rel_str)

    if rel_paths:
        proc = subprocess.run(
            ["git", "-C", str(repo_dir), "add", "--", *rel_paths],
            check=False,
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            warn(f"Could not stage generated files: {proc.stderr.strip()}")
            return []
        success(f"Staged bootstrap-managed files in Git: {', '.join(rel_paths)}")

    dirty = list_dirty_files(repo_dir)
    unrelated = [item for item in dirty if item not in rel_paths]
    if unrelated:
        warn(
            "Repository has unrelated uncommitted changes "
            f"({len(unrelated)} file(s)); leaving them untouched."
        )

    return rel_paths
