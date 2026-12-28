#!/bin/sh
# Copies the unit's current start animation to the SD card. The unit is only read:
# every write, rename and delete in this file is under $DIR on the SD card.
# The unit's shell is ksh: do not name functions after its aliases (hash, type, stop, r, ...).
PATH=/proc/boot:/bin:/usr/bin:/usr/sbin:/sbin:/mnt/app/media/gracenote/bin:/mnt/app/armle/bin:/mnt/app/armle/sbin:/mnt/app/armle/usr/bin:/mnt/app/armle/usr/sbin
export PATH
SD=/net/mmx/fs/sda0
APP=/net/mmx/mnt/app
PERSIST=/net/mmx/mnt/persist
PLAIN_PERSIST=/mnt/persist
SHA=/net/rcc/usr/bin/sha1sum
DIR="$SD/mod/neoui/splash"
LOG="$DIR/splash_backup.log"
PC="$APP/eso/bin/apps/pc"
FACTORY="$APP/eso/hmi/splashscreen"
LOG_BROKEN=0

say() {
    echo "SPLASH_BACKUP: $*"
    echo "SPLASH_BACKUP: $*" >> "$LOG" || LOG_BROKEN=1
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

[ -d "$DIR" ] || { echo "SPLASH_BACKUP: RESULT=FAILED SD folder missing: $DIR"; exit 1; }
# The card is mounted read-only when M.I.B. starts this script (seen on the car), so
# remount the SD card only, the same way the installer launcher does.
PROBE="$DIR/.probe-$$"
if ! (echo SPLASH_SD_TEST > "$PROBE") 2>/dev/null; then
    echo 'SPLASH_BACKUP: SD card is read-only; remounting the SD card only'
    mount -uw "$SD/" || { echo 'SPLASH_BACKUP: RESULT=FAILED SD remount failed; nothing copied'; exit 1; }
fi
(echo SPLASH_SD_TEST > "$PROBE") && [ "$(cat "$PROBE")" = SPLASH_SD_TEST ] && rm "$PROBE" && echo 'SPLASH_BACKUP: --- SESSION BEGIN ---' >> "$LOG" || {
    echo 'SPLASH_BACKUP: RESULT=FAILED SD card not writable; nothing copied'
    exit 1
}
MISSING=
for CMD in on awk wc ls cp mv rm cat sync mount; do
    command -v "$CMD" >/dev/null 2>&1 || MISSING="$MISSING $CMD"
done
[ -z "$MISSING" ] || fail "missing command:$MISSING"
[ -x "$SHA" ] || fail 'SHA1 utility missing'
check_firmware

record_listing "$FACTORY"
record_listing "$PERSIST/var"

WARNING=
if [ -f "$PERSIST/var/splash.canim" ]; then
    backup "$PERSIST/var/splash.canim" splash .canim
    MAIN=$DEST
else
    say "NOT_FOUND=$PERSIST/var/splash.canim"
    record_listing "$PERSIST"
    record_listing "$PLAIN_PERSIST/var"
    [ -f "$PLAIN_PERSIST/var/splash.canim" ] || fail 'splash.canim not found on either path; see listings in the log'
    # The plain path is the filesystem of the processor running this script, not surely MMX.
    backup "$PLAIN_PERSIST/var/splash.canim" splash_plainpath .canim
    MAIN=$DEST
    WARNING=' WARNING=taken from plain path, not confirmed to be the MMX file'
fi

if [ -f "$FACTORY/StartupImageConfig.txt" ]; then
    backup "$FACTORY/StartupImageConfig.txt" StartupImageConfig .txt
else
    say "CONFIG_NOT_FOUND=$FACTORY/StartupImageConfig.txt"
fi

sync || fail 'final sync failed'
[ "$LOG_BROKEN" = 0 ] || fail 'log could not be written completely'
say "RESULT=OK splash backup verified: $MAIN$WARNING"
sync || { echo 'SPLASH_BACKUP: RESULT=FAILED sync of the result line failed'; exit 1; }
exit 0
