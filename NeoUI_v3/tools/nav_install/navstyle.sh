#!/bin/sh
# Permanent navigation map style: replaces the application style folder resources/app/sk/eu.
# Usage: sh navstyle.sh [auto|check|install|restore]
#   auto (default) acts on the marker files in this folder:
#     no marker        check only, nothing is written on the unit
#     INSTALL_NAV_NOW  precheck, then install
#     RESTORE_NAV      precheck, then put the previous folder back
#   check    precheck of whatever the markers ask for; never writes on the unit
#   install  like auto, but fails unless INSTALL_NAV_NOW is present
#   restore  like auto, but fails unless RESTORE_NAV is present
# NAV_EXTRA_APP_KIB may name application space another installer still needs in the same run.
# The old folder is renamed, never deleted. The new folder is built beside the target and
# renamed into place, with version-cfg.txt copied last.
# The unit's shell is ksh: do not name functions after its aliases (hash, type, stop, r, ...).
PATH=/proc/boot:/bin:/usr/bin:/usr/sbin:/sbin:/mnt/app/media/gracenote/bin:/mnt/app/armle/bin:/mnt/app/armle/sbin:/mnt/app/armle/usr/bin:/mnt/app/armle/usr/sbin
export PATH
SD=/net/mmx/fs/sda0
MMX=/net/mmx
SHA=/net/rcc/usr/bin/sha1sum
DIR="$SD/mod/neoui/navstyle"
APP=$MMX/mnt/app
PC=$APP/eso/bin/apps/pc
NAV=$APP/navigation
TARGET=$NAV/resources/app/sk/eu
STAGE=$TARGET.neoui-stage
KEEP=$NAV/neoui_navstyle
FALLBACK=$KEEP/eu.before
REMOVED=$KEEP/eu.removed
SDFLAG=$NAV/LoadStylesFromSDCard
ISO=$MMX/mnt/navdb/database/eu/mapStyles/3/navigation_styles_SK_EU.iso
PAYLOAD="$DIR/payload"
BACKUP="$DIR/backup/eu"
LOG="$DIR/navstyle.log"
RELEASE_APPROVED=0
RELEASE_ID=@RELEASE_ID@
ISO_SHA=@ISO_SHA@
OLD_VERSION=@OLD_VERSION@
NEW_VERSION=@NEW_VERSION@
OLD_LIST="$DIR/old.sha1"
OLD_DIRLIST="$DIR/old.dirs"
NEW_LIST="$DIR/new.sha1"
NEW_DIRLIST="$DIR/new.dirs"
OLD_LIST_SHA=@OLD_LIST_SHA@
OLD_DIRLIST_SHA=@OLD_DIRLIST_SHA@
NEW_LIST_SHA=@NEW_LIST_SHA@
NEW_DIRLIST_SHA=@NEW_DIRLIST_SHA@
OLD_FILES=@OLD_FILES@
OLD_DIRS=@OLD_DIRS@
NEW_FILES=@NEW_FILES@
NEW_DIRS=@NEW_DIRS@
OLD_KIB=@OLD_KIB@
NEW_KIB=@NEW_KIB@
APP_RESERVE_KIB=51200
SD_RESERVE_KIB=8192

