"""Container workflows: pure-Nix OCI image builds, Podman runs, and Containerfile generation."""

import os
import shutil
import subprocess
import tempfile

from nbox.flake import StackInfo, current_system, detect_stack, sanitize_name
from nbox.ui import fail, get_nix_dir, info, success, warn

CONTAINERIGNORE_TEMPLATE = """\
.git/
.direnv/
result
result-*
.venv/
__pycache__/
target/
node_modules/
dist/
*.qcow2
"""


def render_containerfile(stack: StackInfo) -> str:
    """Render a multi-stage Containerfile tailored to the detected project stack."""
    if stack.kind == "go":
        return """\
# syntax=docker/dockerfile:1
FROM golang:1.24-alpine AS builder
WORKDIR /src
COPY go.mod go.sum* ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /out/app ./...

FROM gcr.io/distroless/static-debian12:nonroot
WORKDIR /app
COPY --from=builder /out/app /app/app
USER nonroot:nonroot
EXPOSE 8080
ENTRYPOINT ["/app/app"]
"""
    if stack.kind == "rust":
        return """\
# syntax=docker/dockerfile:1
FROM rust:1.85-alpine AS builder
RUN apk add --no-cache musl-dev
WORKDIR /src
COPY Cargo.toml Cargo.lock* ./
COPY src ./src
RUN cargo build --release --locked 2>/dev/null || cargo build --release

FROM gcr.io/distroless/static-debian12:nonroot
WORKDIR /app
COPY --from=builder /src/target/release/* /app/
USER nonroot:nonroot
EXPOSE 8080
"""
    if stack.kind == "python-uv":
        return """\
# syntax=docker/dockerfile:1
FROM ghcr.io/astral-sh/uv:python3.13-bookworm-slim AS builder
WORKDIR /app
COPY pyproject.toml uv.lock* ./
RUN uv sync --frozen --no-install-project --no-dev 2>/dev/null || uv sync --no-install-project --no-dev
COPY . .
RUN uv sync --frozen --no-dev 2>/dev/null || uv sync --no-dev

FROM python:3.13-slim-bookworm
WORKDIR /app
RUN useradd --create-home --uid 10001 appuser
COPY --from=builder /app /app
ENV PATH="/app/.venv/bin:$PATH"
USER appuser
EXPOSE 8000
CMD ["python", "main.py"]
"""
    if stack.kind == "node":
        return """\
# syntax=docker/dockerfile:1
FROM node:22-alpine AS builder
WORKDIR /app
COPY package.json pnpm-lock.yaml* package-lock.json* ./
RUN corepack enable && (pnpm install --frozen-lockfile || npm ci || npm install)
COPY . .
RUN npm run build --if-present

FROM node:22-alpine
WORKDIR /app
COPY --from=builder /app ./
USER node
EXPOSE 3000
CMD ["node", "dist/index.js"]
"""
    return """\
# syntax=docker/dockerfile:1
FROM nixos/nix:latest AS builder
WORKDIR /src
RUN printf "experimental-features = nix-command flakes\\n" >> /etc/nix/nix.conf
COPY . .
RUN nix build .#default --out-link /tmp/out

FROM alpine:3.21
WORKDIR /app
COPY --from=builder /tmp/out/ /app/
CMD ["/bin/sh"]
"""


def _detect_runtime() -> str:
    for candidate in ("podman", "docker"):
        if shutil.which(candidate):
            return candidate
    fail("Neither 'podman' nor 'docker' was found on PATH.")
    return "podman"


