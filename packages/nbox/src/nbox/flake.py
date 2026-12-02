"""Flake discovery, metadata inspection, and stack detection."""

import json
import os
import platform
import re
import subprocess
from dataclasses import dataclass

from nbox.ui import fail


@dataclass(frozen=True)
class StackInfo:
    kind: str
    name: str
    default_port: int | None
    entrypoint: str


def find_flake_dir(start_dir: str | None = None) -> str:
    target = os.path.abspath(start_dir or os.getcwd())
    if os.path.isfile(os.path.join(target, "flake.nix")):
        return target
    fail(
        f"No flake.nix found in '{target}'.\n"
        "Run 'ninit' to initialize a flake project or pass '--flake <dir>'."
    )
    return target


def current_system() -> str:
    machine = platform.machine().lower()
    sys_name = platform.system().lower()
    arch_map = {
        "x86_64": "x86_64",
        "amd64": "x86_64",
        "aarch64": "aarch64",
        "arm64": "aarch64",
    }
    os_map = {
        "linux": "linux",
        "darwin": "darwin",
    }
    arch = arch_map.get(machine, machine)
    os_part = os_map.get(sys_name, sys_name)
    return f"{arch}-{os_part}"


def sanitize_name(raw: str) -> str:
    cleaned = re.sub(r"[^a-z0-9._-]+", "-", raw.lower()).strip(".-_")
    return cleaned or "nbox-app"


def get_flake_metadata(flake_dir: str) -> dict | None:
    proc = subprocess.run(
        ["nix", "flake", "metadata", "--json", "--no-write-lock-file", flake_dir],
        check=False,
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        return None
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError:
        return None


def get_flake_outputs(flake_dir: str) -> dict | None:
    proc = subprocess.run(
        ["nix", "flake", "show", "--json", "--no-write-lock-file", flake_dir],
        check=False,
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        return None
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError:
        return None


def detect_stack(flake_dir: str) -> StackInfo:
    name = sanitize_name(os.path.basename(os.path.abspath(flake_dir)))

    if os.path.isfile(os.path.join(flake_dir, "go.mod")):
        return StackInfo(kind="go", name=name, default_port=8080, entrypoint="./app")

    if os.path.isfile(os.path.join(flake_dir, "Cargo.toml")):
        return StackInfo(kind="rust", name=name, default_port=8080, entrypoint="./app")

    if os.path.isfile(os.path.join(flake_dir, "pyproject.toml")):
        return StackInfo(kind="python-uv", name=name, default_port=8000, entrypoint="uv run python main.py")

    if os.path.isfile(os.path.join(flake_dir, "package.json")):
        return StackInfo(kind="node", name=name, default_port=3000, entrypoint="node dist/index.js")

    if os.path.isfile(os.path.join(flake_dir, "CMakeLists.txt")) or os.path.isfile(
        os.path.join(flake_dir, "Makefile")
    ):
        return StackInfo(kind="c-cpp", name=name, default_port=8080, entrypoint="./app")

    return StackInfo(kind="nix", name=name, default_port=8080, entrypoint="/bin/app")
