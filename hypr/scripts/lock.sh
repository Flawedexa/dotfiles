#!/usr/bin/env bash
# Trigger the Flawed-Shell lock screen (Quickshell WlSessionLock + PAM).
# Falls back to hyprlock if the shell isn't running.

QS_PID="$(pgrep -f 'qs -p /home/flawed/.config/Flawed-Shell/shell.qml' | head -n 1)"

if [ -n "$QS_PID" ]; then
    qs ipc --pid "$QS_PID" call lock lock 2>/dev/null && exit 0
fi

exec /home/flawed/dotfiles/hypr/scripts/hyprlock.sh