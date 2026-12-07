"""Interactive scaffolder for creating new NixOS host directories."""

import json
import re
import subprocess
import sys
from pathlib import Path

import questionary
from questionary import Choice, Separator

from nixconf_bootstrap.disko import list_disk_choices
from nixconf_bootstrap.features import discover_features
from nixconf_bootstrap.hardware import wrap_hardware_config
from nixconf_bootstrap.hosts import host_module_prefix
from nixconf_bootstrap.repo import stage_paths
from nixconf_bootstrap.ui import (
    CATEGORY_ORDER,
    CUSTOM_STYLE,
    console,
    error,
    info,
    success,
    warn,
)


def validate_host_name(name: str, hosts_dir: Path) -> str | bool:
    """Validate hostname format and uniqueness under nixos/hosts/."""
    cleaned = name.strip()
    if not cleaned:
        return "Host name cannot be empty."
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", cleaned):
        return "Use lowercase letters, digits, and hyphens only."
    if (hosts_dir / cleaned).exists():
        return f"Host '{cleaned}' already exists."
    return True


def render_default_nix(host_name: str) -> str:
    """Render flake.nixosConfigurations.<host> default.nix."""
    prefix = host_module_prefix(host_name)
    return (
        "{\n"
        "  self,\n"
        "  inputs,\n"
        "  ...\n"
        "}: {\n"
        f"  flake.nixosConfigurations.{host_name} = inputs.nixpkgs.lib.nixosSystem {{\n"
        "    modules = [\n"
        f"      self.nixosModules.{prefix}Configuration\n"
        "    ];\n"
        "  };\n"
        "}\n"
    )


def render_disko_nix(host_name: str, layout: str, device: str) -> str:
    """Render a declarative _disko.nix layout for btrfs, luks-btrfs, or ext4."""
    if layout == "luks-btrfs":
        content_block = (
            '          luks = {\n'
            '            size = "100%";\n'
            "            content = {\n"
            '              type = "luks";\n'
            '              name = "cryptroot";\n'
            "              settings.allowDiscards = true;\n"
            "              content = {\n"
            '                type = "btrfs";\n'
            '                extraArgs = ["-f"];\n'
            "                subvolumes = {\n"
            '                  "/root" = {\n'
            '                    mountpoint = "/";\n'
            '                    mountOptions = ["compress=zstd:1" "noatime"];\n'
            "                  };\n"
            '                  "/home" = {\n'
            '                    mountpoint = "/home";\n'
            '                    mountOptions = ["compress=zstd:1" "noatime"];\n'
            "                  };\n"
            '                  "/nix" = {\n'
            '                    mountpoint = "/nix";\n'
            '                    mountOptions = ["compress=zstd:1" "noatime"];\n'
            "                  };\n"
            '                  "/log" = {\n'
            '                    mountpoint = "/var/log";\n'
            '                    mountOptions = ["compress=zstd:1" "noatime"];\n'
            "                  };\n"
            "                };\n"
            "              };\n"
            "            };\n"
            "          };"
        )
    elif layout == "ext4":
        content_block = (
            '          root = {\n'
            '            size = "100%";\n'
            "            content = {\n"
            '              type = "filesystem";\n'
            '              format = "ext4";\n'
            '              mountpoint = "/";\n'
            "            };\n"
            "          };"
        )
    else:
        content_block = (
            '          root = {\n'
            '            size = "100%";\n'
            "            content = {\n"
            '              type = "btrfs";\n'
            '              extraArgs = ["-f"];\n'
            "              subvolumes = {\n"
            '                "/root" = {\n'
            '                  mountpoint = "/";\n'
            '                  mountOptions = ["compress=zstd:1" "noatime"];\n'
            "                };\n"
            '                "/home" = {\n'
            '                  mountpoint = "/home";\n'
            '                  mountOptions = ["compress=zstd:1" "noatime"];\n'
            "                };\n"
            '                "/nix" = {\n'
            '                  mountpoint = "/nix";\n'
            '                  mountOptions = ["compress=zstd:1" "noatime"];\n'
            "                };\n"
            '                "/log" = {\n'
            '                  mountpoint = "/var/log";\n'
            '                  mountOptions = ["compress=zstd:1" "noatime"];\n'
            "                };\n"
            "              };\n"
            "            };\n"
            "          };"
        )

    return (
        f"# Declarative {layout} disk layout for '{host_name}' via disko\n"
        "{\n"
        "  disko.devices = {\n"
        "    disk.main = {\n"
        '      type = "disk";\n'
        f'      device = "{device}";\n'
        "      content = {\n"
        '        type = "gpt";\n'
        "        partitions = {\n"
        "          ESP = {\n"
        '            size = "1G";\n'
        '            type = "EF00";\n'
        "            content = {\n"
        '              type = "filesystem";\n'
        '              format = "vfat";\n'
        '              mountpoint = "/boot";\n'
        '              mountOptions = ["fmask=0077" "dmask=0077"];\n'
        "            };\n"
        "          };\n"
        f"{content_block}\n"
        "        };\n"
        "      };\n"
        "    };\n"
        "  };\n"
        "}\n"
    )


