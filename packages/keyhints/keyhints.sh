#!/usr/bin/env bash

# If rofi is already running, kill it to provide toggle behavior
if pgrep -x "rofi" >/dev/null 2>&1; then
  pkill -x "rofi"
  exit 0
fi

SHOW_TABLE=0
if [ "${1:-}" = "-t" ] || [ "${1:-}" = "--table" ] || [ "${1:-}" = "table" ]; then
  SHOW_TABLE=1
fi

mapfile -t ITEMS < "$KEYHINTS_ITEMS_FILE"

show_yad_table() {
  YAD_ARGS=(
    "--title=Keybindings Cheatsheet"
    "--window-icon=preferences-desktop-keyboard-shortcuts"
    "--width=860"
    "--height=640"
    "--center"
    "--list"
    "--grid-lines=both"
    "--no-buttons"
    "--column=Category:TEXT"
    "--column=Shortcut:TEXT"
    "--column=Description:TEXT"
  )
  for item in "${ITEMS[@]}"; do
    IFS='|' read -r cat key desc _ <<< "$item"
    YAD_ARGS+=("$cat" "$key" "$desc")
  done
  yad "${YAD_ARGS[@]}" >/dev/null 2>&1 &
}

if [ "$SHOW_TABLE" -eq 1 ]; then
  show_yad_table
  exit 0
fi

# Generate Rofi list with markup
ROFI_INPUT="📋  View Full Table Cheatsheet (YAD)  ──  Open persistent graphical window\n"
for item in "${ITEMS[@]}"; do
  IFS='|' read -r cat key desc _ <<< "$item"
  ROFI_INPUT+="$(printf "<span color='#89b4fa'><b>%-30s</b></span>  <span color='#cdd6f4'>%-38s</span>  <span color='#6c7086'>[%s]</span>\n" "$key" "$desc" "$cat")\n"
done

SELECTED=$(printf '%b' "$ROFI_INPUT" | rofi \
  -dmenu \
  -i \
  -markup-rows \
  -p "⌨ Shortcuts" \
  -mesg "<b>SUPER + H</b> • Type to filter • Enter runs action • Esc closes" \
  -theme "$KEYHINTS_ROFI_THEME" \
  || true)

if [ -z "$SELECTED" ]; then
  exit 0
fi

# Handle selected action
if [[ "$SELECTED" == *"View Full Table Cheatsheet"* ]]; then
  show_yad_table
  exit 0
fi

# Match action from ITEMS
for item in "${ITEMS[@]}"; do
  IFS='|' read -r _ key desc action <<< "$item"
  if [[ "$SELECTED" == *"$key"* ]]; then
    case "$action" in
      kitty)
        kitty &
        ;;
      browser)
        firefox &
        ;;
      files)
        thunar &
        ;;
      launcher)
        noctalia msg panel-toggle launcher || true
        ;;
      clipboard)
        noctalia msg panel-toggle clipboard || true
        ;;
      control-center)
        noctalia msg panel-toggle control-center || true
        ;;
      session)
        noctalia msg panel-toggle session || true
        ;;
      lock)
        noctalia msg session lock || true
        ;;
      screenshot-area)
        grim -g "$(slurp)" - | swappy -f - &
        ;;
      screenshot-full)
        mkdir -p "$HOME/Pictures/Screenshots"
        grim "$HOME/Pictures/Screenshots/$(date +%Y-%m-%d_%H-%M-%S).png" &
        notify-send "Screenshot" "Saved full screen screenshot to ~/Pictures/Screenshots/"
        ;;
      screenshot-area-save)
        mkdir -p "$HOME/Pictures/Screenshots"
        grim -g "$(slurp)" "$HOME/Pictures/Screenshots/$(date +%Y-%m-%d_%H-%M-%S).png" &
        notify-send "Screenshot" "Saved area screenshot to ~/Pictures/Screenshots/"
        ;;
      keyhints)
        show_yad_table
        ;;
      display-switch)
        display-switch &
        ;;
      *)
        notify-send "Keybinding" "$key: $desc" || true
        ;;
    esac
    break
  fi
done
