#!/bin/sh
# Read-only copy of the SK_EU map style image and the mapStyles metadata to the SD card.
# The unit is only read. Every write and delete is under $DIR on the SD card,
# and only the SD card is remounted.
# The unit's shell is ksh: do not name functions after its aliases (hash, type, stop, r, ...).
PATH=/proc/boot:/bin:/usr/bin:/usr/sbin:/sbin:/mnt/app/media/gracenote/bin:/mnt/app/armle/bin:/mnt/app/armle/sbin:/mnt/app/armle/usr/bin:/mnt/app/armle/usr/sbin
export PATH
SD=/net/mmx/fs/sda0
MMX=/net/mmx
SHA=/net/rcc/usr/bin/sha1sum
DIR="$SD/mod/neoui/navcopy"
PC=$MMX/mnt/app/eso/bin/apps/pc
STYLES=$MMX/mnt/navdb/database/eu/mapStyles
ISO_NAME=3/navigation_styles_SK_EU.iso
# Seen by the navigation probe; a different value is reported, the file is still copied.
ISO_SHA=bfec02e6e77596ed7924d6a6df22b98bd268d30e
FILES="$ISO_NAME 3/navigation_styles_SK_EU.txt content.pkg content.sig hashes.txt"
TOTAL=5
LOG=
LOG_BROKEN=0
ERRORS=0
WARNINGS=0

