#!/usr/bin/env fish

set -l win (hyprctl clients -j | jq '.[] | select(.class == "brave-browser" or .class == "Brave-browser" or .initialClass == "brave-browser")')

if test -z "$win"
    brave &
else
    hyprctl dispatch "hl.dsp.workspace.toggle_special('browser')"
end
