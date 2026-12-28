#!/bin/sh
# Copies the unit's navigation image archive (sk/eu images.cff) and resourceConfig.xml
# to the SD card. The unit is only read: every write, rename and delete in this file is under $DIR on the SD card.
# The unit's shell is ksh: do not name functions after its aliases (hash, type, stop, r, ...).
PATH=/proc/boot:/bin:/usr/bin:/usr/sbin:/sbin:/mnt/app/media/gracenote/bin:/mnt/app/armle/bin:/mnt/app/armle/sbin:/mnt/app/armle/usr/bin:/mnt/app/armle/usr/sbin
export PATH
SD=/net/mmx/fs/sda0
APP=/net/mmx/mnt/app
SHA=/net/rcc/usr/bin/sha1sum
DIR="$SD/mod/neoui/nav"
LOG="$DIR/nav_backup.log"
PC="$APP/eso/bin/apps/pc"
NAV="$APP/navigation"
REGIONS="$NAV/resources/app/sk"
REGION="$REGIONS/eu"
EXTRACT_SHA=7ddc1c0545b4077cb904c26b57302925ea10360e
LOG_BROKEN=0

say() {
    echo "NAV_BACKUP: $*"
    echo "NAV_BACKUP: $*" >> "$LOG" || LOG_BROKEN=1
}
fail() {
    say "RESULT=FAILED $*"
    sync
    exit 1
}
file_sha1() {
    HASH_LINE=$("$SHA" "$1") || return 1
    echo "$HASH_LINE" | awk 'NR==1 && length($1)==40 && $1 !~ /[^0-9a-f]/ {v=$1;ok=1} END {if(NR!=1||!ok) exit 1; print v}'
}
file_size() {
    SIZE_LINE=$(wc -c < "$1") || return 1
    echo "$SIZE_LINE" | awk 'NF==1 && $1~/^[0-9]+$/ {v=$1;ok=1} END {if(NR!=1||!ok)exit 1;print v}'
}
# Listings are diagnostic only; a missing directory is recorded, not fatal.
record_listing() {
    say "LISTING_BEGIN $1"
    LISTING=$(ls -la "$1" 2>&1) || say "LISTING_UNAVAILABLE $1"
    echo "$LISTING"
    echo "$LISTING" >> "$LOG" || LOG_BROKEN=1
    say "LISTING_END $1"
}
first_word() {
    echo "$1" | awk 'NF {if(NF!=1||++n!=1){bad=1} v=$1} END {if(bad||n!=1)exit 1; print v}'
}
# Diagnostic only: run a read-only command and keep its output in the log.
record_output() {
    say "OUTPUT_BEGIN $*"
    OUT=$("$@" 2>&1) || say "OUTPUT_UNAVAILABLE $*"
    echo "$OUT"
    echo "$OUT" >> "$LOG" || LOG_BROKEN=1
    say "OUTPUT_END $*"
}
# Available KB on the SD card: the field before the percentage on the /dev row (QNX df).
sd_free_kb() {
    df -k "$SD" | awk '$1 ~ /^\/dev\// && !done { for (i = 2; i <= NF; i++) if ($i ~ /%$/) { print $(i-1); done = 1; break } }'
}
check_firmware() {
    [ -f "$PC" ] && [ -x "$PC" ] || fail 'firmware reader missing; nothing copied'
    TRAIN=$(on -f mmx "$PC" s:30:1966084) || fail 'firmware reader failed; nothing copied'
    MU=$(on -f mmx "$PC" s:30:1966083) || fail 'MU reader failed; nothing copied'
    TRAIN=$(first_word "$TRAIN") || fail 'unreadable firmware value; nothing copied'
    MU=$(first_word "$MU") || fail 'unreadable MU value; nothing copied'
    say "FIRMWARE=$TRAIN MU=$MU"
    [ "$TRAIN" = MHI2_ER_SKG13_P4526 ] && [ "$MU" = 1440 ] || fail 'unsupported firmware/MU; nothing copied'
}
# backup SOURCE NAME SUFFIX: keeps every earlier copy; an identical one is reused.
backup() {
    SRC=$1
    SRC_SHA=$(file_sha1 "$SRC") || fail "cannot hash source $SRC"
    SRC_BYTES=$(file_size "$SRC") || fail "cannot size source $SRC"
    say "SOURCE=$SRC SHA1=$SRC_SHA BYTES=$SRC_BYTES"
    N=1
    DEST="$DIR/$2$3"
    while [ -e "$DEST" ] || [ -L "$DEST" ]; do
        if [ -f "$DEST" ] && [ ! -L "$DEST" ]; then
            OLD_SHA=$(file_sha1 "$DEST") || fail "cannot hash existing backup $DEST"
            OLD_BYTES=$(file_size "$DEST") || fail "cannot size existing backup $DEST"
            if [ "$OLD_SHA" = "$SRC_SHA" ] && [ "$OLD_BYTES" = "$SRC_BYTES" ]; then
                say "BACKUP=$DEST SHA1=$OLD_SHA BYTES=$OLD_BYTES VERIFIED already present, not rewritten"
                return 0
            fi
            say "KEPT_DIFFERENT_BACKUP=$DEST SHA1=$OLD_SHA BYTES=$OLD_BYTES"
        fi
        N=$((N+1))
        [ "$N" -le 50 ] || fail "too many existing backups of $2$3"
        DEST="$DIR/$2_$N$3"
    done
    PART="$DEST.partial"
    P=1
    while [ -e "$PART" ] || [ -L "$PART" ]; do
        P=$((P+1))
        [ "$P" -le 50 ] || fail "too many leftover partial files for $DEST"
        PART="$DEST.partial$P"
    done
    cp "$SRC" "$PART" || { rm -f "$PART"; fail "copy to SD failed: $SRC"; }
    sync || fail "sync failed after copy; unverified file left at $PART"
    COPY_SHA=$(file_sha1 "$PART") || { rm -f "$PART"; fail "cannot hash SD copy of $SRC"; }
    COPY_BYTES=$(file_size "$PART") || { rm -f "$PART"; fail "cannot size SD copy of $SRC"; }
    AFTER_SHA=$(file_sha1 "$SRC") || { rm -f "$PART"; fail "cannot re-hash source $SRC"; }
    [ "$COPY_SHA" = "$SRC_SHA" ] && [ "$COPY_BYTES" = "$SRC_BYTES" ] && [ "$AFTER_SHA" = "$SRC_SHA" ] || {
        rm -f "$PART"
        fail "hash mismatch for $SRC: source=$SRC_SHA copy=$COPY_SHA source_after=$AFTER_SHA"
    }
    mv "$PART" "$DEST" || fail "cannot rename verified copy $PART"
    sync || fail "sync failed after rename of $DEST"
    say "BACKUP=$DEST SHA1=$COPY_SHA BYTES=$COPY_BYTES VERIFIED"
}

