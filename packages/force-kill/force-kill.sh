#!/usr/bin/env bash

usage() {
  cat <<'EOF'
Usage: force-kill [focused|pick]

Force-kill a focused window's full process tree (including Proton/Wine/Steam
game supervisors) or choose a process / zombie parent via Rofi.

Modes:
  focused   Kill the focused MangoWM or Niri window and its supervisor/process tree
  pick      Open a Rofi picker pinning zombie parents and game supervisors at top
EOF
}

is_protected_comm() {
  case "${1:-}" in
    systemd|mango|niri|sddm|sddm-helper|steam|steamwebhelper|dbus-daemon|dbus-broker|pipewire|wireplumber|noctalia|kitty|alacritty|zsh|bash|sh|login|sshd|firefox|librewolf|antigravity-ide|antigravity|code)
      return 0
      ;;
    *)
      return 1
      ;;
  esac
}

is_supervisor_match() {
  local comm="$1"
  local args="$2"
  case "$comm" in
    steam-runtime-supervisor|steam-runtime-s|reaper|pv-bwrap|pressure-vessel|gamescope|gamescope-wl|umu-run|lutris-wrapper|wineserver|wine64-preloader|wine-preloader)
      return 0
      ;;
  esac
  if [[ "$args" =~ (steam-runtime-supervisor|reaper[[:space:]].*SteamLaunch|pv-bwrap|pressure-vessel|gamescope|umu-run|lutris-wrapper|wineserver) ]]; then
    return 0
  fi
  return 1
}

promote_to_supervisor() {
  local start_pid="$1"
  local cur="$start_pid"
  local best="$start_pid"
  local hops=0

  while [[ -n "$cur" && "$cur" =~ ^[0-9]+$ && "$cur" -gt 1 && "$hops" -lt 20 ]]; do
    if [[ "$cur" -eq "$$" || "$cur" -eq "$PPID" ]]; then
      break
    fi

    local info ppid comm args
    info=$(ps -o ppid=,comm=,args= -p "$cur" 2>/dev/null || true)
    [[ -z "$info" ]] && break

    read -r ppid comm args <<< "$info"
    if is_protected_comm "$comm"; then
      break
    fi

    if is_supervisor_match "$comm" "$args"; then
      best="$cur"
    fi

    [[ -z "$ppid" || ! "$ppid" =~ ^[0-9]+$ || "$ppid" -le 1 ]] && break
    cur="$ppid"
    hops=$((hops + 1))
  done

  printf '%s\n' "$best"
}

