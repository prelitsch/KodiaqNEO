#!/bin/sh
# M.I.B. "Run individual script" launcher for the permanent navigation style, on its own.
# The M.I.B. launcher may source this file, so it must not call exit.
NEOUI_NAV_SCRIPT=/net/mmx/fs/sda0/mod/neoui/navstyle/navstyle.sh
NEOUI_NAV_SCRIPT_SHA=@SCRIPT_SHA@
NEOUI_NAV_LINE=$(/net/rcc/usr/bin/sha1sum "$NEOUI_NAV_SCRIPT" 2>/dev/null)
if [ "${NEOUI_NAV_LINE%% *}" = "$NEOUI_NAV_SCRIPT_SHA" ]; then
    sh "$NEOUI_NAV_SCRIPT" auto
else
    echo 'NEOUI_NAV: RESULT=FAILED navstyle.sh missing or damaged on the SD card; unit untouched'
fi
