"""Unit tests for nixconf_bootstrap."""

import json
import subprocess
from pathlib import Path

from nixconf_bootstrap.cli import build_parser, normalize_argv
from nixconf_bootstrap.features import discover_features
from nixconf_bootstrap.hardware import wrap_hardware_config
from nixconf_bootstrap.hosts import (
    discover_hosts,
    group_hosts_by_category,
    host_module_prefix,
)
from nixconf_bootstrap.repo import stage_paths
from nixconf_bootstrap.scaffold import scaffold_host
from nixconf_bootstrap.system import build_apply_command, detect_active_specialisation


def test_discover_hosts_metadata_and_fallbacks(tmp_path: Path) -> None:
    hosts_dir = tmp_path / "nixos" / "hosts"

    # Host with host.json and hardware.nix (+ optional _disko.nix)
    laptop_dir = hosts_dir / "laptop"
    laptop_dir.mkdir(parents=True)
    (laptop_dir / "default.nix").write_text("{ flake.nixosConfigurations.laptop = {}; }\n", encoding="utf-8")
    (laptop_dir / "configuration.nix").write_text(
        "{\n  imports = [ self.nixosModules.laptopHardware self.nixosModules.core self.nixosModules.eac ];\n"
        '  nixpkgs.hostPlatform = "x86_64-linux";\n}\n',
        encoding="utf-8",
    )
    (laptop_dir / "hardware.nix").write_text("{}\n", encoding="utf-8")
    (laptop_dir / "_disko.nix").write_text('{\n  disko.devices.disk.main.device = "/dev/nvme0n1";\n}\n', encoding="utf-8")
    (laptop_dir / "host.json").write_text(
        json.dumps({
            "name": "laptop",
            "category": "Workstations",
            "description": "Primary laptop",
            "arch": "x86_64-linux",
            "installable": True,
            "summary": ["MangoWM + EAC"],
        }),
        encoding="utf-8",
    )

    # Disko-native host without host.json (tests fallback parsing + non-host *Hardware module)
    srv_dir = hosts_dir / "server"
    srv_dir.mkdir(parents=True)
    (srv_dir / "default.nix").write_text("{}\n", encoding="utf-8")
    (srv_dir / "configuration.nix").write_text(
        "{\n  imports = [ inputs.disko.nixosModules.disko ./_disko.nix self.nixosModules.core self.nixosModules.gamingHardware ];\n"
        '  nixpkgs.hostPlatform = "x86_64-linux";\n}\n',
        encoding="utf-8",
    )
    (srv_dir / "_disko.nix").write_text('{\n  disko.devices.disk.main.device = "/dev/sda";\n}\n', encoding="utf-8")

    # Non-installable image host
    iso_dir = hosts_dir / "iso"
    iso_dir.mkdir(parents=True)
    (iso_dir / "default.nix").write_text("{}\n", encoding="utf-8")
    (iso_dir / "configuration.nix").write_text("{ imports = [ self.nixosModules.core ]; }\n", encoding="utf-8")

    hosts = {h.name: h for h in discover_hosts(tmp_path)}
    assert set(hosts) == {"iso", "laptop", "server"}

    laptop = hosts["laptop"]
    assert laptop.category == "Workstations"
    assert laptop.disko_native is False
    assert laptop.needs_hardware_scan is True
    assert laptop.disko_device == "/dev/nvme0n1"
    assert laptop.summary == ["MangoWM + EAC"]
    assert "eac" in laptop.modules

    server = hosts["server"]
    assert server.category == "Servers & SBC"
    assert server.disko_native is True
    assert server.needs_hardware_scan is False
    assert server.disko_device == "/dev/sda"

    assert hosts["iso"].installable is False
    grouped = dict(group_hosts_by_category(list(hosts.values())))
    assert "Workstations" in grouped
    assert "Servers & SBC" in grouped
    assert "Images" in grouped


def test_discover_features(tmp_path: Path) -> None:
    feat_root = tmp_path / "nixos" / "features"
    (feat_root / "core").mkdir(parents=True)
    (feat_root / "apps").mkdir(parents=True)

    (feat_root / "core" / "base.nix").write_text(
        "# Core headless configuration\n{ flake.nixosModules.core = {}; }\n",
        encoding="utf-8",
    )
    (feat_root / "core" / "_private.nix").write_text(
        "{ flake.nixosModules.hidden = {}; }\n",
        encoding="utf-8",
    )
    (feat_root / "apps" / "eac.nix").write_text(
        "{ flake.nixosModules.eac = {}; }\n",
        encoding="utf-8",
    )

    features = discover_features(tmp_path)
    names = [f.module_name for f in features]
    assert names == ["core", "eac"]
    assert features[0].description == "Core headless configuration"