collect_descendants() {
  local root_pid="$1"
  local -A children_map=()
  local -A ancestor_guard=()
  local -A in_tree=()

  # Build ancestor guard for current script so we never kill ourselves or our parents
  local apid="$$"
  local ahops=0
  while [[ -n "$apid" && "$apid" =~ ^[0-9]+$ && "$apid" -gt 1 && "$ahops" -lt 25 ]]; do
    ancestor_guard["$apid"]=1
    local next_ppid
    next_ppid=$(ps -o ppid= -p "$apid" 2>/dev/null | tr -d '[:space:]' || true)
    [[ -z "$next_ppid" || "$next_ppid" == "$apid" ]] && break
    apid="$next_ppid"
    ahops=$((ahops + 1))
  done
  ancestor_guard["1"]=1

  # Snapshot pid/ppid table once
  local pid ppid
  while read -r pid ppid; do
    [[ -z "$pid" || -z "$ppid" ]] && continue
    children_map["$ppid"]+="${children_map[$ppid]:+ }$pid"
  done < <(ps -eo pid=,ppid= 2>/dev/null || true)

  # BFS from root_pid
  local -a queue=("$root_pid")
  local -a ordered=()
  local idx=0
  in_tree["$root_pid"]=1

  while [[ "$idx" -lt "${#queue[@]}" ]]; do
    local node="${queue[$idx]}"
    idx=$((idx + 1))
    ordered+=("$node")
    local child
    for child in ${children_map[$node]:-}; do
      if [[ -z "${in_tree[$child]:-}" ]]; then
        in_tree["$child"]=1
        queue+=("$child")
      fi
    done
  done

  # Include orphaned Steam gameoverlayui attached to any PID in the tree
  local opid oargs target_pid
  while read -r opid oargs; do
    [[ -z "$opid" || -z "$oargs" ]] && continue
    if [[ "$oargs" == *gameoverlayui* && "$oargs" =~ -pid[[:space:]]+([0-9]+) ]]; then
      target_pid="${BASH_REMATCH[1]}"
      if [[ -n "${in_tree[$target_pid]:-}" && -z "${in_tree[$opid]:-}" ]]; then
        in_tree["$opid"]=1
        ordered+=("$opid")
      fi
    fi
  done < <(ps -u "$USER" -o pid=,args= 2>/dev/null || true)

  # Emit children before parents (reverse BFS order), skipping guarded PIDs
  local i candidate
  for (( i=${#ordered[@]} - 1; i>=0; i-- )); do
    candidate="${ordered[$i]}"
    if [[ -z "${ancestor_guard[$candidate]:-}" ]]; then
      printf '%s\n' "$candidate"
    fi
  done
}

kill_tree() {
  local target_pid="$1"
  if [[ -z "$target_pid" || ! "$target_pid" =~ ^[0-9]+$ || "$target_pid" -le 1 ]]; then
    return 0
  fi

  local root_pid
  root_pid=$(promote_to_supervisor "$target_pid")
  local root_comm
  root_comm=$(ps -o comm= -p "$root_pid" 2>/dev/null | awk '{print $1}' || true)
  [[ -z "$root_comm" ]] && root_comm="PID $root_pid"

  if is_protected_comm "$root_comm"; then
    notify-send -u low -a "force-kill" "Force Kill Blocked" "Refusing to kill protected process: ${root_comm} (${root_pid})" || true
    return 0
  fi

  local -a pids=()
  mapfile -t pids < <(collect_descendants "$root_pid")

  local killed=0
  local p
  for p in "${pids[@]}"; do
    if kill -9 "$p" 2>/dev/null; then
      killed=$((killed + 1))
    fi
  done

  notify-send -u normal -a "force-kill" "Force Killed" "${root_comm} (PID ${root_pid}, ${killed} proc(s))" || true
}

escape_pango() {
  local s="$1"
  s="${s//&/&amp;}"
  s="${s//</&lt;}"
  s="${s//>/&gt;}"
  printf '%s' "$s"
}

truncate_str() {
  local s="$1"
  local max="$2"
  if [[ "${#s}" -gt "$max" ]]; then
    printf '%s...' "${s:0:$((max - 3))}"
  else
    printf '%s' "$s"
  fi
}

get_focused_pid() {
  local pid=""
  if command -v mmsg >/dev/null 2>&1; then
    pid=$(mmsg get focusing-client 2>/dev/null | jq -r '.pid // empty' 2>/dev/null || true)
  fi
  if [[ -z "$pid" ]] && command -v niri >/dev/null 2>&1; then
    pid=$(niri msg -j focused-window 2>/dev/null | jq -r '.pid // empty' 2>/dev/null || true)
  fi
  printf '%s\n' "$pid"
}

run_focused() {
  local pid
  pid=$(get_focused_pid)
  if [[ -z "$pid" || ! "$pid" =~ ^[0-9]+$ ]]; then
    notify-send -u low -a "force-kill" "Force Kill" "No focused window found" || true
    exit 0
  fi
  kill_tree "$pid"
}

run_pick() {
  if pgrep -x "rofi" >/dev/null 2>&1; then
    pkill -x "rofi" || true
    exit 0
  fi

  local -a raw_rows=()
  mapfile -t raw_rows < <(ps -u "$USER" -o pid=,ppid=,stat=,pcpu=,rss=,comm=,args= --sort=-pcpu,-rss 2>/dev/null || true)

  local -A zombie_children=()
  local -A seen_pids=()
  local -a pids=()
  local -a lines=()

  # Build zombie parent lookup first
  local row pid ppid stat pcpu rss comm args
  for row in "${raw_rows[@]}"; do
    read -r pid ppid stat pcpu rss comm args <<< "$row"
    [[ -z "$pid" || -z "$ppid" ]] && continue
    if [[ "$stat" == Z* ]]; then
      zombie_children["$ppid"]+="${zombie_children[$ppid]:+, }$comm"
    fi
  done

  # Build ancestor set to exclude self/shell wrappers
  local -A skip_pids=()
  local apid="$$"
  local ahops=0
  while [[ -n "$apid" && "$apid" =~ ^[0-9]+$ && "$apid" -gt 1 && "$ahops" -lt 25 ]]; do
    skip_pids["$apid"]=1
    local next_ppid
    next_ppid=$(ps -o ppid= -p "$apid" 2>/dev/null | tr -d '[:space:]' || true)
    [[ -z "$next_ppid" || "$next_ppid" == "$apid" ]] && break
    apid="$next_ppid"
    ahops=$((ahops + 1))
  done

  format_entry() {
    local badge="$1"
    local color="$2"
    local e_pid="$3"
    local e_cpu="$4"
    local e_rss="$5"
    local e_comm="$6"
    local e_detail="$7"
    local mem_mb=$(( e_rss / 1024 ))
    local esc_comm esc_detail
    esc_comm=$(escape_pango "$(truncate_str "$e_comm" 20)")
    esc_detail=$(escape_pango "$(truncate_str "$e_detail" 62)")

    pids+=("$e_pid")
    lines+=("$(printf "<span color='%s'><b>%-15s</b></span> <span color='#a6adc8'>%-7s %5s%% %5dM</span>  <span color='#cdd6f4'><b>%-20s</b></span> <span color='#6c7086'>%s</span>" "$color" "$badge" "$e_pid" "$e_cpu" "$mem_mb" "$esc_comm" "$esc_detail")")
  }

  # Pass 1: Zombie parents & game supervisors/Wine processes pinned at top
  for row in "${raw_rows[@]}"; do
    read -r pid ppid stat pcpu rss comm args <<< "$row"
    [[ -z "$pid" || ! "$pid" =~ ^[0-9]+$ ]] && continue
    [[ -n "${skip_pids[$pid]:-}" || "$stat" == Z* ]] && continue
    is_protected_comm "$comm" && continue

    if [[ -n "${zombie_children[$pid]:-}" ]]; then
      seen_pids["$pid"]=1
      format_entry "[ZOMBIE PARENT]" "#f38ba8" "$pid" "$pcpu" "$rss" "$comm" "zombies: ${zombie_children[$pid]} | $args"
    elif is_supervisor_match "$comm" "$args" || [[ "$args" == *.exe* ]]; then
      seen_pids["$pid"]=1
      format_entry "[GAME]" "#fab387" "$pid" "$pcpu" "$rss" "$comm" "$args"
    fi
  done

  # Pass 2: Remaining user processes
  for row in "${raw_rows[@]}"; do
    read -r pid ppid stat pcpu rss comm args <<< "$row"
    [[ -z "$pid" || ! "$pid" =~ ^[0-9]+$ ]] && continue
    [[ -n "${seen_pids[$pid]:-}" || -n "${skip_pids[$pid]:-}" || "$stat" == Z* ]] && continue
    case "$comm" in
      force-kill|rofi|ps|awk|grep)
        continue
        ;;
    esac
    is_protected_comm "$comm" && continue

    seen_pids["$pid"]=1
    format_entry "[PROC]" "#89b4fa" "$pid" "$pcpu" "$rss" "$comm" "$args"
  done

  if [[ "${#pids[@]}" -eq 0 ]]; then
    notify-send -u low -a "force-kill" "Force Kill" "No killable user processes found" || true
    exit 0
  fi

  local idx
  idx=$(printf '%s\n' "${lines[@]}" | rofi \
    -dmenu \
    -i \
    -markup-rows \
    -format i \
    -p "☠ Force Kill" \
    -mesg "<b>SUPER + CTRL + Q</b> • Select process to SIGKILL full tree (Esc cancels)" \
    -theme "$FORCE_KILL_ROFI_THEME" \
    || true)

  if [[ -n "$idx" && "$idx" =~ ^[0-9]+$ && "$idx" -lt "${#pids[@]}" ]]; then
    kill_tree "${pids[$idx]}"
  fi
}

mode="${1:-pick}"
case "$mode" in
  focused)
    run_focused
    ;;
  pick)
    run_pick
    ;;
  -h|--help)
    usage
    ;;
  *)
    usage >&2
    exit 1
    ;;
esac
