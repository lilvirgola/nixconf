"""CLI entrypoint and interactive menu for nbox."""

import argparse
import sys

import questionary
from questionary import Choice
from rich.panel import Panel

from nbox import __version__
from nbox.ci import init_ci_workflow
from nbox.compose import init_compose
from nbox.container import build_oci_image, init_containerfile, run_container
from nbox.doctor import run_doctor
from nbox.export import export_bundle
from nbox.flake import find_flake_dir
from nbox.sandbox import run_sandbox
from nbox.ui import CUSTOM_STYLE, console
from nbox.vm import init_vm_module, run_ephemeral_vm


def _interactive_menu(flake_dir: str) -> None:
    console.print()
    console.print(Panel(
        "[bold cyan]nbox — Flake Workspace Toolkit[/bold cyan]\n"
        f"[dim]Active flake:[/] [white]{flake_dir}[/white]",
        border_style="cyan",
        padding=(0, 2),
    ))

    choices = [
        Choice(title="[container run  ] • Build pure-Nix OCI image & run in Podman", value="container-run"),
        Choice(title="[container build] • Build pure-Nix OCI image & load into Podman", value="container-build"),
        Choice(title="[container init ] • Generate multi-stage Containerfile + .containerignore", value="container-init"),
        Choice(title="[vm run         ] • Boot ephemeral headless NixOS KVM VM", value="vm-run"),
        Choice(title="[vm run --iso   ] • Boot isolated KVM VM (no net, RO /workspace)", value="vm-isolated"),
        Choice(title="[vm init        ] • Generate persistent vm.nix module", value="vm-init"),
        Choice(title="[sandbox        ] • Run isolated devShell in bubblewrap", value="sandbox"),
        Choice(title="[compose        ] • Generate compose.yml with backing services", value="compose"),
        Choice(title="[doctor         ] • Inspect flake health & outputs", value="doctor"),
        Choice(title="[ci             ] • Generate hardened GitHub Actions CI workflow", value="ci"),
        Choice(title="[export         ] • Export self-contained OCI tarball", value="export"),
    ]

    try:
        action = questionary.select(
            "Choose action for current flake:",
            choices=choices,
            style=CUSTOM_STYLE,
            use_indicator=True,
        ).ask()
    except KeyboardInterrupt:
        console.print("\n[red][!] Cancelled.[/red]")
        sys.exit(130)

    if not action:
        return

    if action == "container-run":
        run_container(flake_dir)
    elif action == "container-build":
        build_oci_image(flake_dir)
    elif action == "container-init":
        init_containerfile(flake_dir)
    elif action == "vm-run":
        run_ephemeral_vm(flake_dir)
    elif action == "vm-isolated":
        run_ephemeral_vm(flake_dir, isolated=True)
    elif action == "vm-init":
        init_vm_module(flake_dir)
    elif action == "sandbox":
        run_sandbox(flake_dir)
    elif action == "compose":
        init_compose(flake_dir)
    elif action == "doctor":
        run_doctor(flake_dir)
    elif action == "ci":
        init_ci_workflow(flake_dir)
    elif action == "export":
        export_bundle(flake_dir)


