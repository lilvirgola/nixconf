{inputs, ...}: {
  flake.nixosModules.hardening = {
    config,
    lib,
    pkgs,
    ...
  }: {
    imports = [
      inputs.sops-nix.nixosModules.sops
    ];

    # Interactive per-process outbound firewall (GUI autostarted in MangoWM)
    services.opensnitch.enable = true;
    environment.systemPackages = with pkgs; [
      opensnitch-ui
    ];

    # Targeted kernel audit logging (low-noise rules for auth, sudo, identity, priv-esc)
    security.auditd.enable = true;
    security.audit = {
      enable = true;
      rules =
        [
          "-a always,exit -F path=/etc/passwd -F perm=wa -k identity"
          "-a always,exit -F path=/etc/group -F perm=wa -k identity"
          "-a always,exit -F path=/etc/shadow -F perm=wa -k identity"
          "-a always,exit -F path=/etc/sudoers -F perm=wa -k sudoers"
          "-a always,exit -F arch=b64 -S setuid,setgid,setreuid,setregid -F auid>=1000 -F auid!=4294967295 -k priv_esc"
          "-a always,exit -F path=/run/wrappers/bin/sudo -F perm=x -k priv_cmd"
          "-a always,exit -F path=/run/wrappers/bin/su -F perm=x -k priv_cmd"
        ]
        ++ lib.optional config.services.openssh.enable "-a always,exit -F path=/etc/ssh/sshd_config -F perm=wa -k sshd";
    };

    systemd.services.audit-rules-nixos = {
      after = ["suid-sgid-wrappers.service"];
      wants = ["suid-sgid-wrappers.service"];
    };

    # sops-nix scaffolding (age key ready for future declarative secrets)
    sops.age.keyFile = "/var/lib/sops-nix/key.txt";
  };
}
