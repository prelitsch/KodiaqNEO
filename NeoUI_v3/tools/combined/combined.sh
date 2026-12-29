#!/bin/sh
# One run for two installers: the v9 skin and the permanent navigation style.
# This script only orders them and writes nothing on the unit itself.
# Marker files decide what happens:
#   v9/INSTALL_V9_NOW   v9/RESTORE_V8          (skin)
#   navstyle/INSTALL_NAV_NOW   navstyle/RESTORE_NAV   (navigation)
# No marker: both are only checked. Any install marker together with any restore marker stops the run.
# Every requested part is checked before the first write; the skin goes first, navigation only after
# the skin succeeded. A part that is already in the wanted state is left alone, so a run can be repeated.
# The unit's shell is ksh: do not name functions after its aliases (hash, type, stop, r, ...).
PATH=/proc/boot:/bin:/usr/bin:/usr/sbin:/sbin:/mnt/app/media/gracenote/bin:/mnt/app/armle/bin:/mnt/app/armle/sbin:/mnt/app/armle/usr/bin:/mnt/app/armle/usr/sbin
export PATH
SD=/net/mmx/fs/sda0
SHA=/net/rcc/usr/bin/sha1sum
IMG=/net/mmx/mnt/app/eso/hmi/lsd/Resources/skin3/images.mcf
NAVCFG=/net/mmx/mnt/app/navigation/resources/app/sk/eu/version-cfg.txt
DIR="$SD/mod/neoui/combined"
V9="$SD/mod/neoui/v9"
NAVDIR="$SD/mod/neoui/navstyle"
LOG="$DIR/combined.log"
SKIN_ENTRY="$V9/launcher.sh"
NAV_ENTRY="$NAVDIR/navstyle.sh"
RELEASE_ID=@RELEASE_ID@
SKIN_ENTRY_SHA=@SKIN_ENTRY_SHA@
NAV_ENTRY_SHA=@NAV_ENTRY_SHA@
SKIN_OLD_SHA=@SKIN_OLD_SHA@
SKIN_NEW_SHA=@SKIN_NEW_SHA@
# Application space the skin install still needs when navigation is checked before it.
SKIN_APP_KIB=@SKIN_APP_KIB@

say() {
    echo "NEOUI: $*"
    echo "NEOUI: $*" >> "$LOG"
}
# The one closing line, on screen and in the log.
finish() {
    say "FINAL SKIN=$SKIN_RESULT NAV=$NAV_RESULT"
    sync
    exit "$1"
}
refuse() {
    say "FAILED=$*"
    SKIN_RESULT=NOT_ATTEMPTED
    NAV_RESULT=NOT_ATTEMPTED
    finish 1
}
file_sha1() {
    FILE_SHA=UNAVAILABLE
    HASH_LINE=$("$SHA" "$1" 2>/dev/null) || return 1
    set -- $HASH_LINE
    [ "${#1}" -eq 40 ] || return 1
    FILE_SHA=$1
}
# Sets SKIN_FILE to v8, v9 or UNKNOWN, from the bytes on the unit.
skin_file() {
    SKIN_FILE=UNKNOWN
    [ -f "$IMG" ] && [ ! -L "$IMG" ] && file_sha1 "$IMG" || return 0
    [ "$FILE_SHA" = "$SKIN_OLD_SHA" ] && SKIN_FILE=v8
    [ "$FILE_SHA" = "$SKIN_NEW_SHA" ] && SKIN_FILE=v9
    return 0
}
nav_folder() {
    NAV_FOLDER=missing
    [ -f "$NAVCFG" ] || return 0
    NAV_FOLDER=$(cat "$NAVCFG" 2>/dev/null) || NAV_FOLDER=unreadable
}
# run_skin 1|0 : 1 stops after the precheck.
run_skin() {
    NEOUI_CHECK_ONLY=$1 sh "$SKIN_ENTRY"
}
# run_nav check|install|restore EXTRA_APP_KIB : sets NAV_LINE to the installer's last result.
run_nav() {
    NAV_EXTRA_APP_KIB=$2 sh "$NAV_ENTRY" "$1"
    NAV_STATUS=$?
    NAV_LINE=$(awk '/NEOUI_NAV: RESULT=/{v=$0} END{print v}' "$NAVDIR/navstyle.log" 2>/dev/null)
    return $NAV_STATUS
}

[ -d "$DIR" ] || { echo "NEOUI: FAILED=SD folder missing: $DIR"; echo 'NEOUI: FINAL SKIN=NOT_ATTEMPTED NAV=NOT_ATTEMPTED'; exit 1; }
# The card is mounted read-only when M.I.B. starts a script: remount the SD card only.
if ! (echo COMBINED_SD_TEST > "$DIR/.probe-$$") 2>/dev/null; then
    echo 'NEOUI: SD card is read-only; remounting the SD card only'
    mount -uw "$SD/" || { echo 'NEOUI: FAILED=SD remount failed; unit untouched'; echo 'NEOUI: FINAL SKIN=NOT_ATTEMPTED NAV=NOT_ATTEMPTED'; exit 1; }
fi
(echo COMBINED_SD_TEST > "$DIR/.probe-$$") && rm "$DIR/.probe-$$" && echo 'NEOUI: --- SESSION BEGIN ---' >> "$LOG" ||
    { echo 'NEOUI: FAILED=SD card not writable; unit untouched'; echo 'NEOUI: FINAL SKIN=NOT_ATTEMPTED NAV=NOT_ATTEMPTED'; exit 1; }