def _strip_leading_dashdash(args: list[str] | None) -> list[str]:
    if args and args[0] == "--":
        return args[1:]
    return args or []


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="nbox",
        description="Flake workspace companion CLI for containers, VMs, sandboxes, Compose, CI, and diagnostics.",
    )
    parser.add_argument("--version", action="version", version=f"nbox {__version__}")
    parser.add_argument("--flake", dest="flake_dir", default=None, help="Path to flake directory (default: current directory)")

    subparsers = parser.add_subparsers(dest="command")

    # container
    p_container = subparsers.add_parser("container", help="Build, run, or scaffold OCI containers from this flake")
    c_sub = p_container.add_subparsers(dest="container_cmd", required=True)

    c_build = c_sub.add_parser("build", help="Build pure-Nix OCI image and load into Podman")
    c_build.add_argument("--target", choices=["devShell", "package"], default="devShell")
    c_build.add_argument("--name", default=None)
    c_build.add_argument("--tag", default="latest")
    c_build.add_argument("--no-load", action="store_true", help="Build tarball without loading into Podman")

    c_run = c_sub.add_parser("run", help="Run the flake OCI container with /workspace mounted")
    c_run.add_argument("--target", choices=["devShell", "package"], default="devShell")
    c_run.add_argument("--name", default=None)
    c_run.add_argument("--tag", default="latest")
    c_run.add_argument("--no-build", action="store_true")
    c_run.add_argument("--ro", action="store_true", help="Mount /workspace read-only")
    c_run.add_argument("--net-none", action="store_true", help="Disable networking and drop capabilities")
    c_run.add_argument("-p", "--port", action="append", default=[], help="Publish port HOST:CONTAINER")
    c_run.add_argument("-e", "--env", action="append", default=[], help="Set environment variable KEY=VAL")
    c_run.add_argument("cmd", nargs=argparse.REMAINDER, help="Optional command to execute (use after --)")

    c_init = c_sub.add_parser("init", help="Generate portable Containerfile/Dockerfile + .containerignore")
    c_init.add_argument("--dockerfile", action="store_true", help="Write Dockerfile instead of Containerfile")
    c_init.add_argument("--force", action="store_true", help="Overwrite existing files")

    # vm
    p_vm = subparsers.add_parser("vm", help="Run ephemeral KVM VMs or scaffold persistent vm.nix")
    v_sub = p_vm.add_subparsers(dest="vm_cmd", required=True)

    v_run = v_sub.add_parser("run", help="Boot an ephemeral headless NixOS KVM VM from this flake")
    v_run.add_argument("--target", choices=["devShell", "package"], default="devShell")
    v_run.add_argument("--ram", type=int, default=2048, help="Memory size in MiB (default: 2048)")
    v_run.add_argument("--cores", type=int, default=2, help="Number of vCPUs (default: 2)")
    v_run.add_argument("-p", "--port", action="append", default=[], help="Forward port HOST:GUEST")
    v_run.add_argument("--isolated", action="store_true", help="Disable network, mount /workspace RO, disable sudo")
    v_run.add_argument("--keep", action="store_true", help="Keep temporary VM disk directory on exit")

    v_init = v_sub.add_parser("init", help="Generate persistent vm.nix module")
    v_init.add_argument("--force", action="store_true", help="Overwrite existing vm.nix")

    # sandbox
    p_sb = subparsers.add_parser("sandbox", help="Run devShell/command inside an isolated sandbox")
    p_sb.add_argument("--backend", choices=["bwrap", "podman"], default="bwrap")
    p_sb.add_argument("--net-none", action="store_true", help="Disable network access")
    p_sb.add_argument("--ro", action="store_true", help="Mount workspace read-only")
    p_sb.add_argument("cmd", nargs=argparse.REMAINDER, help="Command to execute (default: bash)")

    # compose
    p_comp = subparsers.add_parser("compose", help="Generate compose.yml with optional backing dev services")
    p_comp.add_argument("--services", default=None, help="Comma-separated services (postgres,redis,minio,nats,prometheus)")
    p_comp.add_argument("--force", action="store_true", help="Overwrite existing compose.yml")

    # doctor
    p_doc = subparsers.add_parser("doctor", help="Inspect flake health, outputs, lockfile age, and git/direnv setup")
    p_doc.add_argument("--check", action="store_true", help="Also execute 'nix flake check'")

    # ci
    p_ci = subparsers.add_parser("ci", help="Generate hardened SHA-pinned GitHub Actions CI workflow")
    p_ci.add_argument("--container", action="store_true", help="Include Containerfile build job")
    p_ci.add_argument("--force", action="store_true", help="Overwrite existing workflow")

    # export
    p_exp = subparsers.add_parser("export", help="Export self-contained OCI tarball or built package archive")
    p_exp.add_argument("--format", choices=["oci", "package"], default="oci")
    p_exp.add_argument("--target", choices=["devShell", "package"], default="devShell")
    p_exp.add_argument("--name", default=None)
    p_exp.add_argument("--tag", default="latest")
    p_exp.add_argument("-o", "--out", default=None, help="Output tarball path")

    return parser


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)

    flake_dir = find_flake_dir(args.flake_dir)

    if not args.command:
        if sys.stdin.isatty():
            _interactive_menu(flake_dir)
            return
        parser.print_help()
        return

    if args.command == "container":
        if args.container_cmd == "build":
            build_oci_image(
                flake_dir,
                target=args.target,
                name=args.name,
                tag=args.tag,
                load=not args.no_load,
            )
        elif args.container_cmd == "run":
            run_container(
                flake_dir,
                target=args.target,
                name=args.name,
                tag=args.tag,
                build=not args.no_build,
                readonly=args.ro,
                net_none=args.net_none,
                ports=args.port,
                envs=args.env,
                extra_cmd=_strip_leading_dashdash(args.cmd),
            )
        elif args.container_cmd == "init":
            init_containerfile(flake_dir, use_dockerfile=args.dockerfile, force=args.force)
    elif args.command == "vm":
        if args.vm_cmd == "run":
            run_ephemeral_vm(
                flake_dir,
                target=args.target,
                memory_mb=args.ram,
                cores=args.cores,
                ports=args.port,
                isolated=args.isolated,
                keep=args.keep,
            )
        elif args.vm_cmd == "init":
            init_vm_module(flake_dir, force=args.force)
    elif args.command == "sandbox":
        run_sandbox(
            flake_dir,
            backend=args.backend,
            net_none=args.net_none,
            readonly=args.ro,
            cmd=_strip_leading_dashdash(args.cmd),
        )
    elif args.command == "compose":
        svcs = [s.strip() for s in args.services.split(",") if s.strip()] if args.services is not None else None
        init_compose(flake_dir, services=svcs, force=args.force)
    elif args.command == "doctor":
        run_doctor(flake_dir, run_check=args.check)
    elif args.command == "ci":
        init_ci_workflow(flake_dir, with_container=args.container, force=args.force)
    elif args.command == "export":
        export_bundle(
            flake_dir,
            fmt=args.format,
            target=args.target,
            name=args.name,
            tag=args.tag,
            out_path=args.out,
        )
