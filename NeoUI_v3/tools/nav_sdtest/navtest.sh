#!/bin/sh
# Navigation restyle test: let navigation load its map style folder from the SD card.
# The only change ever made on the unit is creating or removing one empty flag file.
# No marker: check only, nothing is written on the unit.
#   ENABLE_NAV_SDTEST  create the flag (after the SD tree passed its hash check)
#   DISABLE_NAV_SDTEST remove the flag
# The unit's shell is ksh: do not name functions after its aliases (hash, type, stop, r, ...).
PATH=/proc/boot:/bin:/usr/bin:/usr/sbin:/sbin:/mnt/app/media/gracenote/bin:/mnt/app/armle/bin:/mnt/app/armle/sbin:/mnt/app/armle/usr/bin:/mnt/app/armle/usr/sbin
export PATH
SD=/net/mmx/fs/sda0
MMX=/net/mmx
SHA=/net/rcc/usr/bin/sha1sum
DIR="$SD/mod/neoui/navtest"
APP=$MMX/mnt/app
PC=$APP/eso/bin/apps/pc
FLAG=$APP/navigation/LoadStylesFromSDCard
STYLES=$MMX/mnt/navdb/database/eu/mapStyles
ISO="$STYLES/3/navigation_styles_SK_EU.iso"
ISO_SHA=@ISO_SHA@
MANIFEST="$DIR/files.sha1"
MANIFEST_SHA=@MANIFEST_SHA@
TOTAL=@TOTAL@
LOG="$DIR/navtest.log"
LOG_BROKEN=0

note() {
    echo "$*" >> "$LOG" || LOG_BROKEN=1
}
say() {
    echo "NAV_SDTEST: $*"
    note "NAV_SDTEST: $*"
}
fail() {
    say "RESULT=FAILED $*"
    sync
    exit 1
}
have() {
    command -v "$1" >/dev/null 2>&1
}
# Sets FILE_SHA; fails when the file cannot be read.
file_sha1() {
    FILE_SHA=UNAVAILABLE
    HASH_LINE=$("$SHA" "$1" 2>/dev/null) || return 1
    set -- $HASH_LINE
    [ "${#1}" -eq 40 ] || return 1
    FILE_SHA=$1
}
first_word() {
    set -f
    set -- $1
    set +f
    WORD=$1
    [ $# -eq 1 ]
}
# Sets FIRMWARE_STATE to ok or unreadable; a wrong firmware ends the run.
check_firmware() {
    FIRMWARE_STATE=unreadable
    if [ ! -x "$PC" ] || ! have on; then
        return 0
    fi
    TRAIN=$(on -f mmx "$PC" s:30:1966084 2>/dev/null)
    MU=$(on -f mmx "$PC" s:30:1966083 2>/dev/null)
    if first_word "$TRAIN"; then TRAIN=$WORD; else TRAIN=unreadable; fi
    if first_word "$MU"; then MU=$WORD; else MU=unreadable; fi
    say "FIRMWARE=$TRAIN MU=$MU"
    if [ "$TRAIN" = unreadable ] || [ "$MU" = unreadable ]; then
        return 0
    fi
    if [ "$TRAIN" != MHI2_ER_SKG13_P4526 ] || [ "$MU" != 1440 ]; then
        fail 'unsupported firmware/MU; nothing changed on the unit'
    fi
    FIRMWARE_STATE=ok
}
verify_tree() {
    [ -f "$MANIFEST" ] || fail 'files.sha1 missing on the SD card; nothing changed on the unit'
    file_sha1 "$MANIFEST" || fail 'cannot hash files.sha1; nothing changed on the unit'
    [ "$FILE_SHA" = "$MANIFEST_SHA" ] || fail 'files.sha1 does not belong to this script; nothing changed on the unit'
    say "Verifying $TOTAL files on the SD card; this takes a few minutes."
    DONE=0
    BAD=0
    exec 3< "$MANIFEST"
    while read WANT NAME <&3; do
        if [ -f "$SD/$NAME" ] && file_sha1 "$SD/$NAME" && [ "$FILE_SHA" = "$WANT" ]; then
            DONE=$((DONE+1))
        else
            BAD=$((BAD+1))
            say "BAD_FILE=$NAME"
        fi
        case $((DONE+BAD)) in
            50|100|150|200) say "CHECKED=$((DONE+BAD))/$TOTAL" ;;
        esac
    done
    exec 3<&-
    say "VERIFIED_FILES=$DONE/$TOTAL"
    [ "$BAD" = 0 ] && [ "$DONE" = "$TOTAL" ] || fail 'SD style tree incomplete or damaged; nothing changed on the unit. Copy it again'
}
# The SD folder replaces the unit's styles: refuse if the unit no longer has the ISO it was made from.
check_iso() {
    [ -f "$ISO" ] || fail "map style ISO not found on the unit: $ISO; nothing changed"
    file_sha1 "$ISO" || fail 'cannot hash the map style ISO; nothing changed on the unit'
    [ "$FILE_SHA" = "$ISO_SHA" ] || fail "the unit's map style ISO changed (SHA1=$FILE_SHA); this package is outdated; nothing changed"
    say 'UNIT_ISO=matches the source of this package'
}
flag_state() {
    if [ -f "$FLAG" ]; then
        FLAG_STATE=present
    elif [ -e "$FLAG" ]; then
        fail "flag path exists but is not a file: $FLAG; nothing changed"
    else
        FLAG_STATE=absent
    fi
}
remount_ro() {
    if mount -ur "$APP"; then
        say 'APP_REMOUNT_RO=OK'
        return 0
    fi
    say 'CRITICAL=APP_REMOUNT_RO_FAILED; photograph this screen and keep the log'
    return 1
}