SI=0; SR=0; NI=0; NR=0
[ -e "$V9/INSTALL_V9_NOW" ] && SI=1
[ -e "$V9/RESTORE_V8" ] && SR=1
[ -e "$NAVDIR/INSTALL_NAV_NOW" ] && NI=1
[ -e "$NAVDIR/RESTORE_NAV" ] && NR=1
say "RELEASE_ID=$RELEASE_ID INSTALL_V9_NOW=$SI RESTORE_V8=$SR INSTALL_NAV_NOW=$NI RESTORE_NAV=$NR"
[ $((SI+NI)) -eq 0 ] || [ $((SR+NR)) -eq 0 ] || refuse 'conflicting install and restore markers; keep only one kind; nothing written'
MODE=CHECK
[ $((SI+NI)) -gt 0 ] && MODE=INSTALL
[ $((SR+NR)) -gt 0 ] && MODE=RESTORE
SKIN_WANT=$((SI+SR))
NAV_WANT=$((NI+NR))
[ "$MODE" = CHECK ] && { SKIN_WANT=1; NAV_WANT=1; }

# Both entry scripts are proven to be the packaged ones before either runs.
file_sha1 "$SKIN_ENTRY" && [ "$FILE_SHA" = "$SKIN_ENTRY_SHA" ] || refuse 'skin installer missing or damaged on the SD card; nothing written'
file_sha1 "$NAV_ENTRY" && [ "$FILE_SHA" = "$NAV_ENTRY_SHA" ] || refuse 'navigation installer missing or damaged on the SD card; nothing written'

# ---- checks: nothing is written on the unit ----
SKIN_RESULT=NOT_REQUESTED
NAV_RESULT=NOT_REQUESTED
SKIN_DO=0
CHECK_FAILED=0
skin_file
say "SKIN_FILE_ON_UNIT=$SKIN_FILE"
if [ "$SKIN_WANT" -gt 0 ]; then
    if [ "$MODE" = INSTALL ] && [ "$SKIN_FILE" = v9 ]; then SKIN_RESULT=ALREADY_INSTALLED
    elif [ "$MODE" = RESTORE ] && [ "$SKIN_FILE" = v8 ]; then SKIN_RESULT=ALREADY_ORIGINAL
    else
        say "STEP=SKIN_CHECK MODE=$MODE"
        if run_skin 1; then
            SKIN_RESULT=CHECK_OK
            [ "$MODE" = CHECK ] || SKIN_DO=1
        else
            SKIN_RESULT=CHECK_FAILED
            CHECK_FAILED=1
        fi
        say "SKIN_CHECK_RESULT=$SKIN_RESULT"
    fi
fi
if [ "$NAV_WANT" -gt 0 ]; then
    EXTRA=0
    if [ "$SKIN_FILE" = v8 ]; then
        [ "$MODE" = CHECK ] && EXTRA=$SKIN_APP_KIB
        [ "$MODE" = INSTALL ] && [ "$SKIN_WANT" -gt 0 ] && EXTRA=$SKIN_APP_KIB
    fi
    say "STEP=NAV_CHECK MODE=$MODE NAV_EXTRA_APP_KIB=$EXTRA"
    if run_nav check $EXTRA; then
        NAV_RESULT=CHECK_OK
    else
        NAV_RESULT=CHECK_FAILED
        CHECK_FAILED=1
    fi
    say "NAV_CHECK_RESULT=$NAV_RESULT"
fi
if [ "$CHECK_FAILED" = 1 ]; then
    [ "$SKIN_RESULT" != CHECK_OK ] || SKIN_RESULT=NOT_ATTEMPTED
    [ "$NAV_RESULT" != CHECK_OK ] || NAV_RESULT=NOT_ATTEMPTED
    say 'NOTE=a check failed, so nothing was written on the unit. Read the FAILED lines above and keep the SD card.'
    finish 1
fi
if [ "$MODE" = CHECK ]; then
    say 'NOTE=check only; no marker is present, nothing was written on the unit'
    finish 0
fi

# ---- writes: skin first ----
if [ "$MODE" = INSTALL ]; then SKIN_DONE=INSTALLED; NAV_STEP=install; NAV_DONE=INSTALLED
else SKIN_DONE=RESTORED; NAV_STEP=restore; NAV_DONE=RESTORED; fi
if [ "$SKIN_DO" = 1 ]; then
    say "STEP=SKIN_$MODE"
    if run_skin 0; then
        SKIN_RESULT=$SKIN_DONE
        say "SKIN_STEP_RESULT=$SKIN_RESULT"
    else
        skin_file
        SKIN_RESULT="FAILED(skin_file_now=$SKIN_FILE)"
        [ "$NAV_WANT" -eq 0 ] || NAV_RESULT=NOT_ATTEMPTED
        say 'NOTE=the skin step failed, so navigation was not touched. Read the FAILED and CRITICAL lines above. Do not rerun; do not reboot after CRITICAL; keep the SD card.'
        finish 1
    fi
fi
if [ "$NAV_WANT" -gt 0 ]; then
    say "STEP=NAV_$MODE"
    if run_nav $NAV_STEP 0; then
        case "$NAV_LINE" in
            *RESULT=ALREADY_INSTALLED*) NAV_RESULT=ALREADY_INSTALLED ;;
            *RESULT=ALREADY_ORIGINAL*) NAV_RESULT=ALREADY_ORIGINAL ;;
            *) NAV_RESULT=$NAV_DONE ;;
        esac
    else
        nav_folder
        skin_file
        NAV_RESULT="FAILED(nav_folder_version=$NAV_FOLDER)"
        say "NOTE=NAVIGATION FAILED. The skin on the unit is $SKIN_FILE and stays as it is. Read the NEOUI_NAV lines above. Do not reboot after CRITICAL; keep the SD card."
        finish 1
    fi
fi
say 'NOTE=delete the marker files on the PC, then restart the unit and check the screens'
finish 0
