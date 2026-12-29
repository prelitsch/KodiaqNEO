#!/bin/sh
# Read-only probe: where does navigation take its map and POI badges from?
# The unit is only read. Every write, copy and delete is under $DIR on the SD card,
# and only the SD card is remounted.
# The unit's shell is ksh: do not name functions after its aliases (hash, type, stop, r, ...).
PATH=/proc/boot:/bin:/usr/bin:/usr/sbin:/sbin:/mnt/app/media/gracenote/bin:/mnt/app/armle/bin:/mnt/app/armle/sbin:/mnt/app/armle/usr/bin:/mnt/app/armle/usr/sbin
export PATH
SD=/net/mmx/fs/sda0
MMX=/net/mmx
SHA=/net/rcc/usr/bin/sha1sum
DIR="$SD/mod/neoui/navprobe"
APP=$MMX/mnt/app
NAV=$APP/navigation
REGION=$NAV/resources/app/sk/eu
ISO=$NAV/resources/iso/sk/eu
NAVDB=$MMX/mnt/navdb
STYLES=$NAVDB/database/eu/mapStyles
GECACHE=$MMX/mnt/gecache
PC=$APP/eso/bin/apps/pc
ORIG_CFF=7ddc1c0545b4077cb904c26b57302925ea10360e
V6_CFF=aa4a8c6e0fdaad82d43e3d1baa65ddaebfa9a5c3
ORIG_CONFIG=86d6bb32c04043f96cc8d711e1b5c19b42817e32
MAX_FILE_KB=30720
MAX_TOTAL_KB=81920
# Walks end at this many seconds of script runtime.
DEADLINE=420
NL='
'
LOG=
LOG_BROKEN=0
COPIED_KB=0
COPIES=0
COPIED_SHAS=' '
SUMMARY=
WARNINGS=0

