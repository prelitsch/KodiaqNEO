#!/bin/sh
# POSIX/QNX install engine. Paths and release constants come only from run.sh.
# This file defines functions; sourcing it performs no filesystem operation.
emit() { echo "NeoUI_v9: $*"; }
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
# set_attrs_as FILE 'MODE UID GID'
set_attrs_as() {
    SA_FILE=$1; SA_WANT=$2
    set -- $SA_WANT
    chmod "$1" "$SA_FILE" || return 1
    SA=$(attrs "$SA_FILE") || return 1
    [ "$SA" = "$SA_WANT" ] && return 0
    # chown is not proven to exist on this unit; it is needed only if the owner differs.
    chown "$2:$3" "$SA_FILE" || return 1
    SA=$(attrs "$SA_FILE") || return 1
    [ "$SA" = "$SA_WANT" ]
}
set_attrs() { set_attrs_as "$1" "$SAVED_ATTR"; }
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
# ---- start animation (persist filesystem) ----
# Reads only. Sets SPLASH_STATE to v8 or v9; anything else fails closed.
splash_precheck() {
    verify "$SPLASH_PAYLOAD" "$SPLASH_NEW_SHA" "$SPLASH_NEW_BYTES" || return 1
    verify "$REF_SPLASH" "$SPLASH_OLD_SHA" "$SPLASH_OLD_BYTES" || return 1
    for STALE in "$SPLASH_STAGE" "$SPLASH_RESTORE_STAGE" "$SD_SPLASH_BACKUP.partial"; do
        [ ! -e "$STALE" ] && [ ! -L "$STALE" ] || { bad "interrupted/unknown staging file exists; preserve and review: $STALE"; return 1; }
    done
    regular "$SPLASH" || { bad 'splash target missing/linked'; return 1; }
    echo 'SPLASH_LS_RAW:'; ls -ldn "$PERSIST"; ls -ldn "$PERSIST/var"; ls -ldn "$SPLASH"
    SPLASH_SHA=$(file_sha1 "$SPLASH") || { bad 'splash hash unavailable'; return 1; }
    SPLASH_BYTES=$(size "$SPLASH") || return 1
    SPLASH_ATTR=$(attrs "$SPLASH") || { bad 'unrecognized splash owner/mode'; return 1; }
    if [ "$SPLASH_SHA" = "$SPLASH_OLD_SHA" ] && [ "$SPLASH_BYTES" = "$SPLASH_OLD_BYTES" ]; then SPLASH_STATE=v8
    elif [ "$SPLASH_SHA" = "$SPLASH_NEW_SHA" ] && [ "$SPLASH_BYTES" = "$SPLASH_NEW_BYTES" ]; then SPLASH_STATE=v9
    else bad "unknown splash state: SHA1=$SPLASH_SHA BYTES=$SPLASH_BYTES"; return 1; fi
    emit "SPLASH_TARGET=$SPLASH STATE=$SPLASH_STATE SHA1=$SPLASH_SHA BYTES=$SPLASH_BYTES ATTR=$SPLASH_ATTR"
    if [ -e "$SD_SPLASH_BACKUP" ] || [ -L "$SD_SPLASH_BACKUP" ]; then verify "$SD_SPLASH_BACKUP" "$SPLASH_OLD_SHA" "$SPLASH_OLD_BYTES" || return 1; fi
}
# Free space and mount facts. Writability is not tested here: that would be a write.
splash_facts() {
    read_space "$PERSIST" /mnt/persist /net/mmx/mnt/persist || { bad 'ambiguous persist df'; return 1; }; PERSIST_FREE=$SPACE_FREE
    REQUIRED_PERSIST=$(( (SPLASH_OLD_BYTES+1023)/1024 + (SPLASH_NEW_BYTES+1023)/1024 + 512 ))
    emit "PERSIST_FREE_KIB=$PERSIST_FREE PERSIST_REQUIRED_KIB=$REQUIRED_PERSIST"
    [ "$PERSIST_FREE" -ge "$REQUIRED_PERSIST" ] || { bad 'insufficient persist capacity'; return 1; }
    MOUNT_TEXT=$(mount) || return 1
    PERSIST_LINE=$(echo "$MOUNT_TEXT" | awk '$2=="on" && ($3=="/mnt/persist" || $3=="/net/mmx/mnt/persist") {n++;v=$0} END {if(n!=1)exit 1;print v}') || { bad 'persist mount entry missing or ambiguous'; return 1; }
    emit "PERSIST_MOUNT=$PERSIST_LINE"
    emit 'PERSIST_WRITABILITY=not_tested; precheck writes nothing on the unit'
}
save_splash_backup() {
    mkdir -p "$V9/backups" || return 1
    if [ -e "$SD_SPLASH_BACKUP" ]; then
        verify "$SD_SPLASH_BACKUP" "$SPLASH_OLD_SHA" "$SPLASH_OLD_BYTES" || return 1
    else
        cp "$SPLASH" "$SD_SPLASH_BACKUP.partial" && verify "$SD_SPLASH_BACKUP.partial" "$SPLASH_OLD_SHA" "$SPLASH_OLD_BYTES" || { discard "$SD_SPLASH_BACKUP.partial"; bad 'SD splash backup copy failed'; return 1; }
        mv "$SD_SPLASH_BACKUP.partial" "$SD_SPLASH_BACKUP" && sync || return 1
        verify "$SD_SPLASH_BACKUP" "$SPLASH_OLD_SHA" "$SPLASH_OLD_BYTES" || return 1
    fi
    if [ -e "$SD_SPLASH_ATTR" ] || [ -L "$SD_SPLASH_ATTR" ]; then
        regular "$SD_SPLASH_ATTR" || return 1
        SAVED=$(cat "$SD_SPLASH_ATTR") || return 1
        [ "$SAVED" = "$SPLASH_ATTR" ] || { bad 'existing SD splash attribute backup differs'; return 1; }
    else
        echo "$SPLASH_ATTR" > "$SD_SPLASH_ATTR" || return 1
        sync || return 1
        [ "$(cat "$SD_SPLASH_ATTR")" = "$SPLASH_ATTR" ] || return 1
    fi
    checkpoint "SPLASH_SD_BACKUP_VERIFIED=$SD_SPLASH_BACKUP SHA1=$SPLASH_OLD_SHA" || return 1
}
# Chooses what gets written and what a rollback would put back.
splash_prepare() {
    verify "$SD_SPLASH_BACKUP" "$SPLASH_OLD_SHA" "$SPLASH_OLD_BYTES" || { bad 'v8 splash SD backup missing/invalid'; return 1; }
    regular "$SD_SPLASH_ATTR" || { bad 'splash attribute backup missing'; return 1; }
    SAVED=$(cat "$SD_SPLASH_ATTR") || return 1
    [ "$SAVED" = "$SPLASH_ATTR" ] || { bad 'current splash owner/mode differs from saved predecessor'; return 1; }
    SP_BEFORE_SHA=$SPLASH_SHA; SP_BEFORE_BYTES=$SPLASH_BYTES
    if [ "$ACTION" = INSTALL ]; then
        SP_SOURCE=$SPLASH_PAYLOAD; SP_EXPECT_SHA=$SPLASH_NEW_SHA; SP_EXPECT_BYTES=$SPLASH_NEW_BYTES
        SP_UNDO=$SD_SPLASH_BACKUP
    else
        SP_SOURCE=$SD_SPLASH_BACKUP; SP_EXPECT_SHA=$SPLASH_OLD_SHA; SP_EXPECT_BYTES=$SPLASH_OLD_BYTES
        SP_UNDO=$SPLASH_PAYLOAD
    fi
    verify "$SPLASH" "$SP_BEFORE_SHA" "$SP_BEFORE_BYTES"
}
# Stages next to the target. persist is remounted only if the copy reports a read-only filesystem.
splash_stage() {
    PHASE=SPLASH_STAGING
    checkpoint 'SPLASH_STAGING_BEGIN' || return 1
    SP_ERROR_FILE="$V9/backups/persist_stage_error.txt"
    SP_STAGE_OWNED=1
    if cp "$SP_SOURCE" "$SPLASH_STAGE" 2>"$SP_ERROR_FILE"; then
        emit 'PERSIST_STATE=writable_without_remount'
    else
        SP_ERROR=$(cat "$SP_ERROR_FILE")
        emit "PERSIST_WRITE_ERROR=$SP_ERROR"
        case "$SP_ERROR" in *'Read-only file system'*) ;; *) return 1 ;; esac
        emit 'PERSIST_STATE=read_only; remounting persist writable until the end of this run'
        PERSIST_RW=1
        mount -uw "$PERSIST" || return 1
        cp "$SP_SOURCE" "$SPLASH_STAGE" || return 1
    fi
    set_attrs_as "$SPLASH_STAGE" "$SPLASH_ATTR" && verify "$SPLASH_STAGE" "$SP_EXPECT_SHA" "$SP_EXPECT_BYTES" && sync
}
splash_commit() {
    PHASE=SPLASH_VERIFY
    verify "$SPLASH" "$SP_BEFORE_SHA" "$SP_BEFORE_BYTES" || { write_failed 'splash target changed before rename'; return 1; }
    NOW_ATTR=$(attrs "$SPLASH") || { write_failed 'cannot inspect splash attributes'; return 1; }
    [ "$NOW_ATTR" = "$SPLASH_ATTR" ] || { write_failed 'splash attributes changed'; return 1; }
    checkpoint 'SPLASH_RENAME_BEGIN' || { write_failed 'log/sync failed before splash rename'; return 1; }
    PHASE=SPLASH_REPLACING; SP_REPLACE_ATTEMPTED=1
    if mv "$SPLASH_STAGE" "$SPLASH"; then SP_RENAMED=1; else write_failed 'splash rename failed'; return 1; fi
    sync || { write_failed 'splash sync failed'; return 1; }
    PHASE=SPLASH_FINAL_VERIFY
    verify "$SPLASH" "$SP_EXPECT_SHA" "$SP_EXPECT_BYTES" || { write_failed 'splash identity mismatch after replacement'; return 1; }
    FINAL_ATTR=$(attrs "$SPLASH") || { write_failed 'splash attributes unreadable after replacement'; return 1; }
    [ "$FINAL_ATTR" = "$SPLASH_ATTR" ] || { write_failed 'splash attributes mismatch after replacement'; return 1; }
    SP_REPLACED=1; SP_REPLACE_ATTEMPTED=0
    emit "SPLASH_REPLACED_VERIFIED=$SP_EXPECT_SHA"
}
splash_rollback() {
    emit "SPLASH_ROLLBACK_BEGIN=exact_predecessor_SHA1_$SP_BEFORE_SHA"
    verify "$SP_UNDO" "$SP_BEFORE_SHA" "$SP_BEFORE_BYTES" || { emit 'CRITICAL=SPLASH_ROLLBACK_SOURCE_INVALID'; return 1; }
    [ ! -e "$SPLASH_RESTORE_STAGE" ] && [ ! -L "$SPLASH_RESTORE_STAGE" ] || { emit 'CRITICAL=SPLASH_ROLLBACK_STAGE_ALREADY_EXISTS'; return 1; }
    cp "$SP_UNDO" "$SPLASH_RESTORE_STAGE" && set_attrs_as "$SPLASH_RESTORE_STAGE" "$SPLASH_ATTR" && verify "$SPLASH_RESTORE_STAGE" "$SP_BEFORE_SHA" "$SP_BEFORE_BYTES" || { emit 'CRITICAL=SPLASH_ROLLBACK_STAGE_FAILED'; return 1; }
    sync && mv "$SPLASH_RESTORE_STAGE" "$SPLASH" || { emit 'CRITICAL=SPLASH_ROLLBACK_RENAME_OR_SYNC_FAILED'; return 1; }
    sync || emit 'WARNING=sync failed after splash rollback rename; durability unconfirmed, do not reboot yet'
    verify "$SPLASH" "$SP_BEFORE_SHA" "$SP_BEFORE_BYTES" || { emit 'CRITICAL=SPLASH_ROLLBACK_FINAL_HASH_FAILED'; return 1; }
    RA=$(attrs "$SPLASH") || return 1
    [ "$RA" = "$SPLASH_ATTR" ] || { emit 'CRITICAL=SPLASH_ROLLBACK_ATTRIBUTES_FAILED'; return 1; }
    SP_REPLACE_ATTEMPTED=0
    checkpoint "SPLASH_ROLLBACK_VERIFIED=$SP_BEFORE_SHA" || emit 'LOG_WARNING=sync failed after verified splash rollback'
    return 0
}
# After a failure: leave the splash as it was before this run, or say that it could not be.
splash_cleanup() {
    [ "$SPLASH_CHANGE" = 1 ] || return 0
    if [ "$SP_REPLACE_ATTEMPTED" = 1 ]; then
        if [ "$SP_RENAMED" = 0 ] && verify "$SPLASH" "$SP_BEFORE_SHA" "$SP_BEFORE_BYTES"; then emit 'SPLASH_RESULT=predecessor_bytes_still_present'; discard "$SPLASH_STAGE"
        else splash_rollback || emit 'CRITICAL=SPLASH_ROLLBACK_FAILED; do not reboot or switch off; keep the SD card'; fi
    elif [ "$SP_REPLACED" = 1 ]; then emit 'SPLASH_RESULT=new_bytes_verified_in_place'
    else
        emit 'SPLASH_RESULT=target_not_replaced'
        if [ "$SP_STAGE_OWNED" = 1 ] && verify "$SPLASH" "$SP_BEFORE_SHA" "$SP_BEFORE_BYTES"; then discard "$SPLASH_STAGE"; fi
    fi
}
persist_ro() {
    [ "$PERSIST_RW" = 1 ] || return 0
    if mount -ur "$PERSIST"; then PERSIST_RW=0; emit 'PERSIST_REMOUNT_RO_COMMAND=OK'; return 0; fi
    emit 'CRITICAL=PERSIST_REMOUNT_RO_FAILED; do not reboot; preserve session log'
    return 1
}
# What is on the unit now, read back after any write attempt.
report_state() {
    STATE_SKIN=UNKNOWN; STATE_SPLASH=UNKNOWN
    if NOW_SHA=$(file_sha1 "$IMG"); then
        [ "$NOW_SHA" = "$OLD_SHA" ] && STATE_SKIN=v8
        [ "$NOW_SHA" = "$NEW_SHA" ] && STATE_SKIN=v9
    fi
    if NOW_SHA=$(file_sha1 "$SPLASH"); then
        [ "$NOW_SHA" = "$SPLASH_NEW_SHA" ] && STATE_SPLASH=v9
        [ "$NOW_SHA" = "$SPLASH_OLD_SHA" ] && STATE_SPLASH=v8
    fi
    emit "FINAL_STATE SKIN=$STATE_SKIN SPLASH=$STATE_SPLASH"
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
    verify "$REF_V8" "$OLD_SHA" "$OLD_BYTES" || return 1
    verify "$REF_V7" "$V7_SHA" "$V7_BYTES" || return 1
    verify "$REF_V6" "$V6_SHA" "$V6_BYTES" || return 1
    verify "$REF_V5" "$V5_SHA" "$V5_BYTES" || return 1
    verify "$REF_V4" "$V4_SHA" "$V4_BYTES" || return 1
    verify "$REF_V3" "$V3_SHA" "$V3_BYTES" || return 1
    verify "$REF_MIB" "$MIB_SHA" "$MIB_BYTES" || return 1
    regular "$IMG" || { bad 'target missing/linked'; return 1; }
    CURRENT_SHA=$(file_sha1 "$IMG") || { bad 'current target hash unavailable'; return 1; }
    CURRENT_BYTES=$(size "$IMG") || return 1
    echo 'TARGET_LS_RAW:'; ls -ldn "$IMG"
    CURRENT_ATTR=$(attrs "$IMG") || { bad 'unrecognized numeric owner/mode; reject special permission bits'; return 1; }
    emit "TARGET=$IMG SHA1=$CURRENT_SHA BYTES=$CURRENT_BYTES ATTR=$CURRENT_ATTR"
    if [ "$CURRENT_SHA" = "$OLD_SHA" ] && [ "$CURRENT_BYTES" = "$OLD_BYTES" ]; then SKIN_STATE=v8
    elif [ "$CURRENT_SHA" = "$NEW_SHA" ] && [ "$CURRENT_BYTES" = "$NEW_BYTES" ]; then SKIN_STATE=v9
    else SKIN_STATE=unknown; fi
    if [ "$ACTION" = INSTALL ] && [ "$SKIN_STATE" != v8 ]; then bad 'INSTALL requires exact v8 predecessor'; return 1; fi
    [ "$SKIN_STATE" != unknown ] || { bad 'unknown installed state'; return 1; }
    splash_precheck || return 1
    if [ "$ACTION" = INSTALL ] && [ "$SPLASH_STATE" != v8 ]; then bad 'INSTALL requires the v8 start animation'; return 1; fi
    if [ "$ACTION" = RESTORE ] && [ "$SKIN_STATE" = v8 ] && [ "$SPLASH_STATE" = v8 ]; then
        bad 'RESTORE requires exact current v9 payload or the v9 start animation; nothing to restore'; return 1
    fi
    for STALE in "$STAGE" "$RESTORE_STAGE" "$SD_BACKUP.partial" "$SD_V9_BACKUP.partial"; do
        [ ! -e "$STALE" ] && [ ! -L "$STALE" ] || { bad "interrupted/unknown staging file exists; preserve and review: $STALE"; return 1; }
    done
    if [ -e "$DEV_BACKUP" ] || [ -L "$DEV_BACKUP" ]; then verify "$DEV_BACKUP" "$OLD_SHA" "$OLD_BYTES" || return 1; fi
    if [ -e "$SD_BACKUP" ] || [ -L "$SD_BACKUP" ]; then verify "$SD_BACKUP" "$OLD_SHA" "$OLD_BYTES" || return 1; fi
    if [ -e "$SD_V9_BACKUP" ] || [ -L "$SD_V9_BACKUP" ]; then verify "$SD_V9_BACKUP" "$NEW_SHA" "$NEW_BYTES" || return 1; fi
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
    splash_facts || return 1
    verify "$IMG" "$CURRENT_SHA" "$CURRENT_BYTES" || return 1
    LAST_ATTR=$(attrs "$IMG") || return 1
    [ "$LAST_ATTR" = "$CURRENT_ATTR" ] || { bad 'target attributes changed during precheck'; return 1; }
    if [ "$SPLASH_STATE" = v8 ]; then save_splash_backup || return 1
    else emit 'SPLASH_SD_BACKUP=not_made; the unit no longer holds the v8 file'; fi
    verify "$SPLASH" "$SPLASH_SHA" "$SPLASH_BYTES" || return 1
    checkpoint 'PRECHECK_OK APPLICATION_WRITES=0' || return 1
}
save_sd_backup() {
    mkdir -p "$V9/backups" || return 1
    if [ -e "$SD_BACKUP" ] || [ -L "$SD_BACKUP" ]; then
        verify "$SD_BACKUP" "$OLD_SHA" "$OLD_BYTES" || return 1
    else
        checkpoint 'SD_LIVE_V8_BACKUP_BEGIN' || return 1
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
    checkpoint 'SD_LIVE_V8_BACKUP_VERIFIED' || return 1
}
load_saved_attrs() {
    regular "$SD_ATTR" || { bad 'live v8 attribute backup missing'; return 1; }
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
    [ "$ACTION" = RESTORE ] && { RB_SOURCE=$SD_V9_BACKUP; RB_SHA=$NEW_SHA; RB_BYTES=$NEW_BYTES; }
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
    splash_cleanup
    finish_ro
    persist_ro
    report_state
    return 1
}
interrupted() {
    trap '' 1 2 15
    write_failed 'interrupted by signal; backups/stages preserved'
    exit 1
}
# Skin steps that need no application write: SD backups and saved attributes.
skin_prepare() {
    if [ "$ACTION" = INSTALL ]; then
        save_sd_backup || { bad 'SD backup/attribute inventory failed; application untouched'; return 1; }
    else
        verify "$SD_BACKUP" "$OLD_SHA" "$OLD_BYTES" || return 1
        if [ -e "$SD_V9_BACKUP" ]; then verify "$SD_V9_BACKUP" "$NEW_SHA" "$NEW_BYTES" || return 1
        else
            cp "$IMG" "$SD_V9_BACKUP.partial" && verify "$SD_V9_BACKUP.partial" "$NEW_SHA" "$NEW_BYTES" && mv "$SD_V9_BACKUP.partial" "$SD_V9_BACKUP" && sync || { discard "$SD_V9_BACKUP.partial"; bad 'live v9 SD backup before restore failed'; return 1; }
        fi
    fi
    load_saved_attrs || { bad 'invalid saved v8 attributes'; return 1; }
    [ "$SAVED_ATTR" = "$CURRENT_ATTR" ] || { bad 'current owner/mode differs from saved predecessor'; return 1; }
    verify "$IMG" "$BEFORE_SHA" "$BEFORE_BYTES" || return 1
}
skin_write() {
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
    if ! finish_ro; then
        emit "RESULT=${ACTION}_BYTES_VERIFIED_BUT_REMOUNT_FAILED"
        write_failed 'application remount read-only failed'; return 1
    fi
}
# Order: splash staged first (proves persist is writable before the skin changes),
# then the skin, then the splash rename.
perform_write() {
    [ "$RELEASE_APPROVED" = 1 ] && [ "$SKIN3_CONFIRMED" = 1 ] || { bad 'RELEASE_LOCKED: report approval and verified selected skin3 are missing'; return 1; }
    BEFORE_SHA=$CURRENT_SHA; BEFORE_BYTES=$CURRENT_BYTES
    SKIN_CHANGE=1; SPLASH_CHANGE=1
    if [ "$ACTION" = RESTORE ]; then
        [ "$SKIN_STATE" = v8 ] && SKIN_CHANGE=0
        [ "$SPLASH_STATE" = v8 ] && SPLASH_CHANGE=0
    fi
    # Same animation before and after: it is verified by precheck and never staged or renamed.
    [ "$SPLASH_OLD_SHA" = "$SPLASH_NEW_SHA" ] && SPLASH_CHANGE=0
    emit "PLAN SKIN_CHANGE=$SKIN_CHANGE SPLASH_CHANGE=$SPLASH_CHANGE"
    if [ "$SKIN_CHANGE" = 1 ]; then skin_prepare || return 1; fi
    if [ "$SPLASH_CHANGE" = 1 ]; then splash_prepare || return 1; fi
    checkpoint "WRITE_BEGIN ACTION=$ACTION" || return 1
    if [ "$SPLASH_CHANGE" = 1 ]; then splash_stage || { write_failed 'splash staging failed'; return 1; }; fi
    if [ "$SKIN_CHANGE" = 1 ]; then skin_write || return 1; fi
    if [ "$SPLASH_CHANGE" = 1 ]; then splash_commit || return 1; fi
    PHASE=FINISH
    if ! persist_ro; then emit "RESULT=${ACTION}_BYTES_VERIFIED_BUT_REMOUNT_FAILED"; report_state; return 1; fi
    report_state
    checkpoint "RESULT=${ACTION}_VERIFIED; remove marker on PC; post-reboot visual/function checks still required" || emit 'LOG_WARNING=sync failed after verified write'
    return 0
}
neoui_main() {
    PHASE=PRECHECK; RW_ATTEMPTED=0; REPLACE_ATTEMPTED=0; REPLACED=0; RENAMED=0; ACTION=PRECHECK
    SPLASH_CHANGE=0; SP_STAGE_OWNED=0; SP_REPLACE_ATTEMPTED=0; SP_RENAMED=0; SP_REPLACED=0; PERSIST_RW=0
    trap interrupted 1 2 15
    if [ -e "$V9/DIAGNOSTIC_ONLY" ]; then bad 'leftover DIAGNOSTIC_ONLY marker'; return 1; fi
    if [ -e "$V9/INSTALL_V9_NOW" ] && [ -e "$V9/RESTORE_V8" ]; then bad 'conflicting INSTALL_V9_NOW/RESTORE_V8 markers'; return 1; fi
    [ -e "$V9/INSTALL_V9_NOW" ] && ACTION=INSTALL
    [ -e "$V9/RESTORE_V8" ] && ACTION=RESTORE
    emit "MODE=$ACTION RELEASE_APPROVED=$RELEASE_APPROVED"
    precheck || { emit 'END=FAILED_PRECHECK APPLICATION_WRITES=0'; return 1; }
    if [ "$ACTION" = PRECHECK ]; then emit 'END=PRECHECK_COMPLETE_NOT_INSTALL_AUTHORIZATION'; return 0; fi
    # Set by a caller with more checks to run before the first write. It can only end a run early.
    if [ "${NEOUI_CHECK_ONLY:-0}" = 1 ]; then emit "END=CHECK_ONLY_COMPLETE ACTION=$ACTION APPLICATION_WRITES=0"; return 0; fi
    if perform_write; then emit "END=${ACTION}_COMPLETED"; return 0; fi
    emit "END=FAILED ACTION=$ACTION PHASE=$PHASE; read exact outcome above; do not assume no change"
    return 1
}