note() {
    echo "$*" >> "$LOG" || LOG_BROKEN=1
}
say() {
    echo "NEOUI_NAV: $*"
    note "NEOUI_NAV: $*"
}
bad() {
    say "FAILED=$*"
    return 1
}
have() {
    command -v "$1" >/dev/null 2>&1
}
present() {
    [ -e "$1" ] || [ -L "$1" ]
}
file_sha1() {
    FILE_SHA=UNAVAILABLE
    HASH_LINE=$("$SHA" "$1" 2>>"$LOG") || return 1
    set -- $HASH_LINE
    [ "${#1}" -eq 40 ] || return 1
    FILE_SHA=$1
}
same_sha() {
    [ -f "$1" ] && [ ! -L "$1" ] && file_sha1 "$1" && [ "$FILE_SHA" = "$2" ]
}
# unit_mode PATH d|- : the folder on the unit is 777 root:root throughout; keep it that way.
unit_mode() {
    LS_LINE=$(ls -ldn "$1" 2>>"$LOG") || return 1
    set -f
    set -- $2 $LS_LINE
    set +f
    [ "$2" = "${1}rwxrwxrwx" ] && [ "$4" = 0 ] && [ "$5" = 0 ]
}
# Counts everything below a folder, hidden entries included. Recursion reuses E: the loop list
# is already expanded when the call is made.
walk() {
    for E in "$1"/* "$1"/.*; do
        case "$E" in */.|*/..) continue ;; esac
        present "$E" || continue
        if [ -L "$E" ]; then WALK_LINKS=$((WALK_LINKS+1))
        elif [ -d "$E" ]; then WALK_DIRS=$((WALK_DIRS+1)); walk "$E"
        else WALK_FILES=$((WALK_FILES+1)); fi
    done
}
tree_bad() {
    TREE_BAD=$((TREE_BAD+1))
    [ "$TREE_BAD" -gt 8 ] || say "BAD_ENTRY=$1"
}
# verify_tree ROOT FILELIST DIRLIST FILES DIRS unit|card
# Exact content: every listed file and folder, and nothing else. "unit" also checks owner and mode.
verify_tree() {
    VT_ROOT=$1
    VT_ATTR=$6
    TREE_BAD=0
    [ -d "$VT_ROOT" ] && [ ! -L "$VT_ROOT" ] || { say "TREE_MISSING=$VT_ROOT"; return 1; }
    if [ "$VT_ATTR" = unit ]; then unit_mode "$VT_ROOT" d || tree_bad "$VT_ROOT (owner/mode)"; fi
    exec 4< "$3" || return 1
    while read NAME <&4; do
        if [ ! -d "$VT_ROOT/$NAME" ] || [ -L "$VT_ROOT/$NAME" ]; then tree_bad "$VT_ROOT/$NAME (folder)"
        elif [ "$VT_ATTR" = unit ]; then unit_mode "$VT_ROOT/$NAME" d || tree_bad "$VT_ROOT/$NAME (owner/mode)"; fi
    done
    exec 4<&-
    VT_DONE=0
    exec 4< "$2" || return 1
    while read WANT NAME <&4; do
        if same_sha "$VT_ROOT/$NAME" "$WANT"; then
            VT_DONE=$((VT_DONE+1))
            if [ "$VT_ATTR" = unit ]; then unit_mode "$VT_ROOT/$NAME" - || tree_bad "$VT_ROOT/$NAME (owner/mode)"; fi
        else
            tree_bad "$VT_ROOT/$NAME"
        fi
        case $VT_DONE in 50|100|150|200) say "CHECKED=$VT_DONE/$4" ;; esac
    done
    exec 4<&-
    WALK_FILES=0
    WALK_DIRS=0
    WALK_LINKS=0
    walk "$VT_ROOT"
    say "TREE=$VT_ROOT VERIFIED=$VT_DONE/$4 FILES=$WALK_FILES DIRS=$WALK_DIRS/$5 LINKS=$WALK_LINKS BAD=$TREE_BAD"
    [ "$TREE_BAD" = 0 ] && [ "$VT_DONE" = "$4" ] && [ "$WALK_FILES" = "$4" ] && [ "$WALK_DIRS" = "$5" ] && [ "$WALK_LINKS" = 0 ]
}
verify_old() {
    verify_tree "$1" "$OLD_LIST" "$OLD_DIRLIST" "$OLD_FILES" "$OLD_DIRS" "$2"
}
verify_new() {
    verify_tree "$1" "$NEW_LIST" "$NEW_DIRLIST" "$NEW_FILES" "$NEW_DIRS" "$2"
}
folder_version() {
    VERSION=none
    [ -f "$1/version-cfg.txt" ] || return 0
    VERSION=$(cat "$1/version-cfg.txt" 2>>"$LOG") || VERSION=unreadable
}
# Sets STATE to missing, old, new or unknown.
target_state() {
    STATE=unknown
    if ! present "$TARGET"; then STATE=missing; return 0; fi
    [ -d "$TARGET" ] && [ ! -L "$TARGET" ] || return 0
    folder_version "$TARGET"
    say "TARGET_VERSION=$VERSION"
    if [ "$VERSION" = "$NEW_VERSION" ]; then
        verify_new "$TARGET" unit && STATE=new
    elif [ "$VERSION" = "$OLD_VERSION" ]; then
        verify_old "$TARGET" unit && STATE=old
    fi
    return 0
}
one_word() {
    set -f
    set -- $1
    set +f
    WORD=$1
    [ $# -eq 1 ]
}
firmware() {
    [ -x "$PC" ] && have on || { bad 'firmware reader missing'; return 1; }
    TRAIN=$(on -f mmx "$PC" s:30:1966084 2>>"$LOG") || { bad 'firmware reader failed'; return 1; }
    MU=$(on -f mmx "$PC" s:30:1966083 2>>"$LOG") || { bad 'MU reader failed'; return 1; }
    one_word "$TRAIN" || { bad 'firmware unreadable'; return 1; }
    TRAIN=$WORD
    one_word "$MU" || { bad 'MU unreadable'; return 1; }
    MU=$WORD
    say "FIRMWARE=$TRAIN MU=$MU"
    [ "$TRAIN" = MHI2_ER_SKG13_P4526 ] && [ "$MU" = 1440 ] || { bad 'unsupported firmware/MU'; return 1; }
}
check_lists() {
    same_sha "$OLD_LIST" "$OLD_LIST_SHA" && same_sha "$OLD_DIRLIST" "$OLD_DIRLIST_SHA" &&
        same_sha "$NEW_LIST" "$NEW_LIST_SHA" && same_sha "$NEW_DIRLIST" "$NEW_DIRLIST_SHA" ||
        { bad 'file lists missing or from another package'; return 1; }
}
# free_kib PATH MOUNTPOINT1 MOUNTPOINT2 : sets FREE from one QNX df -k device row.
free_kib() {
    DF_RAW=$(df -k "$1" 2>>"$LOG") || return 1
    note "DF_PATH=$1"
    note "$DF_RAW"
    FREE=$(echo "$DF_RAW" | awk -v a="$2" -v b="$3" '
      $1 ~ /(^|\/)dev\// {n++;m=$NF;sub(/\/$/,"",m);if(m!=a&&m!=b)bad=1;p=0;
        for(i=1;i<=NF;i++)if($i~/^[0-9]+%$/){p++;if(i<2||$(i-1)!~/^[0-9]+$/)bad=1;else free=$(i-1)}
        if(p!=1)bad=1} END {if(n!=1||bad)exit 1;print free}') || return 1
}
app_space() {
    free_kib "$APP" /mnt/app /net/mmx/mnt/app || { bad 'ambiguous application df'; return 1; }
    say "APP_FREE_KIB=$FREE APP_REQUIRED_KIB=$1 OTHER_INSTALLER_KIB=$EXTRA"
    [ "$FREE" -ge $(( $1 + EXTRA )) ] || { bad 'insufficient application space'; return 1; }
}

# ---- SD card backup of the previous folder ----
backup_ok() {
    [ -d "$BACKUP" ] && verify_old "$BACKUP" card
}
# Only called while TARGET is verified as the previous folder.
save_backup() {
    if backup_ok; then say "SD_BACKUP_VERIFIED=$BACKUP"; return 0; fi
    free_kib "$SD" /fs/sda0 /net/mmx/fs/sda0 || { bad 'ambiguous SD df'; return 1; }
    say "SD_FREE_KIB=$FREE SD_REQUIRED_KIB=$(( OLD_KIB + SD_RESERVE_KIB ))"
    [ "$FREE" -ge $(( OLD_KIB + SD_RESERVE_KIB )) ] || { bad 'insufficient SD card space'; return 1; }
    say 'SD_BACKUP_BEGIN'
    mkdir -p "$BACKUP" 2>>"$LOG" || { bad 'cannot create SD backup folder'; return 1; }
    exec 5< "$OLD_DIRLIST"
    while read NAME <&5; do
        mkdir -p "$BACKUP/$NAME" 2>>"$LOG" || { bad "SD backup folder failed: $NAME"; return 1; }
    done
    exec 5<&-
    exec 5< "$OLD_LIST"
    while read WANT NAME <&5; do
        same_sha "$BACKUP/$NAME" "$WANT" && continue
        cp "$TARGET/$NAME" "$BACKUP/$NAME" 2>>"$LOG" || { bad "SD backup copy failed: $NAME"; return 1; }
    done
    exec 5<&-
    sync || { bad 'sync after SD backup failed'; return 1; }
    backup_ok || { bad 'SD backup does not verify'; return 1; }
    say "SD_BACKUP_VERIFIED=$BACKUP"
}

# ---- prechecks: nothing here writes on the unit ----
common_checks() {
    for C in on awk ls df mount cp mv rm chmod sync cat mkdir; do
        have "$C" || { bad "missing command: $C"; return 1; }
    done
    [ -x "$SHA" ] || { bad 'SHA1 utility missing'; return 1; }
    firmware || return 1
    check_lists || return 1
    [ -d "$NAV" ] && [ -d "${TARGET%/*}" ] || { bad 'navigation application folder missing'; return 1; }
    [ ! -L "$KEEP" ] && [ ! -L "$FALLBACK" ] && [ ! -L "$STAGE" ] && [ ! -L "$REMOVED" ] || { bad 'unexpected link'; return 1; }
    target_state
    say "TARGET_STATE=$STATE"
}
precheck_install() {
    common_checks || return 1
    [ "$STATE" = new ] && return 0
    [ "$STATE" = old ] || { bad "target is not the expected previous folder (state=$STATE); run RESTORE_NAV if an install was interrupted"; return 1; }
    present "$FALLBACK" && { bad "a previous folder is already kept at $FALLBACK; preserve and review"; return 1; }
    present "$SDFLAG" && { bad 'the SD card style test flag is still present; disable it first'; return 1; }
    same_sha "$ISO" "$ISO_SHA" || { bad "the unit's map style ISO is missing or changed; this package is outdated"; return 1; }
    say 'UNIT_ISO=matches the source of this package'
    say "Verifying the $NEW_FILES new files on the SD card."
    verify_new "$PAYLOAD" card || { bad 'SD payload incomplete or damaged; copy the package again'; return 1; }
    app_space $(( NEW_KIB + OLD_KIB + APP_RESERVE_KIB )) || return 1
    present "$STAGE" && say "LEFTOVER_STAGE=$STAGE (removed by the install)"
    save_backup
}
# Sets SOURCE to fallback or card.
precheck_restore() {
    common_checks || return 1
    case "$STATE" in
        old) return 0 ;;
        new|missing) ;;
        *)
            # A damaged copy of our own folder may be replaced; anything else may be newer factory data.
            [ "$VERSION" = "$NEW_VERSION" ] || { bad 'target folder is not one this package installed; not touching it'; return 1; }
            ;;
    esac
    if present "$FALLBACK" && verify_old "$FALLBACK" unit; then
        SOURCE=fallback
        app_space 1024 || return 1
    elif backup_ok; then
        SOURCE=card
        app_space $(( OLD_KIB + APP_RESERVE_KIB )) || return 1
    else
        bad 'neither the kept folder nor the SD backup verifies'
        return 1
    fi
    say "RESTORE_SOURCE=$SOURCE"
}

