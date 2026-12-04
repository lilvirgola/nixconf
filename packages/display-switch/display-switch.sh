#!/usr/bin/env bash
set -euo pipefail

# Toggle off if Rofi is already open
if pgrep -x "rofi" >/dev/null 2>&1; then
  pkill -x "rofi"
  exit 0
fi

JSON="$(wlr-randr --json)"

PRIMARY="$(printf '%s' "$JSON" | jq -r '([.[] | select(.name | test("^(eDP|LVDS)"))][0].name) // .[0].name // empty')"
if [ -z "$PRIMARY" ]; then
  notify-send "Display Switch" "No displays detected"
  exit 1
fi

EXTERNAL="$(printf '%s' "$JSON" | jq -r --arg p "$PRIMARY" '[.[] | select(.name != $p)][0].name // empty')"
if [ -z "$EXTERNAL" ]; then
  pkill -x "wl-mirror" >/dev/null 2>&1 || true
  wlr-randr --output "$PRIMARY" --on --pos 0,0 || true
  notify-send "Display Switch" "No external monitor detected ($PRIMARY only)"
  exit 0
fi

get_width() {
  printf '%s' "$JSON" | jq -r --arg n "$1" '
    [.[] | select(.name == $n)][0]
    | (.scale // 1) as $s
    | (first(.modes[] | select(.current == true))
       // first(.modes[] | select(.preferred == true))
       // .modes[0])
    | (.width / $s | round)
  '
}

is_enabled() {
  printf '%s' "$JSON" | jq -r --arg n "$1" '[.[] | select(.name == $n)][0].enabled // false'
}

get_pos_x() {
  printf '%s' "$JSON" | jq -r --arg n "$1" '[.[] | select(.name == $n)][0].position.x // 0'
}

PRIMARY_W="$(get_width "$PRIMARY")"
EXTERNAL_W="$(get_width "$EXTERNAL")"
PRIMARY_EN="$(is_enabled "$PRIMARY")"
EXTERNAL_EN="$(is_enabled "$EXTERNAL")"
PRIMARY_X="$(get_pos_x "$PRIMARY")"
EXTERNAL_X="$(get_pos_x "$EXTERNAL")"

if pgrep -x "wl-mirror" >/dev/null 2>&1; then
  CURRENT_MODE="Mirror ($PRIMARY → $EXTERNAL)"
elif [ "$PRIMARY_EN" = "true" ] && [ "$EXTERNAL_EN" = "false" ]; then
  CURRENT_MODE="Only Primary ($PRIMARY)"
elif [ "$PRIMARY_EN" = "false" ] && [ "$EXTERNAL_EN" = "true" ]; then
  CURRENT_MODE="Only External ($EXTERNAL)"
elif [ "$EXTERNAL_X" -lt "$PRIMARY_X" ]; then
  CURRENT_MODE="Extend Left ($EXTERNAL | $PRIMARY)"
else
  CURRENT_MODE="Extend Right ($PRIMARY | $EXTERNAL)"
fi

row() {
  printf "<span color='#89b4fa'><b>%-16s</b></span>  <span color='#cdd6f4'>%s</span>\n" "$1" "$2"
}

ROFI_INPUT=""
ROFI_INPUT+="$(row "Mirror" "Duplicate $PRIMARY → $EXTERNAL")\n"
ROFI_INPUT+="$(row "Extend Right" "$PRIMARY (left) + $EXTERNAL (right)")\n"
ROFI_INPUT+="$(row "Extend Left" "$EXTERNAL (left) + $PRIMARY (right)")\n"
ROFI_INPUT+="$(row "Only Primary" "Use $PRIMARY only")\n"
ROFI_INPUT+="$(row "Only External" "Use $EXTERNAL only")\n"

SELECTED="$(printf '%b' "$ROFI_INPUT" | rofi \
  -dmenu \
  -i \
  -markup-rows \
  -p "󰍹 Display" \
  -mesg "<b>SUPER + P</b> • Current: $CURRENT_MODE" \
  -theme "$DISPLAY_SWITCH_ROFI_THEME" \
  || true)"

if [ -z "$SELECTED" ]; then
  exit 0
fi

# Stop any active mirror window before applying the next layout
pkill -x "wl-mirror" >/dev/null 2>&1 || true

case "$SELECTED" in
  *"Mirror"*)
    wlr-randr --output "$PRIMARY" --on --pos 0,0 --output "$EXTERNAL" --on --pos "${PRIMARY_W},0"
    sleep 0.3
    nohup wl-mirror --fullscreen-output "$EXTERNAL" "$PRIMARY" >/dev/null 2>&1 &
    notify-send "Display Switch" "Mirroring $PRIMARY → $EXTERNAL"
    ;;
  *"Extend Right"*)
    wlr-randr --output "$PRIMARY" --on --pos 0,0 --output "$EXTERNAL" --on --pos "${PRIMARY_W},0"
    notify-send "Display Switch" "Extend Right ($PRIMARY | $EXTERNAL)"
    ;;
  *"Extend Left"*)
    wlr-randr --output "$EXTERNAL" --on --pos 0,0 --output "$PRIMARY" --on --pos "${EXTERNAL_W},0"
    notify-send "Display Switch" "Extend Left ($EXTERNAL | $PRIMARY)"
    ;;
  *"Only Primary"*)
    wlr-randr --output "$PRIMARY" --on --pos 0,0 --output "$EXTERNAL" --off
    notify-send "Display Switch" "Only Primary ($PRIMARY)"
    ;;
  *"Only External"*)
    wlr-randr --output "$EXTERNAL" --on --pos 0,0 --output "$PRIMARY" --off
    notify-send "Display Switch" "Only External ($EXTERNAL)"
    ;;
esac