note() {
    echo "$*" >> "$LOG" || LOG_BROKEN=1
}
say() {
    echo "NAV_PROBE: $*"
    note "NAV_PROBE: $*"
}
warn() {
    WARNINGS=$((WARNINGS+1))
    say "WARNING $*"
}
fail() {
    say "RESULT=FAILED $*"
    sync
    exit 1
}
have() {
    command -v "$1" >/dev/null 2>&1
}
# Sets FILE_SHA; UNAVAILABLE when the tool is missing or the file cannot be read.
file_sha1() {
    FILE_SHA=UNAVAILABLE
    [ -x "$SHA" ] || return 1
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
# Command output goes to the log only; a failing command is recorded, not fatal.
record_output() {
    note "OUTPUT_BEGIN $*"
    OUT=$("$@" 2>&1) || note "OUTPUT_UNAVAILABLE $*"
    note "$OUT"
    note "OUTPUT_END $*"
}
record_text() {
    file_bytes "$1" || return 0
    if [ "$FILE_BYTES" -le 4096 ]; then
        record_output cat "$1"
    fi
}
# copy_file SOURCE: verified copy to the SD card, skipped when identical content was already taken.
copy_file() {
    SRC=$1
    file_bytes "$SRC" || { warn "cannot size $SRC; not copied"; return 1; }
    KB=$(( FILE_BYTES / 1024 + 1 ))
    if [ "$KB" -gt "$MAX_FILE_KB" ] || [ $(( COPIED_KB + KB )) -gt "$MAX_TOTAL_KB" ] || [ "$COPIES" -ge 200 ]; then
        say "NOT_COPIED_LIMIT $SRC BYTES=$FILE_BYTES"
        return 0
    fi
    if [ "$KB" -ge "$SD_FREE_KB" ]; then
        say "NOT_COPIED_SD_SPACE $SRC BYTES=$FILE_BYTES"
        return 0
    fi
    file_sha1 "$SRC"
    case "$COPIED_SHAS" in
        *" $FILE_SHA "*) note "SAME_CONTENT_ALREADY_COPIED $SRC SHA1=$FILE_SHA"; return 0 ;;
    esac
    SRC_SHA=$FILE_SHA
    DEST="$OUTDIR/files/$((COPIES+1))_${SRC##*/}"
    cp "$SRC" "$DEST" || { rm -f "$DEST"; warn "copy failed: $SRC"; return 1; }
    file_sha1 "$DEST"
    if [ "$FILE_SHA" != "$SRC_SHA" ]; then
        rm -f "$DEST"
        warn "copy of $SRC does not match; removed"
        return 1
    fi
    COPIES=$((COPIES+1))
    COPIED_KB=$((COPIED_KB+KB))
    if [ "$SRC_SHA" != UNAVAILABLE ]; then
        COPIED_SHAS="$COPIED_SHAS$SRC_SHA "
    fi
    say "COPIED=${DEST##*/} FROM=$SRC BYTES=$FILE_BYTES SHA1=$SRC_SHA"
}
# Version of a resource folder: first line of its version-cfg.txt.
folder_version() {
    VERSION=none
    if [ -f "$1/version-cfg.txt" ]; then
        VERSION=$(cat "$1/version-cfg.txt" 2>/dev/null) || VERSION=unreadable
        VERSION=${VERSION%%"$NL"*}
    fi
}
report_images() {
    file_bytes "$1"
    file_sha1 "$1"
    folder_version "${1%/*}"
    case "$FILE_SHA" in
        "$ORIG_CFF") KIND=original ;;
        "$V6_CFF") KIND=neoui_v6 ;;
        UNAVAILABLE) KIND=unknown ;;
        *) KIND=other ;;
    esac
    say "IMAGES=$1 BYTES=$FILE_BYTES SHA1=$FILE_SHA KIND=$KIND FOLDER_VERSION=$VERSION"
    SUMMARY="${SUMMARY}SUMMARY_IMAGES=$1 KIND=$KIND SHA1=$FILE_SHA FOLDER_VERSION=$VERSION$NL"
}
report_file() {
    file_bytes "$1"
    case "${1##*/}" in
        resourceConfig*|resourceconfig*|*.iso)
            if [ -n "$FILE_BYTES" ] && [ "$FILE_BYTES" -le 52428800 ]; then
                file_sha1 "$1"
            else
                FILE_SHA=not_hashed_large
            fi ;;
        *) FILE_SHA=not_hashed ;;
    esac
    say "FOUND=$1 BYTES=$FILE_BYTES SHA1=$FILE_SHA"
}
# found FILE: called for each name of interest.
found() {
    case "${1##*/}" in
        images.cff|IMAGES.CFF)
            report_images "$1"
            # Regional archives of the application partition are already in the PC firmware copy.
            case "$1" in
                "$NAV"/resources/app/*) ;;
                *) if [ "$KIND" != original ] && [ "$KIND" != neoui_v6 ]; then copy_file "$1"; fi ;;
            esac ;;
        resourceConfig*|resourceconfig*)
            report_file "$1"
            case "$1" in
                "$NAV"/resources/app/*) ;;
                *) if [ "$FILE_SHA" != "$ORIG_CONFIG" ]; then copy_file "$1"; fi ;;
            esac ;;
        version-cfg.txt)
            report_file "$1"
            record_text "$1"
            case "$1" in
                "$NAV"/resources/app/*) ;;
                *) copy_file "$1" ;;
            esac ;;
        LoadStylesFromSDCard|navigation_styles*)
            report_file "$1" ;;
        *)
            report_file "$1" ;;
    esac
}
# walk ROOT MAXDEPTH MODE LIMIT: breadth first, never follows symlinks.
# MODE list records every directory and copies small text files; names only records directories;
# match only reports names of interest.
walk() {
    W_ROOT=$1
    W_MAX=$2
    W_MODE=$3
    W_LIMIT=$4
    W_COUNT=0
    if [ ! -d "$W_ROOT" ]; then
        say "WALK_MISSING $W_ROOT"
        return 0
    fi
    say "WALK $W_ROOT"
    set -- "0:$W_ROOT"
    while [ $# -gt 0 ]; do
        W_DEPTH=${1%%:*}
        W_DIR=${1#*:}
        shift
        if [ "${SECONDS:-0}" -ge "$DEADLINE" ]; then
            warn "time budget reached in $W_ROOT; walk incomplete"
            return 0
        fi
        if [ "$W_MODE" != match ]; then
            record_output ls -la "$W_DIR"
        fi
        for W_ENTRY in "$W_DIR"/* "$W_DIR"/.[!.]*; do
            [ -e "$W_ENTRY" ] || [ -L "$W_ENTRY" ] || continue
            W_COUNT=$((W_COUNT+1))
            if [ "$W_COUNT" -gt "$W_LIMIT" ]; then
                warn "entry limit $W_LIMIT reached in $W_ROOT; walk incomplete"
                return 0
            fi
            W_NAME=${W_ENTRY##*/}
            if [ -L "$W_ENTRY" ]; then
                case "$W_NAME" in
                    *.cff|*.iso|resource*|*avigation*|mapStyles|version-cfg.txt|sk|app|eu)
                        record_output ls -ld "$W_ENTRY" ;;
                esac
                case "$W_ENTRY" in
                    "$NAV"/*) record_output ls -ld "$W_ENTRY" ;;
                esac
                continue
            fi
            if [ -d "$W_ENTRY" ]; then
                # These trees have their own walk.
                for W_OWN in "$NAV" "$ISO" "$STYLES"; do
                    [ "$W_ENTRY" != "$W_OWN" ] || continue 2
                done
                case "$W_NAME" in
                    speech*|.boot|sr|eggnog|truffles|Presse) continue ;;
                    mapStyles|navigation_styles*) say "DIRECTORY=$W_ENTRY" ;;
                esac
                if [ "$W_DEPTH" -lt "$W_MAX" ]; then
                    set -- "$@" "$((W_DEPTH+1)):$W_ENTRY"
                fi
                continue
            fi
            case "$W_NAME" in
                *.cff|*.CFF|*.iso|resourceConfig*|resourceconfig*|version-cfg.txt|navigation_styles*|LoadStylesFromSDCard)
                    case "$W_NAME" in
                        speech*) ;;
                        *) found "$W_ENTRY" ;;
                    esac ;;
                *.txt|*.xml|*.ini|*.cfg|*.conf|*.json)
                    if [ "$W_MODE" = list ]; then
                        file_bytes "$W_ENTRY" && [ "$FILE_BYTES" -le 1048576 ] && copy_file "$W_ENTRY"
                    fi ;;
            esac
        done
    done
    return 0
}
# Persisted navigation settings can name the resource folder in use. Only path fragments are
# logged; the files are not copied because they may hold destinations or route data.
record_cache_paths() {
    have awk || return 0
    for BLOB in "$GECACHE"/navigation/* "$GECACHE"/navigation/*/*; do
        [ -f "$BLOB" ] && [ ! -L "$BLOB" ] || continue
        file_bytes "$BLOB" || continue
        [ "$FILE_BYTES" -le 65536 ] || continue
        PATHS=$(awk '{ s=$0; while (match(s, /\/(navigation|mnt\/app\/navigation|mnt\/navdb|fs\/sd[ab]0)[A-Za-z0-9_\/.-]*/)) { p=substr(s,RSTART,RLENGTH); if (p ~ /resources|mapStyles|fs\/sd/) print p; s=substr(s,RSTART+RLENGTH) } }' "$BLOB" 2>/dev/null)
        if [ -n "$PATHS" ]; then
            say "CACHED_PATH_IN=$BLOB"
            say "$PATHS"
        fi
    done
}
record_processes() {
    if ! have awk || ! have on; then
        say 'PROCESS_FILES=UNAVAILABLE missing awk or on'
        return 0
    fi
    FDS=$(on -f mmx pidin fds 2>/dev/null) || { say 'PROCESS_FILES=UNAVAILABLE pidin failed'; return 0; }
    OPEN=$(echo "$FDS" | awk '
        /^ *[0-9]+ +[^ 0-9]/ { proc=$0 }
        /\.cff|resourceConfig|mapStyles|navigation_styles|navigation\/resources/ && !/speech/ {
            if (proc != last) { print proc; last=proc }
            print
        }')
    if [ -n "$OPEN" ]; then
        note "PROCESS_FILES_BEGIN$NL$OPEN${NL}PROCESS_FILES_END"
        say 'PROCESS_FILES=recorded'
    else
        say 'PROCESS_FILES=no navigation resource file seen open'
    fi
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

[ -d "$DIR" ] || { echo "NAV_PROBE: RESULT=FAILED SD folder missing: $DIR"; exit 1; }
MISSING=
for CMD in cat cp ls mkdir rm sync; do
    have "$CMD" || MISSING="$MISSING $CMD"
done
[ -z "$MISSING" ] || { echo "NAV_PROBE: RESULT=FAILED missing command:$MISSING; nothing written"; exit 1; }
# The card is mounted read-only when M.I.B. starts this script: remount the SD card only.
PROBE="$DIR/.probe-$$"
if ! (echo NAV_SD_TEST > "$PROBE") 2>/dev/null; then
    echo 'NAV_PROBE: SD card is read-only; remounting the SD card only'
    have mount || { echo 'NAV_PROBE: RESULT=FAILED mount missing'; exit 1; }
    mount -uw "$SD/" || { echo 'NAV_PROBE: RESULT=FAILED SD remount failed'; exit 1; }
fi
(echo NAV_SD_TEST > "$PROBE") && [ "$(cat "$PROBE")" = NAV_SD_TEST ] && rm "$PROBE" || {
    echo 'NAV_PROBE: RESULT=FAILED SD card not writable'
    exit 1
}
N=1
while [ -e "$DIR/results_$N" ]; do
    N=$((N+1))
done
OUTDIR="$DIR/results_$N"
mkdir -p "$OUTDIR/files" || { echo 'NAV_PROBE: RESULT=FAILED cannot create results folder'; exit 1; }
LOG="$OUTDIR/probe.log"
echo 'NAV_PROBE: --- SESSION BEGIN ---' > "$LOG" || { echo 'NAV_PROBE: RESULT=FAILED cannot write log'; exit 1; }
say "RESULTS=$OUTDIR"
say 'Reading only. Allow up to 10 minutes; wait for RESULT=.'

check_firmware
# Free KB on the SD card: the field before the percentage on the /dev row (QNX df).
SD_FREE_KB=
if have df && have awk; then
    SD_FREE_KB=$(df -k "$SD" | awk '$1 ~ /^\/dev\// && !done { for (i = 2; i <= NF; i++) if ($i ~ /%$/) { print $(i-1); done = 1; break } }')
fi
case "$SD_FREE_KB" in
    ''|*[!0-9]*) warn 'SD free space unknown; copies limited by the fixed caps only'; SD_FREE_KB=999999999 ;;
    *) say "SD_FREE_KB=$SD_FREE_KB"
       # Keep 20 MB free for the log.
       SD_FREE_KB=$((SD_FREE_KB-20480)) ;;