def render_configuration_nix(
    host_name: str,
    *,
    arch: str,
    bootloader: str,
    disko_layout: str | None,
    modules: list[str],
) -> str:
    """Render host configuration.nix importing selected features and storage modules."""
    prefix = host_module_prefix(host_name)
    uses_inputs = disko_layout is not None
    uses_pkgs = bootloader == "systemd-boot" or "desktop" in modules

    imports: list[str] = ['      (modulesPath + "/installer/scan/not-detected.nix")']
    if disko_layout is not None:
        imports.append("      inputs.disko.nixosModules.disko")
        imports.append("      ./_disko.nix")
    else:
        imports.append(f"      self.nixosModules.{prefix}Hardware")

    for mod in modules:
        imports.append(f"      self.nixosModules.{mod}")

    if bootloader == "grub":
        boot_block = (
            "    boot.loader.grub = {\n"
            "      enable = true;\n"
            '      device = "nodev";\n'
            "      efiSupport = true;\n"
            "      configurationLimit = 10;\n"
            "    };\n"
            "    boot.loader.efi.canTouchEfiVariables = true;"
        )
    else:
        boot_block = (
            "    boot.loader.systemd-boot.enable = true;\n"
            "    boot.loader.systemd-boot.configurationLimit = 10;\n"
            "    boot.loader.efi.canTouchEfiVariables = true;"
        )

    outer_args = ["  self,"]
    if uses_inputs:
        outer_args.append("  inputs,")
    outer_args.append("  ...,")

    inner_args = []
    if uses_pkgs:
        inner_args.append("    pkgs,")
    inner_args.extend(["    lib,", "    modulesPath,", "    ...", "  }:"])

    extra_disko_modules = (
        '    boot.initrd.availableKernelModules = ["nvme" "xhci_pci" "ahci" "usbhid" "sd_mod"];\n'
        if disko_layout is not None
        else ""
    )

    kernel_block = "    boot.kernelPackages = pkgs.linuxPackages_latest;\n\n" if uses_pkgs else ""

    return (
        "{\n"
        + "\n".join(outer_args)
        + "\n}: {\n"
        + f"  flake.nixosModules.{prefix}Configuration = {{\n"
        + "\n".join(inner_args)
        + " {\n"
        + "    imports = [\n"
        + "\n".join(imports)
        + "\n    ];\n\n"
        + f'    nixpkgs.hostPlatform = lib.mkDefault "{arch}";\n'
        + f'    networking.hostName = "{host_name}";\n\n'
        + extra_disko_modules
        + f"{boot_block}\n\n"
        + kernel_block
        + "    hardware.enableRedistributableFirmware = true;\n"
        + "  };\n"
        + "}\n"
    )


def render_host_json(
    host_name: str,
    *,
    category: str,
    description: str,
    arch: str,
    modules: list[str],
) -> str:
    """Render host.json metadata for instant discovery in bootstrap."""
    payload = {
        "name": host_name,
        "category": category,
        "description": description,
        "arch": arch,
        "installable": True,
        "summary": [f"Enabled modules: {', '.join(modules)}"] if modules else [],
    }
    return json.dumps(payload, indent=2) + "\n"


