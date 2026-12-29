#!/bin/sh
# M.I.B. "Run individual script" launcher for the read-only navigation probe.
# The M.I.B. launcher may source this file, so it must not call exit.
NEOUI_PROBE_SCRIPT=/net/mmx/fs/sda0/mod/neoui/navprobe/probe.sh
if [ -f "$NEOUI_PROBE_SCRIPT" ]; then
    sh "$NEOUI_PROBE_SCRIPT"
else
    echo 'NAV_PROBE: RESULT=FAILED probe.sh missing on SD card; nothing read or written on the unit'
fi