esac

say 'STEP=mounts'
if have on; then record_output on -f mmx mount; fi
if have mount; then record_output mount; fi
if have df; then record_output df -k "$APP"; record_output df -k "$NAVDB"; fi
record_output ls -ld $MMX/navigation /navigation "$NAV" "$NAV/resources" "$NAV/resources/app" "$NAV/resources/iso" "$NAV/resources/iso/sk" "$ISO" "$STYLES" "$GECACHE/navigation"
for FLAG in "$NAV/LoadStylesFromSDCard" $MMX/fs/sda0/version-cfg.txt $MMX/fs/sdb0/version-cfg.txt; do
    if [ -e "$FLAG" ]; then say "FLAG_PRESENT=$FLAG"; else say "FLAG_ABSENT=$FLAG"; fi
done

say 'STEP=running processes'
record_processes

say 'STEP=installed application files'
record_output ls -la "$REGION"
if [ -f "$REGION/images.cff" ]; then report_images "$REGION/images.cff"; else warn "missing $REGION/images.cff"; fi
if [ -f "$REGION/resourceConfig.xml" ]; then report_file "$REGION/resourceConfig.xml"; else warn "missing $REGION/resourceConfig.xml"; fi
record_text "$REGION/revision.txt"
record_text "$REGION/version-cfg.txt"

say 'STEP=mounted map style image'
walk "$ISO" 6 list 1500
say 'STEP=map style folder on navdb'
walk "$STYLES" 3 list 300

say 'STEP=navigation caches'
record_output ls -la "$GECACHE"
walk "$GECACHE/navigation" 2 names 300
record_cache_paths

say 'STEP=search for other copies'
walk "$NAV" 7 match 6000
walk "$APP" 4 match 6000
walk $MMX/mnt/system 5 match 3000
walk $MMX/mnt/persist 5 match 3000
walk "$NAVDB" 4 match 6000
walk $MMX/mnt/ota 3 match 2000

note "$SUMMARY"
echo "$SUMMARY"
say "COPIES=$COPIES COPIED_KB=$COPIED_KB WARNINGS=$WARNINGS SECONDS=${SECONDS:-unknown}"
sync || fail 'final sync failed'
[ "$LOG_BROKEN" = 0 ] || fail 'log could not be written completely'
say "RESULT=OK navigation probe finished: $LOG"
sync || { echo 'NAV_PROBE: RESULT=FAILED sync of the result line failed'; exit 1; }
exit 0
