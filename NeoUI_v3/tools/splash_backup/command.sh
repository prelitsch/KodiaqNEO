#!/bin/sh
# M.I.B. "Run individual script" launcher for the start-animation backup (copy only).
# The M.I.B. launcher sources this file, so it must not call exit.
NEOUI_SPLASH_SCRIPT=/net/mmx/fs/sda0/mod/neoui/splash/backup.sh
if [ -f "$NEOUI_SPLASH_SCRIPT" ]; then
    sh "$NEOUI_SPLASH_SCRIPT"
else
    echo 'SPLASH_BACKUP: RESULT=FAILED backup.sh missing on SD card; nothing copied'
fi
