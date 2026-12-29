#!/bin/sh
# M.I.B. "Run individual script" launcher for the read-only map style copy.
# The M.I.B. launcher may source this file, so it must not call exit.
NEOUI_COPY_SCRIPT=/net/mmx/fs/sda0/mod/neoui/navcopy/copy.sh
if [ -f "$NEOUI_COPY_SCRIPT" ]; then
    sh "$NEOUI_COPY_SCRIPT"
else
    echo 'NAV_COPY: RESULT=FAILED copy.sh missing on SD card; nothing read or written on the unit'
fi
