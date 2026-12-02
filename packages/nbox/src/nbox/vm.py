"""VM workflows: ephemeral headless KVM VMs and persistent vm.nix scaffolding."""

import json
import os
import re
import shutil
import subprocess
import tempfile

from nbox.flake import current_system, detect_stack
from nbox.ui import fail, get_nix_dir, info, success

VM_MODULE_TEMPLATE = """\
# Persistent NixOS VM configuration for this flake.
# Wire into flake.nix as:
#   nixosConfigurations.vm = nixpkgs.lib.nixosSystem {{
#     system = "{system}";
#     modules = [ ./vm.nix ];
#   }};
# Then run with: nix run .#nixosConfigurations.vm.config.system.build.vm
{{
  pkgs,
  modulesPath,
  ...
}}: {{
  imports = [
    (modulesPath + "/virtualisation/qemu-vm.nix")
  ];

  networking.hostName = "{name}-vm";
  nixpkgs.hostPlatform = "{system}";

  virtualisation = {{
    graphics = false;
    memorySize = 2048;
    cores = 2;
    forwardPorts = [
      {{
        from = "host";
        host.port = 8080;
        guest.port = 8080;
      }}
    ];
    sharedDirectories.workspace = {{
      source = "/path/to/{name}";
      target = "/workspace";
    }};
  }};

  users.users.dev = {{
    isNormalUser = true;
    extraGroups = ["wheel"];
    password = "";
  }};

  security.sudo.wheelNeedsPassword = false;
  services.getty.autologinUser = "dev";

  environment.systemPackages = with pkgs; [
    git
    vim
    curl
  ];

  system.stateVersion = "26.05";
}}
"""


def parse_port_forwards(specs: list[str]) -> list[dict]:
    """Parse HOST:GUEST port mappings into NixOS virtualisation.forwardPorts dicts."""
    forwards = []
    for spec in specs:
        match = re.fullmatch(r"(\d{1,5}):(\d{1,5})", spec.strip())
        if not match:
            fail(f"Invalid port mapping '{spec}' (expected HOST:GUEST, e.g. 8080:80).")
        host_port = int(match.group(1))
        guest_port = int(match.group(2))
        if not (1 <= host_port <= 65535 and 1 <= guest_port <= 65535):
            fail(f"Port out of range in '{spec}' (must be 1..65535).")
        forwards.append({
            "from": "host",
            "host": {"port": host_port},
            "guest": {"port": guest_port},
        })
    return forwards


def run_ephemeral_vm(
    flake_dir: str,
    target: str = "devShell",
    memory_mb: int = 2048,
    cores: int = 2,
    ports: list[str] | None = None,
    isolated: bool = False,
    keep: bool = False,
) -> None:
    """Build and boot an ephemeral headless KVM VM from the current flake."""
    vm_nix = os.path.join(get_nix_dir(), "_vm.nix")
    system = current_system()
    forwards = parse_port_forwards(ports or [])

    tmpdir = tempfile.mkdtemp(prefix="nbox-vm-")
    try:
        out_link = os.path.join(tmpdir, "vm-result")
        disk_image = os.path.join(tmpdir, "disk.qcow2")

        mode_label = "isolated (no net, RO /workspace, no sudo)" if isolated else "dev (RW /workspace)"
        info(f"Building ephemeral NixOS KVM VM ({memory_mb} MiB RAM, {cores} vCPUs, {mode_label})...")

        build_cmd = [
            "nix",
            "build",
            "--impure",
            "--file",
            vm_nix,
            "--argstr",
            "flakeDir",
            flake_dir,
            "--argstr",
            "system",
            system,
            "--argstr",
            "target",
            target,
            "--arg",
            "memorySize",
            str(memory_mb),
            "--arg",
            "cores",
            str(cores),
            "--arg",
            "isolated",
            "true" if isolated else "false",
            "--argstr",
            "forwardPortsJson",
            json.dumps(forwards),
            "--out-link",
            out_link,
        ]
        build_proc = subprocess.run(build_cmd, check=False)
        if build_proc.returncode != 0:
            fail("Failed to build ephemeral VM from flake.", build_proc.returncode)

        vm_bin = os.path.join(os.path.realpath(out_link), "bin", "run-nixos-vm")
        if not os.path.isfile(vm_bin):
            fail(f"VM runner not found at {vm_bin}")

        info("Booting headless VM on serial console (exit with 'poweroff' or Ctrl-A X)...")
        env = os.environ.copy()
        env["NIX_DISK_IMAGE"] = disk_image
        run_proc = subprocess.run([vm_bin], check=False, env=env)
        if run_proc.returncode != 0:
            raise SystemExit(run_proc.returncode)
    finally:
        if keep:
            info(f"Kept temporary VM state at [dim]{tmpdir}[/dim]")
        else:
            shutil.rmtree(tmpdir, ignore_errors=True)


def init_vm_module(flake_dir: str, force: bool = False) -> str:
    """Write a customizable vm.nix module into the current repository."""
    stack = detect_stack(flake_dir)
    system = current_system()
    target_path = os.path.join(flake_dir, "vm.nix")

    if os.path.exists(target_path) and not force:
        fail(f"vm.nix already exists in {flake_dir}. Re-run with --force to overwrite.")

    content = VM_MODULE_TEMPLATE.format(name=stack.name, system=system)
    with open(target_path, "w", encoding="utf-8") as f:
        f.write(content)

    success(f"Generated [bold green]vm.nix[/bold green] in [dim]{flake_dir}[/dim]")
    info("Add nixosConfigurations.vm to flake.nix, then run: nix run .#nixosConfigurations.vm.config.system.build.vm")
    return target_path