note() {
    echo "$*" >> "$LOG" || LOG_BROKEN=1
}
say() {
    echo "NAV_COPY: $*"
    note "NAV_COPY: $*"
}
warn() {
    WARNINGS=$((WARNINGS+1))
    say "WARNING $*"
}
problem() {
    ERRORS=$((ERRORS+1))
    say "ERROR $*"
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
# Sets FILE_BYTES from the ls -l size column, without reading the file.
file_bytes() {
    FILE_BYTES=
    SIZE_LINE=$(ls -ld "$1" 2>/dev/null) || return 1
    set -f
    set -- $SIZE_LINE
    set +f
    case "$5" in
        ''|*[!0-9]*) return 1 ;;
    esac
    FILE_BYTES=$5
}
# copy_file NAME: copy $STYLES/NAME to the results folder and compare SHA1.
copy_file() {
    SRC="$STYLES/$1"
    DEST="$OUTDIR/mapStyles/$1"
    if [ ! -f "$SRC" ]; then
        problem "missing on the unit: $SRC"
        return 1
    fi
    file_bytes "$SRC" || { problem "cannot size $SRC"; return 1; }
    BYTES=$FILE_BYTES
    file_sha1 "$SRC" || { problem "cannot hash $SRC"; return 1; }
    SRC_SHA=$FILE_SHA
    if [ "$1" = "$ISO_NAME" ] && [ "$SRC_SHA" != "$ISO_SHA" ]; then
        warn "ISO differs from the probe run: SHA1=$SRC_SHA expected=$ISO_SHA"
    fi
    cp "$SRC" "$DEST" || { rm -f "$DEST"; problem "copy failed: $SRC"; return 1; }
    sync
    file_bytes "$DEST"
    if ! file_sha1 "$DEST" || [ "$FILE_SHA" != "$SRC_SHA" ] || [ "$FILE_BYTES" != "$BYTES" ]; then
        rm -f "$DEST"
        problem "copy of $SRC does not match; removed"
        return 1
    fi
    echo "$SRC_SHA  mapStyles/$1" >> "$OUTDIR/SHA1SUMS" || LOG_BROKEN=1
    say "VERIFIED=$1 BYTES=$BYTES SHA1=$SRC_SHA"
}
first_word() {
    set -f
    set -- $1
    set +f
    WORD=$1
    [ $# -eq 1 ]
}
check_firmware() {
    if [ ! -x "$PC" ] || ! have on; then
        warn 'firmware not verified: reader or on missing'
        return 0
    fi
    TRAIN=$(on -f mmx "$PC" s:30:1966084 2>/dev/null)
    MU=$(on -f mmx "$PC" s:30:1966083 2>/dev/null)
    if first_word "$TRAIN"; then TRAIN=$WORD; else TRAIN=unreadable; fi
    if first_word "$MU"; then MU=$WORD; else MU=unreadable; fi
    say "FIRMWARE=$TRAIN MU=$MU"
    if [ "$TRAIN" = unreadable ] || [ "$MU" = unreadable ]; then
        warn 'firmware not verified'
    elif [ "$TRAIN" != MHI2_ER_SKG13_P4526 ] || [ "$MU" != 1440 ]; then
        fail 'unsupported firmware/MU; nothing copied'
    fi
}

[ -d "$DIR" ] || { echo "NAV_COPY: RESULT=FAILED SD folder missing: $DIR"; exit 1; }
MISSING=
for CMD in awk cat cp df ls mkdir rm sync; do
    have "$CMD" || MISSING="$MISSING $CMD"
done
[ -x "$SHA" ] || MISSING="$MISSING sha1sum"
[ -z "$MISSING" ] || { echo "NAV_COPY: RESULT=FAILED missing command:$MISSING; nothing written"; exit 1; }
# The card is mounted read-only when M.I.B. starts this script: remount the SD card only.
PROBE="$DIR/.probe-$$"
if ! (echo NAV_SD_TEST > "$PROBE") 2>/dev/null; then
    echo 'NAV_COPY: SD card is read-only; remounting the SD card only'
    have mount || { echo 'NAV_COPY: RESULT=FAILED mount missing'; exit 1; }
    mount -uw "$SD/" || { echo 'NAV_COPY: RESULT=FAILED SD remount failed'; exit 1; }
fi
(echo NAV_SD_TEST > "$PROBE") && [ "$(cat "$PROBE")" = NAV_SD_TEST ] && rm "$PROBE" || {
    echo 'NAV_COPY: RESULT=FAILED SD card not writable'
    exit 1
}
N=1
while [ -e "$DIR/results_$N" ]; do
    N=$((N+1))
done
OUTDIR="$DIR/results_$N"
mkdir -p "$OUTDIR/mapStyles/3" || { echo 'NAV_COPY: RESULT=FAILED cannot create results folder'; exit 1; }
LOG="$OUTDIR/copy.log"
echo 'NAV_COPY: --- SESSION BEGIN ---' > "$LOG" || { echo 'NAV_COPY: RESULT=FAILED cannot write log'; exit 1; }
say "RESULTS=$OUTDIR"
say 'Reading the unit only. About 1 minute; wait for RESULT=.'

check_firmware

# Free KB on the SD card: the field before the percentage on the /dev row (QNX df).
SD_FREE_KB=$(df -k "$SD" | awk '$1 ~ /^\/dev\// && !done { for (i = 2; i <= NF; i++) if ($i ~ /%$/) { print $(i-1); done = 1; break } }')
case "$SD_FREE_KB" in
    ''|*[!0-9]*) fail 'cannot determine SD free space; nothing copied' ;;
esac
# 20 MB reserve on top of the files.
NEED_KB=20480
for NAME in $FILES; do
    if file_bytes "$STYLES/$NAME"; then
        NEED_KB=$((NEED_KB + FILE_BYTES / 1024 + 1))
    fi
done
say "SD_FREE_KB=$SD_FREE_KB NEED_KB=$NEED_KB"
[ "$SD_FREE_KB" -ge "$NEED_KB" ] || fail 'not enough free space on the SD card; nothing copied'

STEP=0
for NAME in $FILES; do
    STEP=$((STEP+1))
    say "STEP=$STEP/$TOTAL copying $NAME"
    copy_file "$NAME"
done

say "WARNINGS=$WARNINGS SECONDS=${SECONDS:-unknown}"
sync || fail 'final sync failed'
[ "$LOG_BROKEN" = 0 ] || fail 'log or SHA1SUMS could not be written completely'
[ "$ERRORS" = 0 ] || fail "$ERRORS of $TOTAL files not copied; see $LOG"
say "RESULT=OK $TOTAL files copied and verified: $OUTDIR"
sync || { echo 'NAV_COPY: RESULT=FAILED sync of the result line failed'; exit 1; }
exit 0