def build_oci_image(
    flake_dir: str,
    target: str = "devShell",
    name: str | None = None,
    tag: str = "latest",
    load: bool = True,
) -> tuple[str, str]:
    """Build a pure-Nix layered OCI tarball via nix/_oci.nix and optionally load it."""
    oci_nix = os.path.join(get_nix_dir(), "_oci.nix")
    image_name = sanitize_name(name or os.path.basename(os.path.abspath(flake_dir)))
    system = current_system()

    info(f"Building pure-Nix OCI image [cyan]{image_name}:{tag}[/cyan] (target={target})...")
    with tempfile.TemporaryDirectory(prefix="nbox-oci-") as tmpdir:
        out_link = os.path.join(tmpdir, "oci.tar.gz")
        cmd = [
            "nix",
            "build",
            "--impure",
            "--file",
            oci_nix,
            "--argstr",
            "flakeDir",
            flake_dir,
            "--argstr",
            "system",
            system,
            "--argstr",
            "target",
            target,
            "--argstr",
            "name",
            image_name,
            "--argstr",
            "tag",
            tag,
            "--out-link",
            out_link,
        ]
        proc = subprocess.run(cmd, check=False)
        if proc.returncode != 0:
            fail("Failed to build OCI image from flake.", proc.returncode)

        store_tarball = os.path.realpath(out_link)
        success(f"Built OCI tarball: [dim]{store_tarball}[/dim]")

        if load:
            runtime = _detect_runtime()
            info(f"Loading image into {runtime}...")
            load_proc = subprocess.run([runtime, "load", "-i", store_tarball], check=False)
            if load_proc.returncode != 0:
                fail(f"{runtime} load failed.", load_proc.returncode)
            success(f"Image ready: [bold green]{image_name}:{tag}[/bold green]")

        return f"{image_name}:{tag}", store_tarball


def run_container(
    flake_dir: str,
    target: str = "devShell",
    name: str | None = None,
    tag: str = "latest",
    build: bool = True,
    readonly: bool = False,
    net_none: bool = False,
    ports: list[str] | None = None,
    envs: list[str] | None = None,
    extra_cmd: list[str] | None = None,
) -> None:
    """Run the flake OCI image in rootless Podman/Docker with workspace mounted."""
    image_name = sanitize_name(name or os.path.basename(os.path.abspath(flake_dir)))
    image_ref = f"{image_name}:{tag}"

    if build:
        build_oci_image(flake_dir, target=target, name=image_name, tag=tag, load=True)

    runtime = _detect_runtime()
    mount_opts = "ro" if readonly else "rw"
    cmd = [
        runtime,
        "run",
        "--rm",
        "-it",
        "-v",
        f"{flake_dir}:/workspace:{mount_opts}",
        "-w",
        "/workspace",
    ]
    if net_none:
        cmd.extend(["--network=none", "--cap-drop=ALL", "--security-opt=no-new-privileges"])
    for port in ports or []:
        cmd.extend(["-p", port])
    for env in envs or []:
        cmd.extend(["-e", env])
    cmd.append(image_ref)
    if extra_cmd:
        cmd.extend(extra_cmd)

    info(f"Running {runtime} container [cyan]{image_ref}[/cyan]...")
    proc = subprocess.run(cmd, check=False)
    if proc.returncode != 0:
        raise SystemExit(proc.returncode)


def init_containerfile(
    flake_dir: str,
    use_dockerfile: bool = False,
    force: bool = False,
) -> tuple[str, str]:
    """Generate Containerfile/Dockerfile and .containerignore from detected stack."""
    stack = detect_stack(flake_dir)
    filename = "Dockerfile" if use_dockerfile else "Containerfile"
    target_path = os.path.join(flake_dir, filename)
    ignore_path = os.path.join(flake_dir, ".containerignore")

    if os.path.exists(target_path) and not force:
        fail(f"{filename} already exists in {flake_dir}. Re-run with --force to overwrite.")

    with open(target_path, "w", encoding="utf-8") as f:
        f.write(render_containerfile(stack))

    if not os.path.exists(ignore_path) or force:
        with open(ignore_path, "w", encoding="utf-8") as f:
            f.write(CONTAINERIGNORE_TEMPLATE)
    else:
        warn("Keeping existing .containerignore (pass --force to overwrite).")

    success(f"Generated [bold green]{filename}[/bold green] (detected stack: [cyan]{stack.kind}[/cyan])")
    return target_path, ignore_path
