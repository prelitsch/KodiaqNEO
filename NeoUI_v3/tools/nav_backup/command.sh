#!/bin/sh
# M.I.B. "Run individual script" launcher for the navigation image backup (copy only).
# The M.I.B. launcher sources this file, so it must not call exit.
NEOUI_NAV_SCRIPT=/net/mmx/fs/sda0/mod/neoui/nav/backup.sh
if [ -f "$NEOUI_NAV_SCRIPT" ]; then
    sh "$NEOUI_NAV_SCRIPT"
else
    echo 'NAV_BACKUP: RESULT=FAILED backup.sh missing on SD card; nothing copied'
fi
