#!/bin/sh
# M.I.B. "Run individual script" launcher for the navigation SD card style test.
# The M.I.B. launcher may source this file, so it must not call exit.
NEOUI_NAVTEST_SCRIPT=/net/mmx/fs/sda0/mod/neoui/navtest/navtest.sh
if [ -f "$NEOUI_NAVTEST_SCRIPT" ]; then
    sh "$NEOUI_NAVTEST_SCRIPT"
else
    echo 'NAV_SDTEST: RESULT=FAILED navtest.sh missing on SD card; nothing read or written on the unit'
fi