[ -d "$DIR" ] || { echo "NAV_SDTEST: RESULT=FAILED SD folder missing: $DIR"; exit 1; }
MISSING=
for CMD in cat ls mount rm sync; do
    have "$CMD" || MISSING="$MISSING $CMD"
done
[ -x "$SHA" ] || MISSING="$MISSING sha1sum"
[ -z "$MISSING" ] || { echo "NAV_SDTEST: RESULT=FAILED missing command:$MISSING; nothing written"; exit 1; }
# The card is mounted read-only when M.I.B. starts this script: remount the SD card only.
PROBE="$DIR/.probe-$$"
if ! (echo NAV_SD_TEST > "$PROBE") 2>/dev/null; then
    echo 'NAV_SDTEST: SD card is read-only; remounting the SD card only'
    mount -uw "$SD/" || { echo 'NAV_SDTEST: RESULT=FAILED SD remount failed; nothing changed on the unit'; exit 1; }
fi
(echo NAV_SD_TEST > "$PROBE") && [ "$(cat "$PROBE")" = NAV_SD_TEST ] && rm "$PROBE" || {
    echo 'NAV_SDTEST: RESULT=FAILED SD card not writable; nothing changed on the unit'
    exit 1
}
echo 'NAV_SDTEST: --- SESSION BEGIN ---' >> "$LOG" || { echo 'NAV_SDTEST: RESULT=FAILED cannot write log; nothing changed on the unit'; exit 1; }

MODE=check
[ ! -e "$DIR/ENABLE_NAV_SDTEST" ] || MODE=enable
if [ -e "$DIR/DISABLE_NAV_SDTEST" ]; then
    [ "$MODE" = check ] || fail 'both markers present; delete one on the PC; nothing changed on the unit'
    MODE=disable
fi
say "MODE=$MODE"
check_firmware
flag_state
say "FLAG=$FLAG_STATE"

if [ "$MODE" = disable ]; then
    # Removing the flag is the way back, so an unreadable firmware string or a damaged SD tree does not block it.
    [ "$FIRMWARE_STATE" = ok ] || say 'WARNING firmware not verified; removing the flag anyway'
    if [ "$FLAG_STATE" = absent ]; then
        sync
        say 'RESULT=DISABLED flag was already absent; nothing written on the unit'
        exit 0
    fi
    mount -uw "$APP" || fail 'cannot remount application writable; flag still present'
    rm "$FLAG"
    sync
    if [ -e "$FLAG" ]; then
        remount_ro
        fail 'flag could not be removed'
    fi
    remount_ro || fail 'flag removed, but application left writable'
    sync
    say 'RESULT=DISABLED flag removed and verified; restart the unit'
    exit 0
fi

[ "$FIRMWARE_STATE" = ok ] || fail 'firmware not verified; nothing changed on the unit'
[ -d "$APP/navigation" ] || fail "navigation folder missing: $APP/navigation; nothing changed"
verify_tree
check_iso
[ "$LOG_BROKEN" = 0 ] || fail 'log could not be written; nothing changed on the unit'

if [ "$MODE" = check ]; then
    sync
    say "RESULT=CHECK_OK SD tree and unit verified; flag=$FLAG_STATE; nothing written on the unit"
    exit 0
fi
if [ "$FLAG_STATE" = present ]; then
    sync
    say 'RESULT=ENABLED flag was already present; nothing written on the unit'
    exit 0
fi
mount -uw "$APP" || fail 'cannot remount application writable; flag not created'
cat /dev/null > "$FLAG"
sync
if [ ! -f "$FLAG" ]; then
    remount_ro
    fail 'flag was not created'
fi
if ! remount_ro; then
    fail 'flag created, but application left writable'
fi
sync
say 'RESULT=ENABLED flag created and verified; restart the unit with this card inserted'
exit 0