[ -d "$DIR" ] || { echo "NAV_BACKUP: RESULT=FAILED SD folder missing: $DIR"; exit 1; }
# The card is mounted read-only when M.I.B. starts this script (seen on the car), so
# remount the SD card only, the same way the installer launcher does.
PROBE="$DIR/.probe-$$"
if ! (echo NAV_SD_TEST > "$PROBE") 2>/dev/null; then
    echo 'NAV_BACKUP: SD card is read-only; remounting the SD card only'
    mount -uw "$SD/" || { echo 'NAV_BACKUP: RESULT=FAILED SD remount failed; nothing copied'; exit 1; }
fi
(echo NAV_SD_TEST > "$PROBE") && [ "$(cat "$PROBE")" = NAV_SD_TEST ] && rm "$PROBE" && echo 'NAV_BACKUP: --- SESSION BEGIN ---' >> "$LOG" || {
    echo 'NAV_BACKUP: RESULT=FAILED SD card not writable; nothing copied'
    exit 1
}
MISSING=
for CMD in on awk wc ls cp mv rm cat sync mount df; do
    command -v "$CMD" >/dev/null 2>&1 || MISSING="$MISSING $CMD"
done
[ -z "$MISSING" ] || fail "missing command:$MISSING"
[ -x "$SHA" ] || fail 'SHA1 utility missing'
check_firmware

record_listing "$REGIONS"
record_listing "$REGION"
record_output ls -ld "$NAV" /mnt/app/navigation /navigation
record_output df -k "$APP"
record_output df -k "$SD"
record_output mount
for INFO in "$REGION/revision.txt" "$REGION/version-cfg.txt" "$NAV/Navigation_version.txt"; do
    [ -f "$INFO" ] && record_output cat "$INFO"
done

if [ ! -f "$REGION/images.cff" ] || [ ! -f "$REGION/resourceConfig.xml" ]; then
    record_listing "$NAV"
    record_listing "$NAV/resources/app"
    fail "navigation files not found under $REGION; see listings in the log"
fi
IMAGE_BYTES=$(file_size "$REGION/images.cff") || fail 'cannot size images.cff'
CONFIG_BYTES=$(file_size "$REGION/resourceConfig.xml") || fail 'cannot size resourceConfig.xml'
NEED_KB=$(( (IMAGE_BYTES + CONFIG_BYTES) / 1024 + 10240 ))
FREE_KB=$(sd_free_kb)
case "$FREE_KB" in
    ''|*[!0-9]*) say "SD_FREE=UNKNOWN NEED_KB=$NEED_KB (every copy is still verified)" ;;
    *) say "SD_FREE_KB=$FREE_KB NEED_KB=$NEED_KB"
       [ "$FREE_KB" -ge "$NEED_KB" ] || fail 'not enough free space on the SD card; nothing copied' ;;
esac

backup "$REGION/images.cff" images .cff
MAIN=$DEST
if [ "$SRC_SHA" = "$EXTRACT_SHA" ]; then
    say 'MATCHES_FIRMWARE_EXTRACT=yes'
else
    say 'MATCHES_FIRMWARE_EXTRACT=no (the car differs from the PC copy; rebuild from this backup)'
fi
backup "$REGION/resourceConfig.xml" resourceConfig .xml

sync || fail 'final sync failed'
[ "$LOG_BROKEN" = 0 ] || fail 'log could not be written completely'
say "RESULT=OK navigation backup verified: $MAIN"
sync || { echo 'NAV_BACKUP: RESULT=FAILED sync of the result line failed'; exit 1; }
exit 0