# ---- writes ----
remount_rw() {
    RW=1
    mount -uw "$APP" 2>>"$LOG" || { bad 'cannot remount application writable'; return 1; }
}
remount_ro() {
    [ "$RW" = 1 ] || return 0
    if mount -ur "$APP" 2>>"$LOG"; then RW=0; say 'APP_REMOUNT_RO=OK'; return 0; fi
    say 'CRITICAL=APP_REMOUNT_RO_FAILED; keep the SD card and the log'
    return 1
}
# Removes only the two folders this installer builds itself; never TARGET or FALLBACK.
discard() {
    present "$1" || return 0
    case "$1" in
        "$STAGE"|"$REMOVED") ;;
        *) return 1 ;;
    esac
    rm -rf "$1" 2>>"$LOG"
    present "$1" && return 1
    say "DISCARDED=$1"
}
# rename FROM TO : TO must not exist, otherwise mv would move FROM inside it.
rename_dir() {
    present "$2" && { bad "rename target already exists: $2"; return 1; }
    mv "$1" "$2" 2>>"$LOG" || { bad "rename failed: $1"; return 1; }
    sync || { bad 'sync after rename failed'; return 1; }
}
unit_file() {
    cp "$1/$2" "$STAGE/$2" 2>>"$LOG" && chmod 777 "$STAGE/$2" 2>>"$LOG" || { bad "copy failed: $2"; return 1; }
}
# build_stage SOURCE FILELIST DIRLIST : version-cfg.txt goes last, so an unfinished copy
# never looks like a style folder.
build_stage() {
    discard "$STAGE" || { bad "cannot clear $STAGE"; return 1; }
    mkdir "$STAGE" 2>>"$LOG" && chmod 777 "$STAGE" 2>>"$LOG" || { bad 'cannot create the staging folder'; return 1; }
    exec 5< "$3"
    while read NAME <&5; do
        mkdir "$STAGE/$NAME" 2>>"$LOG" && chmod 777 "$STAGE/$NAME" 2>>"$LOG" || { bad "staging folder failed: $NAME"; return 1; }
    done
    exec 5<&-
    exec 5< "$2"
    while read WANT NAME <&5; do
        [ "$NAME" = version-cfg.txt ] && continue
        unit_file "$1" "$NAME" || return 1
    done
    exec 5<&-
    sync || { bad 'sync after staging failed'; return 1; }
    unit_file "$1" version-cfg.txt || return 1
    sync || { bad 'sync after staging failed'; return 1; }
}
keep_folder() {
    [ -d "$KEEP" ] && return 0
    mkdir "$KEEP" 2>>"$LOG" && chmod 777 "$KEEP" 2>>"$LOG" || { bad "cannot create $KEEP"; return 1; }
}
do_install() {
    remount_rw || return 1
    keep_folder || return 1
    discard "$REMOVED" || { bad "cannot clear $REMOVED"; return 1; }
    say 'STAGING_BEGIN'
    build_stage "$PAYLOAD" "$NEW_LIST" "$NEW_DIRLIST" || return 1
    verify_new "$STAGE" unit || { bad 'staged folder does not verify'; return 1; }
    verify_old "$TARGET" unit || { bad 'target changed during staging'; return 1; }
    say 'SWAP_BEGIN'
    SWAP=1
    rename_dir "$TARGET" "$FALLBACK" || return 1
    rename_dir "$STAGE" "$TARGET" || return 1
    verify_new "$TARGET" unit || { bad 'installed folder does not verify'; return 1; }
    SWAP=0
    DONE_WRITE=1
    say "INSTALLED_VERIFIED=$TARGET VERSION=$NEW_VERSION PREVIOUS_KEPT=$FALLBACK"
}
do_restore() {
    remount_rw || return 1
    keep_folder || return 1
    if [ "$SOURCE" = card ]; then
        build_stage "$BACKUP" "$OLD_LIST" "$OLD_DIRLIST" || return 1
        verify_old "$STAGE" unit || { bad 'staged folder does not verify'; return 1; }
        FROM=$STAGE
    else
        FROM=$FALLBACK
    fi
    say 'SWAP_BEGIN'
    SWAP=1
    if present "$TARGET"; then
        discard "$REMOVED" || { bad "cannot clear $REMOVED"; return 1; }
        rename_dir "$TARGET" "$REMOVED" || return 1
    fi
    rename_dir "$FROM" "$TARGET" || return 1
    verify_old "$TARGET" unit || { bad 'restored folder does not verify'; return 1; }
    SWAP=0
    DONE_WRITE=1
    say "RESTORED_VERIFIED=$TARGET VERSION=$OLD_VERSION"
}
# After a failed or interrupted write: put back what was there, or say what is missing.
recover() {
    if [ "$SWAP" = 1 ]; then
        if [ "$ACTION" = INSTALL ]; then
            if present "$FALLBACK"; then
                say 'ROLLBACK_BEGIN'
                if present "$TARGET"; then
                    discard "$REMOVED"
                    present "$REMOVED" || mv "$TARGET" "$REMOVED" 2>>"$LOG"
                fi
                present "$TARGET" || mv "$FALLBACK" "$TARGET" 2>>"$LOG"
                sync || say 'WARNING=sync failed after rollback'
            fi
            if verify_old "$TARGET" unit; then say 'ROLLBACK_RESULT=previous folder in place and verified'
            elif present "$TARGET"; then say 'CRITICAL=ROLLBACK_FAILED; keep the SD card; run RESTORE_NAV'
            else say 'CRITICAL=ROLLBACK_FAILED; folder missing, navigation uses the factory ISO; run RESTORE_NAV'; fi
        else
            if ! present "$TARGET"; then
                present "$REMOVED" && mv "$REMOVED" "$TARGET" 2>>"$LOG"
                sync || say 'WARNING=sync failed after undo'
            fi
            if present "$TARGET"; then say 'RESTORE_RESULT=not completed; a style folder is in place; run RESTORE_NAV again'
            else say 'CRITICAL=folder missing, navigation uses the factory ISO; run RESTORE_NAV again'; fi
        fi
    fi
    discard "$STAGE" || say "WARNING=could not remove $STAGE"
}
abandon() {
    trap '' 1 2 15
    [ "$RW" = 1 ] && recover
    remount_ro
    sync
    [ "$DONE_WRITE" = 0 ] || say 'NOTE=the folder swap was completed and verified before this failure'
    say "RESULT=FAILED ACTION=$ACTION"
}
interrupted() {
    trap '' 1 2 15
    say 'FAILED=interrupted by signal'
    abandon
    exit 1
}

