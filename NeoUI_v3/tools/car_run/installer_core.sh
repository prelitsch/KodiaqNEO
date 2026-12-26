#!/bin/sh
# POSIX/QNX install engine. Paths and release constants come only from run.sh.
# This file defines functions; sourcing it performs no filesystem operation.
emit() { echo "NeoUI_v3: $*"; }
checkpoint() { emit "$*" && sync; }
bad() { emit "FAILED=$*"; return 1; }
regular() { [ -f "$1" ] && [ ! -L "$1" ]; }
file_sha1() {
    HASH_LINE=$("$SHA" "$1") || return 1
    echo "$HASH_LINE" | awk 'NR==1 && length($1)==40 && $1 !~ /[^0-9a-f]/ {v=$1;ok=1} END {if(NR!=1||!ok) exit 1; print v}'
}
size() {
    SIZE_LINE=$(wc -c < "$1") || return 1
    echo "$SIZE_LINE" | awk 'NF==1 && $1~/^[0-9]+$/ {v=$1;ok=1} END {if(NR!=1||!ok)exit 1;print v}'
}
verify() {
    regular "$1" || { bad "not regular or symlink: $1"; return 1; }
    VH=$(file_sha1 "$1") || { bad "hash failed: $1 (no retry/bypass)"; return 1; }
    VB=$(size "$1") || { bad "size failed: $1"; return 1; }
    [ "$VH" = "$2" ] && [ "$VB" = "$3" ] || { bad "identity mismatch: $1 SHA1=$VH BYTES=$VB"; return 1; }
}
attrs() {
    AT=$(ls -ldn "$1") || return 1
    echo "$AT" | awk '
      NR==1 && NF>=9 && $1~/^-[rwx-]+$/ && length($1)==10 && $2==1 && $3~/^[0-9]+$/ && $4~/^[0-9]+$/ {
        s=$1; mode=""; for(g=0;g<3;g++){v=0;for(j=1;j<=3;j++){c=substr(s,2+g*3+j-1,1);e=substr("rwx",j,1);if(c!=e&&c!="-")exit 1;if(c==e)v+=j==1?4:j==2?2:1}mode=mode v}
        print mode " " $3 " " $4;ok=1
      } END {if(NR!=1||!ok)exit 1}'
}
set_attrs() {
    chmod "$SAVED_MODE" "$1" || return 1
    SA=$(attrs "$1") || return 1
    [ "$SA" = "$SAVED_ATTR" ] && return 0
    # chown is not proven to exist on this unit; it is needed only if the owner differs.
    chown "$SAVED_UID:$SAVED_GID" "$1" || return 1
    SA=$(attrs "$1") || return 1
    [ "$SA" = "$SAVED_ATTR" ]
}
space() {
    SPACE_RAW=$(df -k "$1") || { bad "df failed: $1"; return 1; }
    emit "DF_PATH=$1"
    echo "$SPACE_RAW"
    echo "$SPACE_RAW" | awk -v a="$2" -v b="$3" '
      $1 ~ /(^|\/)dev\// {n++;m=$NF;sub(/\/$/,"",m);if(m!=a&&m!=b)bad=1;p=0;
        for(i=1;i<=NF;i++)if($i~/^[0-9]+%$/){p++;if(i<2||$(i-1)!~/^[0-9]+$/)bad=1;else free=$(i-1);v=$i;sub(/%$/,"",v);if(v+0>100)bad=1}
        if(p!=1)bad=1} END {if(n!=1||bad)exit 1;print free}'
}
read_space() {
    # Keep raw diagnostic output on stdout while parsing only the final numeric line.
    SPACE_RESULT=$(space "$1" "$2" "$3")
    SPACE_STATUS=$?
    echo "$SPACE_RESULT"
    [ "$SPACE_STATUS" -eq 0 ] || return 1
    SPACE_FREE=$(echo "$SPACE_RESULT" | awk 'END {if($0!~/^[0-9]+$/)exit 1; print $0}') || return 1
}
firmware() {
    regular "$PC" && [ -x "$PC" ] || { bad 'firmware reader missing'; return 1; }
    TRAIN=$(on -f mmx "$PC" s:30:1966084) || { bad 'firmware reader failed'; return 1; }
    MU_VALUE=$(on -f mmx "$PC" s:30:1966083) || { bad 'MU reader failed'; return 1; }
    TRAIN=$(echo "$TRAIN" | awk 'NF {if(NF!=1||++n!=1)exit 1;v=$1}END{if(n!=1)exit 1;print v}') || return 1
    MU_VALUE=$(echo "$MU_VALUE" | awk 'NF {if(NF!=1||++n!=1)exit 1;v=$1}END{if(n!=1)exit 1;print v}') || return 1
    emit "FIRMWARE=$TRAIN MU=$MU_VALUE"
    [ "$TRAIN" = MHI2_ER_SKG13_P4526 ] && [ "$MU_VALUE" = 1440 ] || { bad 'unsupported firmware/MU'; return 1; }
}
precheck() {
    checkpoint "PRECHECK_BEGIN MODE=$ACTION" || return 1
    MISSING=
    for C in on awk wc ls df mount cp mv rm chmod sync cat mkdir; do
        command -v "$C" >/dev/null 2>&1 || MISSING="$MISSING $C"
    done
    [ -z "$MISSING" ] || { bad "missing dependency:$MISSING"; return 1; }
    if command -v chown >/dev/null 2>&1; then emit 'CHOWN=available'; else emit 'CHOWN=missing'; fi
    [ -x "$SHA" ] || { bad 'SHA1 utility missing'; return 1; }
    firmware || return 1
    verify "$PAYLOAD" "$NEW_SHA" "$NEW_BYTES" || return 1
    verify "$REF_V2" "$OLD_SHA" "$OLD_BYTES" || return 1
    verify "$REF_V1" "$V1_SHA" "$V1_BYTES" || return 1
    verify "$REF_MIB" "$MIB_SHA" "$MIB_BYTES" || return 1
    regular "$IMG" || { bad 'target missing/linked'; return 1; }
    CURRENT_SHA=$(file_sha1 "$IMG") || { bad 'current target hash unavailable'; return 1; }
    CURRENT_BYTES=$(size "$IMG") || return 1
    echo 'TARGET_LS_RAW:'; ls -ldn "$IMG"
    CURRENT_ATTR=$(attrs "$IMG") || { bad 'unrecognized numeric owner/mode; reject special permission bits'; return 1; }
    emit "TARGET=$IMG SHA1=$CURRENT_SHA BYTES=$CURRENT_BYTES ATTR=$CURRENT_ATTR"
    case "$ACTION" in
        INSTALL) [ "$CURRENT_SHA" = "$OLD_SHA" ] && [ "$CURRENT_BYTES" = "$OLD_BYTES" ] || { bad 'INSTALL requires exact v2 predecessor'; return 1; } ;;
        RESTORE) [ "$CURRENT_SHA" = "$NEW_SHA" ] && [ "$CURRENT_BYTES" = "$NEW_BYTES" ] || { bad 'RESTORE requires exact current v3 payload'; return 1; } ;;
        PRECHECK) if [ "$CURRENT_SHA" = "$OLD_SHA" ] && [ "$CURRENT_BYTES" = "$OLD_BYTES" ]; then :
                  elif [ "$CURRENT_SHA" = "$NEW_SHA" ] && [ "$CURRENT_BYTES" = "$NEW_BYTES" ]; then :
                  else bad 'unknown installed state'; return 1; fi ;;
    esac
    for STALE in "$STAGE" "$RESTORE_STAGE" "$SD_BACKUP.partial" "$SD_V3_BACKUP.partial"; do
        [ ! -e "$STALE" ] && [ ! -L "$STALE" ] || { bad "interrupted/unknown staging file exists; preserve and review: $STALE"; return 1; }
    done
    if [ -e "$DEV_BACKUP" ] || [ -L "$DEV_BACKUP" ]; then verify "$DEV_BACKUP" "$OLD_SHA" "$OLD_BYTES" || return 1; fi
    if [ -e "$SD_BACKUP" ] || [ -L "$SD_BACKUP" ]; then verify "$SD_BACKUP" "$OLD_SHA" "$OLD_BYTES" || return 1; fi
    if [ -e "$SD_V3_BACKUP" ] || [ -L "$SD_V3_BACKUP" ]; then verify "$SD_V3_BACKUP" "$NEW_SHA" "$NEW_BYTES" || return 1; fi
    for SPEC in "images.res:$IMAGES_RES_SHA" "viewhandler.zip:$VIEW_SHA" "ambienceColorMap.res:$AMBIENCE_SHA" "info.txt:$INFO_SHA"; do
        NAME=${SPEC%%:*}; EXPECTED=${SPEC#*:}; F="$SKIN/$NAME"
        regular "$F" || { bad "metadata absent/linked: $NAME"; return 1; }
        MH=$(file_sha1 "$F") || return 1
        emit "METADATA_$NAME=$MH"
        [ "$MH" = "$EXPECTED" ] || { bad "metadata hash mismatch: $NAME"; return 1; }
    done
    echo 'SKIN_INFO_RAW_BEGIN'; cat "$SKIN/info.txt" || return 1; echo; echo 'SKIN_INFO_RAW_END'
    emit "SELECTED_SKIN=UNKNOWN RELEASE_SKIN3_OBSERVATION_CONFIRMED=$SKIN3_CONFIRMED"
    emit 'UTC=UNKNOWN_IF_NO_DATE; freshness is enforced by this same-invocation precheck'
    emit 'DEVICE_HASH_GATE=SHA1_PLUS_EXACT_SIZE; PC package uses SHA1 and SHA256'
    if command -v sha256sum >/dev/null 2>&1; then
        CURRENT256=$(sha256sum "$IMG") || return 1
        echo "$CURRENT256"
        EXPECT256=$OLD_SHA256; [ "$CURRENT_SHA" = "$NEW_SHA" ] && EXPECT256=$NEW_SHA256
        GOT256=$(echo "$CURRENT256" | awk 'NR==1{v=$1}END{if(NR!=1||length(v)!=64)exit 1;print v}') || return 1
        [ "$GOT256" = "$EXPECT256" ] || { bad 'optional SHA256 mismatch'; return 1; }
    else emit 'CURRENT_SHA256=UNKNOWN'; fi
    read_space "$APP" /mnt/app /net/mmx/mnt/app || { bad 'ambiguous app df'; return 1; }; APP_FREE=$SPACE_FREE
    read_space "$SD" /fs/sda0 /net/mmx/fs/sda0 || { bad 'ambiguous SD df'; return 1; }; SD_FREE=$SPACE_FREE
    MAX_BYTES=$OLD_BYTES; [ "$NEW_BYTES" -gt "$MAX_BYTES" ] && MAX_BYTES=$NEW_BYTES
    REQUIRED_APP=$(( (OLD_BYTES+1023)/1024 + (NEW_BYTES+1023)/1024 + (MAX_BYTES+1023)/1024 + 102400 ))
    REQUIRED_SD=$(( (MAX_BYTES+1023)/1024 + 8192 ))
    emit "APP_FREE_KIB=$APP_FREE APP_REQUIRED_KIB=$REQUIRED_APP SD_FREE_KIB=$SD_FREE SD_REQUIRED_KIB=$REQUIRED_SD"
    [ "$APP_FREE" -ge "$REQUIRED_APP" ] && [ "$SD_FREE" -ge "$REQUIRED_SD" ] || { bad 'insufficient capacity'; return 1; }
    echo 'MOUNTS_RAW_BEGIN'; mount || return 1; echo 'MOUNTS_RAW_END'
    verify "$IMG" "$CURRENT_SHA" "$CURRENT_BYTES" || return 1
    LAST_ATTR=$(attrs "$IMG") || return 1
    [ "$LAST_ATTR" = "$CURRENT_ATTR" ] || { bad 'target attributes changed during precheck'; return 1; }
    checkpoint 'PRECHECK_OK APPLICATION_WRITES=0' || return 1
}
save_sd_backup() {
    mkdir -p "$V3/backups" || return 1
    if [ -e "$SD_BACKUP" ] || [ -L "$SD_BACKUP" ]; then
        verify "$SD_BACKUP" "$OLD_SHA" "$OLD_BYTES" || return 1
    else
        checkpoint 'SD_LIVE_V2_BACKUP_BEGIN' || return 1
        cp "$IMG" "$SD_BACKUP.partial" && verify "$SD_BACKUP.partial" "$OLD_SHA" "$OLD_BYTES" || { discard "$SD_BACKUP.partial"; bad 'SD backup copy failed'; return 1; }
        mv "$SD_BACKUP.partial" "$SD_BACKUP" && sync || return 1
        verify "$SD_BACKUP" "$OLD_SHA" "$OLD_BYTES" || return 1
    fi
    if [ -e "$SD_ATTR" ] || [ -L "$SD_ATTR" ]; then
        regular "$SD_ATTR" || return 1
        SAVED=$(cat "$SD_ATTR") || return 1
        [ "$SAVED" = "$CURRENT_ATTR" ] || { bad 'existing SD attribute backup differs'; return 1; }
    else
        echo "$CURRENT_ATTR" > "$SD_ATTR" || return 1
        sync || return 1
        [ "$(cat "$SD_ATTR")" = "$CURRENT_ATTR" ] || return 1
    fi
    checkpoint 'SD_LIVE_V2_BACKUP_VERIFIED' || return 1
}
load_saved_attrs() {
    regular "$SD_ATTR" || { bad 'live v2 attribute backup missing'; return 1; }
    SAVED_ATTR=$(cat "$SD_ATTR") || return 1
    echo "$SAVED_ATTR" | awk 'NF==3 && $1~/^[0-7][0-7][0-7]$/ && $2~/^[0-9]+$/ && $3~/^[0-9]+$/ {ok=1} END{if(NR!=1||!ok)exit 1}' || return 1
    set -- $SAVED_ATTR; SAVED_MODE=$1; SAVED_UID=$2; SAVED_GID=$3
}
finish_ro() {
    [ "$RW_ATTEMPTED" = 1 ] || return 0
    if mount -ur "$APP"; then RW_ATTEMPTED=0; emit 'APP_REMOUNT_RO_COMMAND=OK'; return 0; fi
    emit 'CRITICAL=APP_REMOUNT_RO_FAILED; do not reboot; preserve session log'
    return 1
}
rollback() {
    RB_SOURCE=$DEV_BACKUP; RB_SHA=$OLD_SHA; RB_BYTES=$OLD_BYTES
    [ "$ACTION" = RESTORE ] && { RB_SOURCE=$SD_V3_BACKUP; RB_SHA=$NEW_SHA; RB_BYTES=$NEW_BYTES; }
    emit "ROLLBACK_BEGIN=exact_predecessor_SHA1_$RB_SHA"
    verify "$RB_SOURCE" "$RB_SHA" "$RB_BYTES" || { emit 'CRITICAL=ROLLBACK_BACKUP_INVALID'; return 1; }
    [ ! -e "$RESTORE_STAGE" ] && [ ! -L "$RESTORE_STAGE" ] || { emit 'CRITICAL=ROLLBACK_STAGE_ALREADY_EXISTS'; return 1; }
    cp "$RB_SOURCE" "$RESTORE_STAGE" && set_attrs "$RESTORE_STAGE" && verify "$RESTORE_STAGE" "$RB_SHA" "$RB_BYTES" || { emit 'CRITICAL=ROLLBACK_STAGE_FAILED'; return 1; }
    sync && mv "$RESTORE_STAGE" "$IMG" || { emit 'CRITICAL=ROLLBACK_RENAME_OR_SYNC_FAILED'; return 1; }
    # The predecessor is in place; a failed sync is reported but does not undo that.
    sync || emit 'WARNING=sync failed after rollback rename; durability unconfirmed, do not reboot yet'
    verify "$IMG" "$RB_SHA" "$RB_BYTES" || { emit 'CRITICAL=ROLLBACK_FINAL_HASH_FAILED'; return 1; }
    RA=$(attrs "$IMG") || return 1
    [ "$RA" = "$SAVED_ATTR" ] || { emit 'CRITICAL=ROLLBACK_ATTRIBUTES_FAILED'; return 1; }
    REPLACE_ATTEMPTED=0
    checkpoint "ROLLBACK_VERIFIED=$RB_SHA; application changed and was restored; inspect before reboot" || emit 'LOG_WARNING=sync failed after verified rollback'
    return 0
}
# Removes only a temporary file that this run itself created; precheck refused any pre-existing one.
discard() {
    [ ! -e "$1" ] && [ ! -L "$1" ] && return 0
    if rm "$1"; then emit "DISCARDED_INCOMPLETE=$1"; else emit "WARNING=cannot remove $1; later runs will stop until reviewed"; fi
}
write_failed() {
    # A second signal must not interrupt the rollback.
    trap '' 1 2 15
    emit "FAILED=$* PHASE=$PHASE"
    if [ "$REPLACE_ATTEMPTED" = 1 ]; then
        # A failed mv can still have changed the target; inspect rather than assume.
        if [ "$RENAMED" = 0 ] && verify "$IMG" "$BEFORE_SHA" "$BEFORE_BYTES"; then emit 'REPLACEMENT_RESULT=predecessor_bytes_still_present'; discard "$STAGE"
        else rollback || emit 'CRITICAL=ROLLBACK_FAILED; do not reboot'; fi
    elif [ "$REPLACED" = 1 ]; then emit 'REPLACEMENT_RESULT=new_bytes_verified_in_place'
    else
        emit 'REPLACEMENT_RESULT=target_not_replaced'
        # Keep the log truthful and let the next run start: drop this run's partial files
        # only while the target is proven to still be the predecessor.
        if verify "$IMG" "$BEFORE_SHA" "$BEFORE_BYTES"; then discard "$STAGE"; discard "$DEV_BACKUP.partial"; fi
    fi
    finish_ro || return 1
    return 1
}
interrupted() {
    trap '' 1 2 15
    write_failed 'interrupted by signal; backups/stages preserved'
    exit 1
}
perform_write() {
    [ "$RELEASE_APPROVED" = 1 ] && [ "$SKIN3_CONFIRMED" = 1 ] || { bad 'RELEASE_LOCKED: report approval and verified selected skin3 are missing'; return 1; }
    BEFORE_SHA=$CURRENT_SHA; BEFORE_BYTES=$CURRENT_BYTES
    if [ "$ACTION" = INSTALL ]; then
        save_sd_backup || { bad 'SD backup/attribute inventory failed; application untouched'; return 1; }
    else
        verify "$SD_BACKUP" "$OLD_SHA" "$OLD_BYTES" || return 1
        if [ -e "$SD_V3_BACKUP" ]; then verify "$SD_V3_BACKUP" "$NEW_SHA" "$NEW_BYTES" || return 1
        else
            cp "$IMG" "$SD_V3_BACKUP.partial" && verify "$SD_V3_BACKUP.partial" "$NEW_SHA" "$NEW_BYTES" && mv "$SD_V3_BACKUP.partial" "$SD_V3_BACKUP" && sync || { discard "$SD_V3_BACKUP.partial"; bad 'live v3 SD backup before restore failed'; return 1; }
        fi
    fi
    load_saved_attrs || { bad 'invalid saved v2 attributes'; return 1; }
    [ "$SAVED_ATTR" = "$CURRENT_ATTR" ] || { bad 'current owner/mode differs from saved predecessor'; return 1; }
    verify "$IMG" "$BEFORE_SHA" "$BEFORE_BYTES" || return 1
    checkpoint "WRITE_BEGIN ACTION=$ACTION" || return 1
    PHASE=REMOUNT_RW; RW_ATTEMPTED=1
    mount -uw "$APP" || { write_failed 'cannot remount application writable'; return 1; }
    if [ "$ACTION" = INSTALL ] && [ ! -e "$DEV_BACKUP" ]; then
        PHASE=DEVICE_BACKUP
        cp "$IMG" "$DEV_BACKUP.partial" && set_attrs "$DEV_BACKUP.partial" && verify "$DEV_BACKUP.partial" "$OLD_SHA" "$OLD_BYTES" && sync && mv "$DEV_BACKUP.partial" "$DEV_BACKUP" && sync || { write_failed 'device backup failed'; return 1; }
    fi
    SOURCE=$PAYLOAD; EXPECT_SHA=$NEW_SHA; EXPECT_BYTES=$NEW_BYTES
    [ "$ACTION" = RESTORE ] && { SOURCE=$SD_BACKUP; EXPECT_SHA=$OLD_SHA; EXPECT_BYTES=$OLD_BYTES; }
    PHASE=STAGING
    checkpoint 'STAGING_BEGIN' || { write_failed 'log/sync failed before staging'; return 1; }
    cp "$SOURCE" "$STAGE" && set_attrs "$STAGE" && verify "$STAGE" "$EXPECT_SHA" "$EXPECT_BYTES" && sync || { write_failed 'payload staging failed'; return 1; }
    verify "$IMG" "$BEFORE_SHA" "$BEFORE_BYTES" || { write_failed 'target changed before rename'; return 1; }
    NOW_ATTR=$(attrs "$IMG") || { write_failed 'cannot inspect final predecessor attributes'; return 1; }
    [ "$NOW_ATTR" = "$CURRENT_ATTR" ] || { write_failed 'predecessor attributes changed'; return 1; }
    checkpoint 'RENAME_BEGIN' || { write_failed 'log/sync failed before rename'; return 1; }
    PHASE=REPLACING; REPLACE_ATTEMPTED=1
    if mv "$STAGE" "$IMG"; then RENAMED=1; else write_failed 'replacement rename failed'; return 1; fi
    sync || { write_failed 'replacement sync failed'; return 1; }
    PHASE=FINAL_VERIFY
    verify "$IMG" "$EXPECT_SHA" "$EXPECT_BYTES" || { write_failed 'post-replacement identity mismatch'; return 1; }
    FINAL_ATTR=$(attrs "$IMG") || { write_failed 'post-replacement attributes unreadable'; return 1; }
    [ "$FINAL_ATTR" = "$SAVED_ATTR" ] || { write_failed 'post-replacement attributes mismatch'; return 1; }
    REPLACED=1; REPLACE_ATTEMPTED=0
    if ! finish_ro; then emit "RESULT=${ACTION}_BYTES_VERIFIED_BUT_REMOUNT_FAILED"; return 1; fi
    checkpoint "RESULT=${ACTION}_VERIFIED; remove marker on PC; post-reboot visual/function checks still required" || emit 'LOG_WARNING=sync failed after verified write'
    return 0
}
neoui_main() {
    PHASE=PRECHECK; RW_ATTEMPTED=0; REPLACE_ATTEMPTED=0; REPLACED=0; RENAMED=0; ACTION=PRECHECK
    trap interrupted 1 2 15
    if [ -e "$V3/DIAGNOSTIC_ONLY" ]; then bad 'leftover DIAGNOSTIC_ONLY marker'; return 1; fi
    if [ -e "$V3/INSTALL_V3_NOW" ] && [ -e "$V3/RESTORE_V2" ]; then bad 'conflicting INSTALL_V3_NOW/RESTORE_V2 markers'; return 1; fi
    [ -e "$V3/INSTALL_V3_NOW" ] && ACTION=INSTALL
    [ -e "$V3/RESTORE_V2" ] && ACTION=RESTORE
    emit "MODE=$ACTION RELEASE_APPROVED=$RELEASE_APPROVED"
    precheck || { emit 'END=FAILED_PRECHECK APPLICATION_WRITES=0'; return 1; }
    if [ "$ACTION" = PRECHECK ]; then emit 'END=PRECHECK_COMPLETE_NOT_INSTALL_AUTHORIZATION'; return 0; fi
    if perform_write; then emit "END=${ACTION}_COMPLETED"; return 0; fi
    emit "END=FAILED ACTION=$ACTION PHASE=$PHASE; read exact outcome above; do not assume no change"
    return 1
}
