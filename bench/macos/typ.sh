#!/bin/bash
# typ.sh "prompt": opens Glide's type bar with the hotkey and types the prompt (no Return)
osascript -e 'tell application "System Events" to key code 49 using {control down, option down, shift down}' ; sleep 1.2
osascript -e "tell application \"System Events\" to keystroke \"$1\""; sleep 0.6