navstyle_main() {
    ACTION=CHECK
    if [ -e "$DIR/INSTALL_NAV_NOW" ] && [ -e "$DIR/RESTORE_NAV" ]; then bad 'both INSTALL_NAV_NOW and RESTORE_NAV present'; abandon; return 1; fi
    [ -e "$DIR/INSTALL_NAV_NOW" ] && ACTION=INSTALL
    [ -e "$DIR/RESTORE_NAV" ] && ACTION=RESTORE
    case "$ENTRY" in
        install) [ "$ACTION" = INSTALL ] || { bad 'install needs the INSTALL_NAV_NOW marker'; abandon; return 1; } ;;
        restore) [ "$ACTION" = RESTORE ] || { bad 'restore needs the RESTORE_NAV marker'; abandon; return 1; } ;;
    esac
    WRITE=1
    [ "$ENTRY" = check ] && WRITE=0
    [ "$ACTION" = CHECK ] && WRITE=0
    say "RELEASE_ID=$RELEASE_ID ENTRY=$ENTRY ACTION=$ACTION RELEASE_APPROVED=$RELEASE_APPROVED"
    if [ "$ACTION" = RESTORE ]; then
        precheck_restore || { abandon; return 1; }
        if [ "$STATE" = old ]; then sync; say 'RESULT=ALREADY_ORIGINAL nothing written on the unit'; return 0; fi
    else
        precheck_install || { abandon; return 1; }
        if [ "$STATE" = new ]; then sync; say 'RESULT=ALREADY_INSTALLED nothing written on the unit'; return 0; fi
    fi
    [ "$LOG_BROKEN" = 0 ] || { bad 'log could not be written'; abandon; return 1; }
    [ "$ACTION" = CHECK ] || [ "$RELEASE_APPROVED" = 1 ] ||
        { bad 'RELEASE_LOCKED: this package is not approved for writing'; abandon; return 1; }
    if [ "$WRITE" = 0 ]; then
        sync
        say "RESULT=CHECK_OK ACTION=$ACTION nothing written on the unit"
        return 0
    fi
    if [ "$ACTION" = INSTALL ]; then do_install || { abandon; return 1; }
    else do_restore || { abandon; return 1; }; fi
    remount_ro || { say "RESULT=FAILED ACTION=$ACTION files verified but application left writable"; return 1; }
    sync || say 'WARNING=final sync failed'
    say "RESULT=${ACTION}_OK remove the marker on the PC, then restart the unit"
    return 0
}

