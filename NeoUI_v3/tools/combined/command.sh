#!/bin/sh
# M.I.B. "Run individual script" launcher: v9 skin and navigation style in one run.
# The M.I.B. launcher may source this file, so it must not call exit.
NEOUI_ONE_SCRIPT=/net/mmx/fs/sda0/mod/neoui/combined/combined.sh
NEOUI_ONE_SCRIPT_SHA=@SCRIPT_SHA@
NEOUI_ONE_LINE=$(/net/rcc/usr/bin/sha1sum "$NEOUI_ONE_SCRIPT" 2>/dev/null)
if [ "${NEOUI_ONE_LINE%% *}" = "$NEOUI_ONE_SCRIPT_SHA" ]; then
    sh "$NEOUI_ONE_SCRIPT"
else
    echo 'NEOUI: FAILED=combined.sh missing or damaged on the SD card; unit untouched'
    echo 'NEOUI: FINAL SKIN=NOT_ATTEMPTED NAV=NOT_ATTEMPTED'
fi