def scaffold_host(repo_dir: Path, spec: dict[str, object]) -> list[Path]:
    """Create files for a new NixOS host and return the list of written Paths."""
    host_name = str(spec["name"])
    host_dir = repo_dir / "nixos" / "hosts" / host_name
    host_dir.mkdir(parents=True, exist_ok=True)

    arch = str(spec.get("arch", "x86_64-linux"))
    category = str(spec.get("category", "Other"))
    description = str(spec.get("description", f"NixOS host {host_name}"))
    bootloader = str(spec.get("bootloader", "systemd-boot"))
    disko_layout = spec.get("disko_layout")
    device = str(spec.get("device", "/dev/nvme0n1"))
    modules = [str(m) for m in spec.get("modules", ["core"])]  # type: ignore[union-attr]

    written: list[Path] = []

    default_path = host_dir / "default.nix"
    default_path.write_text(render_default_nix(host_name), encoding="utf-8")
    written.append(default_path)

    config_path = host_dir / "configuration.nix"
    config_path.write_text(
        render_configuration_nix(
            host_name,
            arch=arch,
            bootloader=bootloader,
            disko_layout=str(disko_layout) if disko_layout else None,
            modules=modules,
        ),
        encoding="utf-8",
    )
    written.append(config_path)

    if disko_layout:
        disko_path = host_dir / "_disko.nix"
        disko_path.write_text(
            render_disko_nix(host_name, str(disko_layout), device),
            encoding="utf-8",
        )
        written.append(disko_path)
    else:
        placeholder_hw = (
            "{\n"
            "  lib,\n"
            "  modulesPath,\n"
            "  ...\n"
            "}: {\n"
            '  imports = [(modulesPath + "/installer/scan/not-detected.nix")];\n'
            '  fileSystems."/" = {\n'
            '    device = "/dev/disk/by-label/nixos";\n'
            '    fsType = "ext4";\n'
            "  };\n"
            '  fileSystems."/boot" = {\n'
            '    device = "/dev/disk/by-label/BOOT";\n'
            '    fsType = "vfat";\n'
            "  };\n"
            "  swapDevices = [];\n"
            f'  nixpkgs.hostPlatform = lib.mkDefault "{arch}";\n'
            "}\n"
        )
        hw_path = host_dir / "hardware.nix"
        hw_path.write_text(wrap_hardware_config(host_name, placeholder_hw), encoding="utf-8")
        written.append(hw_path)

    meta_path = host_dir / "host.json"
    meta_path.write_text(
        render_host_json(
            host_name,
            category=category,
            description=description,
            arch=arch,
            modules=modules,
        ),
        encoding="utf-8",
    )
    written.append(meta_path)
    return written