ENTRY=${1:-auto}
case "$ENTRY" in
    auto|check|install|restore) ;;
    *) echo "NEOUI_NAV: RESULT=FAILED unknown entry point: $ENTRY"; exit 1 ;;
esac
EXTRA=${NAV_EXTRA_APP_KIB:-0}
case "$EXTRA" in ''|*[!0-9]*) echo 'NEOUI_NAV: RESULT=FAILED NAV_EXTRA_APP_KIB is not a number'; exit 1 ;; esac
[ -d "$DIR" ] || { echo "NEOUI_NAV: RESULT=FAILED SD folder missing: $DIR"; exit 1; }
# The card is mounted read-only when M.I.B. starts a script: remount the SD card only.
PROBE="$DIR/.probe-$$"
if ! (echo NAV_SD_TEST > "$PROBE") 2>/dev/null; then
    echo 'NEOUI_NAV: SD card is read-only; remounting the SD card only'
    mount -uw "$SD/" || { echo 'NEOUI_NAV: RESULT=FAILED SD remount failed; unit untouched'; exit 1; }
fi
(echo NAV_SD_TEST > "$PROBE") && [ "$(cat "$PROBE")" = NAV_SD_TEST ] && rm "$PROBE" ||
    { echo 'NEOUI_NAV: RESULT=FAILED SD card not writable; unit untouched'; exit 1; }
echo 'NEOUI_NAV: --- SESSION BEGIN ---' >> "$LOG" || { echo 'NEOUI_NAV: RESULT=FAILED cannot write log; unit untouched'; exit 1; }
LOG_BROKEN=0
RW=0
SWAP=0
DONE_WRITE=0
SOURCE=
STATE=unknown
VERSION=none
trap interrupted 1 2 15
navstyle_main
STATUS=$?
sync
exit $STATUS