def test_detect_active_specialisation(tmp_path: Path) -> None:
    cmdline = tmp_path / "cmdline"
    cmdline.write_text("BOOT_IMAGE=/bzImage lockdown=integrity iommu.passthrough=0\n", encoding="utf-8")
    assert detect_active_specialisation(["core", "eac"], cmdline_path=cmdline) == "eac"
    assert detect_active_specialisation(["core"], cmdline_path=cmdline) is None

    cmdline.write_text("init=/nix/store/foo/init quiet\n", encoding="utf-8")
    assert detect_active_specialisation(["core", "eac"], cmdline_path=cmdline) is None


def test_stage_paths_leaves_unrelated_files_unstaged(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=tmp_path, check=True)
    subprocess.run(["git", "config", "user.name", "Test User"], cwd=tmp_path, check=True)

    tracked = tmp_path / "unrelated.txt"
    tracked.write_text("v1\n", encoding="utf-8")
    subprocess.run(["git", "add", "unrelated.txt"], cwd=tmp_path, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=tmp_path, check=True)

    # Modify unrelated tracked file + create an unrelated untracked file
    tracked.write_text("v2\n", encoding="utf-8")
    (tmp_path / "wip.txt").write_text("do not stage\n", encoding="utf-8")

    # Create bootstrap-managed file and stage only it
    hw_file = tmp_path / "nixos" / "hosts" / "laptop" / "hardware.nix"
    hw_file.parent.mkdir(parents=True)
    hw_file.write_text("{}\n", encoding="utf-8")

    staged = stage_paths(tmp_path, [hw_file])
    assert staged == ["nixos/hosts/laptop/hardware.nix"]

    status = subprocess.run(
        ["git", "status", "--porcelain"],
        cwd=tmp_path,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.splitlines()

    assert "A  nixos/hosts/laptop/hardware.nix" in status
    assert " M unrelated.txt" in status
    assert "?? wip.txt" in status


def test_scaffold_host_and_discovery(tmp_path: Path) -> None:
    written = scaffold_host(
        tmp_path,
        {
            "name": "workstation-mini",
            "category": "Workstations",
            "description": "Compact workstation",
            "arch": "x86_64-linux",
            "bootloader": "systemd-boot",
            "disko_layout": "luks-btrfs",
            "device": "/dev/nvme1n1",
            "modules": ["core", "desktop", "mangowm"],
        },
    )
    assert len(written) == 4

    hosts = {h.name: h for h in discover_hosts(tmp_path)}
    assert "workstation-mini" in hosts
    host = hosts["workstation-mini"]
    assert host.disko_native is True
    assert host.disko_device == "/dev/nvme1n1"
    assert host.modules == ["core", "desktop", "mangowm"]


def test_hardware_wrapper_and_apply_commands() -> None:
    assert host_module_prefix("vm-minimal") == "vmMinimal"
    wrapped = wrap_hardware_config("laptop", "{ ... }: { }")
    assert "flake.nixosModules.laptopHardware =" in wrapped

    repo = Path("/home/virgola/nixconf")
    assert build_apply_command(repo, "server", is_live=True) == [
        "sudo",
        "nixos-install",
        "--flake",
        "/home/virgola/nixconf#server",
    ]
    assert build_apply_command(repo, "laptop", is_live=False, specialisation="eac") == [
        "sudo",
        "nixos-rebuild",
        "switch",
        "--flake",
        "/home/virgola/nixconf#laptop",
        "--specialisation",
        "eac",
    ]


def test_cli_host_flag_does_not_default_to_interactive() -> None:
    parser = build_parser()
    args = parser.parse_args(normalize_argv(["--host", "laptop", "--dry-run"]))
    assert args.command == "install"
    assert args.host_flag == "laptop"
    assert args.dry_run is True

    default_args = parser.parse_args(normalize_argv([]))
    assert default_args.command == "install"
    assert default_args.host_flag is None
