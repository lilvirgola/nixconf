"""Hardened SHA-pinned GitHub Actions workflow generator (`nbox ci`)."""

import os

from nbox.ui import fail, success

CI_BASE_YAML = """\
name: "CI"

on:
  push:
    branches:
      - main
  pull_request:

permissions: {}

jobs:
  check:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout repository
        uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7
        with:
          persist-credentials: false

      - name: Install Nix
        uses: DeterminateSystems/determinate-nix-action@4b040423529d49b1a19ba918742e0aa9aa95031a # v3

      - name: Nix Cache
        uses: DeterminateSystems/magic-nix-cache-action@84c0677f58dcedf3b91f8223ce36a9ea5b3c84b7 # v15

      - name: Run nix flake check
        run: nix flake check
"""

CI_CONTAINER_JOB = """
  container:
    runs-on: ubuntu-latest
    needs: check
    permissions:
      contents: read
    steps:
      - name: Checkout repository
        uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7
        with:
          persist-credentials: false

      - name: Build Containerfile
        run: |
          if [ -f Containerfile ]; then
            docker build -f Containerfile -t app:ci .
          elif [ -f Dockerfile ]; then
            docker build -f Dockerfile -t app:ci .
          else
            echo "No Containerfile or Dockerfile found" >&2
            exit 1
          fi
"""


def render_ci_yaml(with_container: bool = False) -> str:
    """Render a hardened SHA-pinned GitHub Actions workflow for the flake."""
    if with_container:
        return CI_BASE_YAML + CI_CONTAINER_JOB
    return CI_BASE_YAML


def init_ci_workflow(
    flake_dir: str,
    with_container: bool = False,
    force: bool = False,
) -> str:
    """Write .github/workflows/ci.yml into the current repository."""
    workflows_dir = os.path.join(flake_dir, ".github", "workflows")
    target_path = os.path.join(workflows_dir, "ci.yml")

    if os.path.exists(target_path) and not force:
        fail(f"{target_path} already exists. Re-run with --force to overwrite.")

    os.makedirs(workflows_dir, exist_ok=True)
    with open(target_path, "w", encoding="utf-8") as f:
        f.write(render_ci_yaml(with_container=with_container))

    extra = " + container job" if with_container else ""
    success(f"Generated hardened workflow [bold green].github/workflows/ci.yml[/bold green] (SHA-pinned{extra})")
    return target_path