def interactive_new_host(repo_dir: Path, initial_name: str | None = None) -> list[Path]:
    """Run an interactive wizard to scaffold a new host and stage generated files."""
    hosts_dir = repo_dir / "nixos" / "hosts"

    try:
        if initial_name:
            check = validate_host_name(initial_name, hosts_dir)
            if check is not True:
                error(str(check))
                sys.exit(1)
            host_name = initial_name.strip()
        else:
            raw_name = questionary.text(
                "New host name:",
                validate=lambda v: validate_host_name(v, hosts_dir),
                style=CUSTOM_STYLE,
            ).ask()
            if not raw_name:
                sys.exit(0)
            host_name = raw_name.strip()

        category = questionary.select(
            "Host category:",
            choices=[c for c in CATEGORY_ORDER if c != "Images"],
            style=CUSTOM_STYLE,
        ).ask()
        if not category:
            sys.exit(0)

        description = questionary.text(
            "Short host description:",
            default=f"{host_name} ({category})",
            style=CUSTOM_STYLE,
        ).ask()
        if description is None:
            sys.exit(0)

        arch = questionary.select(
            "Target architecture:",
            choices=["x86_64-linux", "aarch64-linux"],
            default="x86_64-linux",
            style=CUSTOM_STYLE,
        ).ask()
        if not arch:
            sys.exit(0)

        bootloader = questionary.select(
            "Bootloader:",
            choices=[
                Choice("systemd-boot (UEFI)", value="systemd-boot"),
                Choice("GRUB (EFI / BIOS)", value="grub"),
            ],
            style=CUSTOM_STYLE,
        ).ask()
        if not bootloader:
            sys.exit(0)

        storage = questionary.select(
            "Storage provisioning strategy:",
            choices=[
                Choice("disko Btrfs subvolumes (recommended for fresh UEFI hosts)", value="btrfs"),
                Choice("disko LUKS + Btrfs subvolumes", value="luks-btrfs"),
                Choice("disko ext4 single root partition", value="ext4"),
                Choice("hardware.nix (scan later with nixos-generate-config)", value="hardware"),
            ],
            style=CUSTOM_STYLE,
        ).ask()
        if not storage:
            sys.exit(0)

        disko_layout = None if storage == "hardware" else storage
        device = "/dev/nvme0n1"
        if disko_layout is not None:
            disks = list_disk_choices()
            disk_choices = [Choice(label, value=dev) for dev, label in disks]
            disk_choices.append(Choice("Enter custom device path manually...", value="__custom__"))
            picked_dev = questionary.select(
                "Target block device for _disko.nix:",
                choices=disk_choices,
                style=CUSTOM_STYLE,
            ).ask()
            if not picked_dev:
                sys.exit(0)
            if picked_dev == "__custom__":
                custom_dev = questionary.text(
                    "Block device path (e.g. /dev/nvme0n1, /dev/vda):",
                    default="/dev/nvme0n1",
                    style=CUSTOM_STYLE,
                ).ask()
                if not custom_dev:
                    sys.exit(0)
                device = custom_dev.strip()
            else:
                device = picked_dev

        discovered_features = discover_features(repo_dir)
        feature_choices: list[Choice | Separator] = []
        last_cat = None
        for feat in discovered_features:
            if feat.category != last_cat:
                feature_choices.append(Separator(f"── {feat.category} ──"))
                last_cat = feat.category
            checked = feat.module_name in {"core", "homeManagerCore"}
            feature_choices.append(
                Choice(
                    title=f"{feat.module_name} ({feat.description})",
                    value=feat.module_name,
                    checked=checked,
                )
            )

        selected_modules = questionary.checkbox(
            "Select NixOS feature modules to import:",
            choices=feature_choices,
            style=CUSTOM_STYLE,
        ).ask()
        if selected_modules is None:
            sys.exit(0)
    except KeyboardInterrupt:
        console.print("\n[red][!] Cancelled.[/red]")
        sys.exit(130)

    if "core" not in selected_modules:
        selected_modules = ["core", *selected_modules]

    written = scaffold_host(
        repo_dir,
        {
            "name": host_name,
            "category": category,
            "description": description.strip(),
            "arch": arch,
            "bootloader": bootloader,
            "disko_layout": disko_layout,
            "device": device,
            "modules": selected_modules,
        },
    )

    subprocess.run(
        ["nix", "fmt", *[str(p) for p in written if p.suffix == ".nix"]],
        cwd=str(repo_dir),
        check=False,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    stage_paths(repo_dir, written)

    success(f"Scaffolded new host at nixos/hosts/{host_name}/")
    info("Next steps:")
    console.print(f"  1. Review [bold]nixos/hosts/{host_name}/configuration.nix[/bold]")
    console.print(
        f"  2. Evaluate: [bold]nix eval .#nixosConfigurations.{host_name}.config.system.build.toplevel.drvPath[/bold]"
    )
    console.print(f"  3. Add [bold]{host_name}[/bold] to [bold].github/workflows/check.yml[/bold]")
    if disko_layout:
        console.print(
            f"  4. Provision: [bold]bootstrap install --host {host_name} --disko[/bold]"
        )
    else:
        warn("Remember to generate hardware.nix on the target machine with bootstrap install.")
    return written
