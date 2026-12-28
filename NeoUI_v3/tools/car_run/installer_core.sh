#!/bin/sh
# POSIX/QNX install engine for the v6 skin and the navigation image file.
# Paths and release constants come only from run.sh.
# This file defines functions; sourcing it performs no filesystem operation.
emit() { echo "NeoUI_v6: $*"; }
checkpoint() { emit "$*" && sync; }
bad() { emit "FAILED=$*"; return 1; }
regular() { [ -f "$1" ] && [ ! -L "$1" ]; }
present() { [ -e "$1" ] || [ -L "$1" ]; }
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
# Same test without output, for checks whose caller reports the reason.
matches() { verify "$1" "$2" "$3" >/dev/null 2>&1; }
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
# ---- the two targets: S = skin3 images.mcf, N = navigation images.cff ----
# Loads the constants and the run state of one target into T_* variables.
use_target() {
    P=$1
    case "$P" in
    S) LABEL=SKIN; T_IMG=$IMG; T_OLD_NAME=v5; T_NEW_NAME=v6
       T_OLD_SHA=$OLD_SHA; T_OLD_SHA256=$OLD_SHA256; T_OLD_BYTES=$OLD_BYTES
       T_NEW_SHA=$NEW_SHA; T_NEW_SHA256=$NEW_SHA256; T_NEW_BYTES=$NEW_BYTES
       T_PAYLOAD=$PAYLOAD; T_SD_BACKUP=$SD_BACKUP; T_SD_ATTR=$SD_ATTR; T_SD_NEW=$SD_NEW_BACKUP
       T_DEV=$DEV_BACKUP; T_STAGE=$STAGE; T_RSTAGE=$RESTORE_STAGE ;;
    N) LABEL=NAV; T_IMG=$NAV; T_OLD_NAME=original; T_NEW_NAME=neoui
       T_OLD_SHA=$NAV_OLD_SHA; T_OLD_SHA256=$NAV_OLD_SHA256; T_OLD_BYTES=$NAV_OLD_BYTES
       T_NEW_SHA=$NAV_NEW_SHA; T_NEW_SHA256=$NAV_NEW_SHA256; T_NEW_BYTES=$NAV_NEW_BYTES
       T_PAYLOAD=$NAV_PAYLOAD; T_SD_BACKUP=$NAV_SD_BACKUP; T_SD_ATTR=$NAV_SD_ATTR; T_SD_NEW=$NAV_SD_NEW_BACKUP
       T_DEV=$NAV_DEV_BACKUP; T_STAGE=$NAV_STAGE; T_RSTAGE=$NAV_RESTORE_STAGE ;;
    esac
    for V in STATE ATTR PROBLEM LEFTOVERS CHANGE ATTEMPTED RENAMED DONE; do eval "T_$V=\$${P}_$V"; done
    if [ "$ACTION" = RESTORE ]; then
        T_SOURCE=$T_SD_BACKUP; T_SHA=$T_OLD_SHA; T_BYTES=$T_OLD_BYTES
        T_UNDO=$T_SD_NEW; T_BEFORE_SHA=$T_NEW_SHA; T_BEFORE_BYTES=$T_NEW_BYTES
    else
        T_SOURCE=$T_PAYLOAD; T_SHA=$T_NEW_SHA; T_BYTES=$T_NEW_BYTES
        T_UNDO=$T_DEV; T_BEFORE_SHA=$T_OLD_SHA; T_BEFORE_BYTES=$T_OLD_BYTES
    fi
}
mark() { eval "${P}_$1=\$2"; eval "T_$1=\$2"; }
# A problem with one target stops everything, except in RESTORE, where it excludes
# only that target and is reported, so the other one can still be restored.
problem() {
    if [ "$ACTION" = RESTORE ]; then emit "TARGET_BLOCKED=$LABEL reason=$*"; mark PROBLEM "$*"; return 0; fi
    bad "$LABEL: $*"
}
kib() { echo $(( ($1+1023)/1024 )); }
inspect_target() {
    mark STATE unreadable
    regular "$T_IMG" || { problem 'target missing or linked'; return $?; }
    echo "${LABEL}_LS_RAW:"; ls -ldn "$T_IMG"
    CUR_SHA=$(file_sha1 "$T_IMG") || { problem 'current hash unavailable'; return $?; }
    CUR_BYTES=$(size "$T_IMG") || { problem 'current size unavailable'; return $?; }
    CUR_ATTR=$(attrs "$T_IMG") || { problem 'unrecognized numeric owner/mode'; return $?; }
    mark ATTR "$CUR_ATTR"
    if [ "$CUR_SHA" = "$T_OLD_SHA" ] && [ "$CUR_BYTES" = "$T_OLD_BYTES" ]; then mark STATE old; NAME=$T_OLD_NAME
    elif [ "$CUR_SHA" = "$T_NEW_SHA" ] && [ "$CUR_BYTES" = "$T_NEW_BYTES" ]; then mark STATE new; NAME=$T_NEW_NAME
    else mark STATE unknown; NAME=UNKNOWN; fi
    emit "${LABEL}_TARGET=$T_IMG STATE=$NAME SHA1=$CUR_SHA BYTES=$CUR_BYTES ATTR=$CUR_ATTR"
    [ "$T_STATE" != unknown ] || { problem "unrecognised file SHA1=$CUR_SHA BYTES=$CUR_BYTES"; return $?; }
    for F in "$T_STAGE" "$T_RSTAGE" "$T_SD_BACKUP.partial" "$T_SD_NEW.partial"; do
        present "$F" || continue
        if [ "$ACTION" = RESTORE ]; then emit "LEFTOVER_FOUND=$F"; mark LEFTOVERS 1
        else problem "leftover file of an interrupted run; preserve logs, then RESTORE_V5 clears it: $F"; return 1; fi
    done
    if [ "$ACTION" = RESTORE ] && present "$T_DEV.partial"; then emit "LEFTOVER_FOUND=$T_DEV.partial"; mark LEFTOVERS 1; fi
    # A RESTORE does not read the backup on the unit, and needs the SD backups only for a changed file.
    if present "$T_DEV" && ! matches "$T_DEV" "$T_OLD_SHA" "$T_OLD_BYTES"; then
        if [ "$ACTION" = RESTORE ]; then emit "WARNING=backup on the unit is invalid and is not used by restore: $T_DEV"
        else problem "existing backup on the unit is invalid: $T_DEV"; return 1; fi
    fi
    if [ "$ACTION" != RESTORE ] || [ "$T_STATE" = new ]; then
        if present "$T_SD_BACKUP"; then
            matches "$T_SD_BACKUP" "$T_OLD_SHA" "$T_OLD_BYTES" || { problem "existing SD backup is invalid: $T_SD_BACKUP"; return $?; }
        fi
        if present "$T_SD_NEW"; then
            matches "$T_SD_NEW" "$T_NEW_SHA" "$T_NEW_BYTES" || { problem "existing SD backup is invalid: $T_SD_NEW"; return $?; }
        fi
    fi
    if [ "$ACTION" = RESTORE ] && [ "$T_STATE" = new ]; then
        matches "$T_SD_BACKUP" "$T_OLD_SHA" "$T_OLD_BYTES" || { problem "live SD backup of the original is missing or invalid: $T_SD_BACKUP"; return $?; }
        regular "$T_SD_ATTR" && [ "$(cat "$T_SD_ATTR")" = "$T_ATTR" ] || { problem 'saved owner/mode is missing or differs from the current file'; return $?; }
    fi
    if command -v sha256sum >/dev/null 2>&1; then
        CURRENT256=$(sha256sum "$T_IMG") || { problem 'optional SHA256 failed'; return $?; }
        echo "$CURRENT256"
        EXPECT256=$T_OLD_SHA256; [ "$T_STATE" = new ] && EXPECT256=$T_NEW_SHA256
        GOT256=$(echo "$CURRENT256" | awk 'NR==1{v=$1}END{if(NR!=1||length(v)!=64)exit 1;print v}') || { problem 'optional SHA256 unreadable'; return $?; }
        [ "$GOT256" = "$EXPECT256" ] || { problem 'optional SHA256 mismatch'; return $?; }
    else emit "${LABEL}_CURRENT_SHA256=UNKNOWN"; fi
}
# Decides what a RESTORE can touch and says what it cannot.
plan_restore() {
    ANY=0; SKIPPED=
    for P in S N; do
        use_target "$P"
        if [ -n "$T_PROBLEM" ]; then
            if [ "$T_STATE" = old ]; then emit "${LABEL}_RESTORE=not_needed (already $T_OLD_NAME)"
            else SKIPPED="$SKIPPED $LABEL"; emit "RESTORE_SKIPPED=$LABEL left untouched; $T_PROBLEM"; fi
        elif [ "$T_STATE" = new ]; then mark CHANGE 1; ANY=1; emit "${LABEL}_RESTORE=planned"
        else emit "${LABEL}_RESTORE=not_needed (already $T_OLD_NAME)"; fi
        # Leftovers are cleared only beside a file that was positively identified.
        if [ "$T_LEFTOVERS" = 1 ] && { [ "$T_STATE" = old ] || [ "$T_STATE" = new ]; }; then ANY=1; else mark LEFTOVERS 0; fi
    done
    [ "$ANY" = 1 ] || { bad "nothing to restore${SKIPPED:+; not restorable:$SKIPPED}"; return 1; }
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
    verify "$NAV_PAYLOAD" "$NAV_NEW_SHA" "$NAV_NEW_BYTES" || return 1
    verify "$REF_V5" "$OLD_SHA" "$OLD_BYTES" || return 1
    verify "$REF_NAV" "$NAV_OLD_SHA" "$NAV_OLD_BYTES" || return 1
    verify "$REF_V4" "$V4_SHA" "$V4_BYTES" || return 1
    verify "$REF_V3" "$V3_SHA" "$V3_BYTES" || return 1
    verify "$REF_MIB" "$MIB_SHA" "$MIB_BYTES" || return 1
    emit 'PACKAGE_FILES_VERIFIED'
    use_target S
    for SPEC in "images.res:$IMAGES_RES_SHA" "viewhandler.zip:$VIEW_SHA" "ambienceColorMap.res:$AMBIENCE_SHA" "info.txt:$INFO_SHA"; do
        NAME=${SPEC%%:*}; EXPECTED=${SPEC#*:}; F="$SKIN/$NAME"
        regular "$F" || { problem "metadata absent/linked: $NAME" || return 1; continue; }
        MH=$(file_sha1 "$F") || { problem "metadata hash unavailable: $NAME" || return 1; continue; }
        emit "METADATA_$NAME=$MH"
        [ "$MH" = "$EXPECTED" ] || { problem "metadata hash mismatch: $NAME" || return 1; }
    done
    echo 'SKIN_INFO_RAW_BEGIN'; cat "$SKIN/info.txt"; echo; echo 'SKIN_INFO_RAW_END'
    # Read only. The navigation file was built against exactly this configuration.
    CONFIG_SHA=$(file_sha1 "$NAV_CONFIG") || CONFIG_SHA=UNKNOWN
    emit "NAV_CONFIG=$NAV_CONFIG SHA1=$CONFIG_SHA"
    if [ "$CONFIG_SHA" != "$NAV_CONFIG_SHA" ]; then
        if [ "$ACTION" = RESTORE ]; then emit 'WARNING=navigation resourceConfig.xml differs; the original image file is still restorable'
        else bad 'navigation resourceConfig.xml differs from the one the images were built for'; return 1; fi
    fi
    for P in S N; do
        use_target "$P"
        inspect_target || return 1
    done
    emit "CURRENT_STATE SKIN=$(state_of S) NAV=$(state_of N)"
    if [ "$ACTION" = INSTALL ]; then
        [ "$S_STATE" = old ] && [ "$N_STATE" = old ] || { bad 'INSTALL requires the exact v5 skin and the original navigation file; after a partial run use RESTORE_V5 first'; return 1; }
        S_CHANGE=1; N_CHANGE=1
    elif [ "$ACTION" = RESTORE ]; then plan_restore || return 1
    fi
    emit "SELECTED_SKIN=UNKNOWN RELEASE_SKIN3_OBSERVATION_CONFIRMED=$SKIN3_CONFIRMED"
    emit 'UTC=UNKNOWN_IF_NO_DATE; freshness is enforced by this same-invocation precheck'
    emit 'DEVICE_HASH_GATE=SHA1_PLUS_EXACT_SIZE; PC package uses SHA1 and SHA256'
    REQUIRED_APP=102400; REQUIRED_SD=8192
    for P in S N; do
        use_target "$P"
        [ "$ACTION" = RESTORE ] && [ "$T_CHANGE" != 1 ] && continue
        MAX_BYTES=$T_OLD_BYTES; [ "$T_NEW_BYTES" -gt "$MAX_BYTES" ] && MAX_BYTES=$T_NEW_BYTES
        # Install: backup, staged copy, rollback copy. Restore: staged copy, rollback copy.
        if [ "$ACTION" = RESTORE ]; then NEED=$(( $(kib $T_OLD_BYTES) + $(kib $MAX_BYTES) ))
        else NEED=$(( $(kib $T_OLD_BYTES) + $(kib $T_NEW_BYTES) + $(kib $MAX_BYTES) )); fi
        REQUIRED_APP=$(( REQUIRED_APP + NEED ))
        REQUIRED_SD=$(( REQUIRED_SD + $(kib $MAX_BYTES) ))
    done
    read_space "$APP" /mnt/app /net/mmx/mnt/app || { bad 'ambiguous app df'; return 1; }; APP_FREE=$SPACE_FREE
    read_space "$SD" /fs/sda0 /net/mmx/fs/sda0 || { bad 'ambiguous SD df'; return 1; }; SD_FREE=$SPACE_FREE
    emit "APP_FREE_KIB=$APP_FREE APP_REQUIRED_KIB=$REQUIRED_APP SD_FREE_KIB=$SD_FREE SD_REQUIRED_KIB=$REQUIRED_SD"
    [ "$APP_FREE" -ge "$REQUIRED_APP" ] && [ "$SD_FREE" -ge "$REQUIRED_SD" ] || { bad 'insufficient capacity'; return 1; }
    echo 'MOUNTS_RAW_BEGIN'; mount || return 1; echo 'MOUNTS_RAW_END'
    for P in S N; do
        use_target "$P"
        [ -z "$T_PROBLEM" ] || continue
        CUR_SHA=$T_OLD_SHA; CUR_BYTES=$T_OLD_BYTES
        [ "$T_STATE" = new ] && { CUR_SHA=$T_NEW_SHA; CUR_BYTES=$T_NEW_BYTES; }
        verify "$T_IMG" "$CUR_SHA" "$CUR_BYTES" || return 1
        LAST_ATTR=$(attrs "$T_IMG") || return 1
        [ "$LAST_ATTR" = "$T_ATTR" ] || { bad "$LABEL attributes changed during precheck"; return 1; }
    done
    checkpoint 'PRECHECK_OK APPLICATION_WRITES=0' || return 1
}
# Name of the file a target held during the precheck.
state_of() {
    case "$1" in S) OLD_NAME=v5; NEW_NAME=v6; CODE=$S_STATE ;; N) OLD_NAME=original; NEW_NAME=neoui; CODE=$N_STATE ;; esac
    case "$CODE" in old) echo "$OLD_NAME" ;; new) echo "$NEW_NAME" ;; *) echo UNKNOWN ;; esac
}
# copy_to_sd DESTINATION SHA BYTES: verified copy of the current target.
copy_to_sd() {
    if present "$1"; then verify "$1" "$2" "$3"; return $?; fi
    checkpoint "${LABEL}_SD_BACKUP_BEGIN=$1" || return 1
    cp "$T_IMG" "$1.partial" && verify "$1.partial" "$2" "$3" || { discard "$1.partial"; bad "$LABEL SD backup copy failed"; return 1; }
    mv "$1.partial" "$1" && sync || return 1
    verify "$1" "$2" "$3"
}
# Everything a target needs that is not an application write.
prepare_target() {
    mkdir -p "$V6/backups" || return 1
    if [ "$ACTION" = INSTALL ]; then
        copy_to_sd "$T_SD_BACKUP" "$T_OLD_SHA" "$T_OLD_BYTES" || return 1
        if present "$T_SD_ATTR"; then
            regular "$T_SD_ATTR" || return 1
            SAVED=$(cat "$T_SD_ATTR") || return 1
            [ "$SAVED" = "$T_ATTR" ] || { bad "$LABEL existing SD attribute backup differs"; return 1; }
        else
            echo "$T_ATTR" > "$T_SD_ATTR" || return 1
            sync || return 1
        fi
    else
        verify "$T_SD_BACKUP" "$T_OLD_SHA" "$T_OLD_BYTES" || return 1
        # A leftover partial copy would be overwritten here; it is ours and the target is verified.
        copy_to_sd "$T_SD_NEW" "$T_NEW_SHA" "$T_NEW_BYTES" || return 1
    fi
    regular "$T_SD_ATTR" || { bad "$LABEL attribute backup missing"; return 1; }
    SAVED=$(cat "$T_SD_ATTR") || return 1
    echo "$SAVED" | awk 'NF==3 && $1~/^[0-7][0-7][0-7]$/ && $2~/^[0-9]+$/ && $3~/^[0-9]+$/ {ok=1} END{if(NR!=1||!ok)exit 1}' || { bad "$LABEL saved attributes invalid"; return 1; }
    [ "$SAVED" = "$T_ATTR" ] || { bad "$LABEL current owner/mode differs from saved predecessor"; return 1; }
    verify "$T_IMG" "$T_BEFORE_SHA" "$T_BEFORE_BYTES" || return 1
    checkpoint "${LABEL}_SD_BACKUP_VERIFIED=$T_SD_BACKUP SHA1=$T_OLD_SHA"
}
# Removes our own temporary files left by an interrupted run.
clear_leftovers() {
    for F in "$T_STAGE" "$T_RSTAGE" "$T_DEV.partial" "$T_SD_BACKUP.partial" "$T_SD_NEW.partial"; do
        present "$F" || continue
        LEFT_SHA=$(file_sha1 "$F") || LEFT_SHA=UNKNOWN
        emit "LEFTOVER=$F SHA1=$LEFT_SHA"
        rm "$F" || { bad "cannot remove leftover $F"; return 1; }
        emit "LEFTOVER_REMOVED=$F"
    done
}
device_backup() {
    if present "$T_DEV"; then verify "$T_DEV" "$T_OLD_SHA" "$T_OLD_BYTES"; return $?; fi
    cp "$T_IMG" "$T_DEV.partial" && set_attrs_as "$T_DEV.partial" "$T_ATTR" && verify "$T_DEV.partial" "$T_OLD_SHA" "$T_OLD_BYTES" && sync && mv "$T_DEV.partial" "$T_DEV" && sync || return 1
    checkpoint "${LABEL}_DEVICE_BACKUP_VERIFIED=$T_DEV"
}
stage_target() {
    checkpoint "${LABEL}_STAGING_BEGIN" || return 1
    cp "$T_SOURCE" "$T_STAGE" && set_attrs_as "$T_STAGE" "$T_ATTR" && verify "$T_STAGE" "$T_SHA" "$T_BYTES" && sync
}
commit_target() {
    verify "$T_IMG" "$T_BEFORE_SHA" "$T_BEFORE_BYTES" || { write_failed "$LABEL target changed before rename"; return 1; }
    NOW_ATTR=$(attrs "$T_IMG") || { write_failed "$LABEL cannot inspect predecessor attributes"; return 1; }
    [ "$NOW_ATTR" = "$T_ATTR" ] || { write_failed "$LABEL predecessor attributes changed"; return 1; }
    verify "$T_STAGE" "$T_SHA" "$T_BYTES" || { write_failed "$LABEL staged file changed before rename"; return 1; }
    checkpoint "${LABEL}_RENAME_BEGIN" || { write_failed "$LABEL log/sync failed before rename"; return 1; }
    mark ATTEMPTED 1
    if mv "$T_STAGE" "$T_IMG"; then mark RENAMED 1; else write_failed "$LABEL rename failed"; return 1; fi
    sync || { write_failed "$LABEL sync failed after rename"; return 1; }
    verify "$T_IMG" "$T_SHA" "$T_BYTES" || { write_failed "$LABEL identity mismatch after replacement"; return 1; }
    FINAL_ATTR=$(attrs "$T_IMG") || { write_failed "$LABEL attributes unreadable after replacement"; return 1; }
    [ "$FINAL_ATTR" = "$T_ATTR" ] || { write_failed "$LABEL attributes mismatch after replacement"; return 1; }
    mark DONE 1; mark ATTEMPTED 0
    checkpoint "${LABEL}_REPLACED_VERIFIED=$T_SHA" || { write_failed "$LABEL log/sync failed after replacement"; return 1; }
}
rollback_target() {
    emit "${LABEL}_ROLLBACK_BEGIN=exact_predecessor_SHA1_$T_BEFORE_SHA"
    verify "$T_UNDO" "$T_BEFORE_SHA" "$T_BEFORE_BYTES" || { emit "CRITICAL=${LABEL}_ROLLBACK_BACKUP_INVALID"; return 1; }
    ! present "$T_RSTAGE" || { emit "CRITICAL=${LABEL}_ROLLBACK_STAGE_ALREADY_EXISTS"; return 1; }
    cp "$T_UNDO" "$T_RSTAGE" && set_attrs_as "$T_RSTAGE" "$T_ATTR" && verify "$T_RSTAGE" "$T_BEFORE_SHA" "$T_BEFORE_BYTES" || { emit "CRITICAL=${LABEL}_ROLLBACK_STAGE_FAILED"; return 1; }
    sync && mv "$T_RSTAGE" "$T_IMG" || { emit "CRITICAL=${LABEL}_ROLLBACK_RENAME_OR_SYNC_FAILED"; return 1; }
    # The predecessor is in place; a failed sync is reported but does not undo that.
    sync || emit "WARNING=sync failed after $LABEL rollback rename; durability unconfirmed, do not reboot yet"
    verify "$T_IMG" "$T_BEFORE_SHA" "$T_BEFORE_BYTES" || { emit "CRITICAL=${LABEL}_ROLLBACK_FINAL_HASH_FAILED"; return 1; }
    RA=$(attrs "$T_IMG") || return 1
    [ "$RA" = "$T_ATTR" ] || { emit "CRITICAL=${LABEL}_ROLLBACK_ATTRIBUTES_FAILED"; return 1; }
    mark ATTEMPTED 0; mark DONE 0
    checkpoint "${LABEL}_ROLLBACK_VERIFIED=$T_BEFORE_SHA" || emit 'LOG_WARNING=sync failed after verified rollback'
    return 0
}
rollback_or_report() { rollback_target || emit "CRITICAL=${LABEL}_ROLLBACK_FAILED; do not reboot or switch off; keep the SD card"; }
# Removes only a temporary file that this run itself created; precheck refused any pre-existing one.
discard() {
    present "$1" || return 0
    if rm "$1"; then emit "DISCARDED_INCOMPLETE=$1"; else emit "WARNING=cannot remove $1; later runs will stop until reviewed"; fi
}
finish_ro() {
    [ "$RW_ATTEMPTED" = 1 ] || return 0
    if mount -ur "$APP"; then RW_ATTEMPTED=0; emit 'APP_REMOUNT_RO_COMMAND=OK'; return 0; fi
    emit 'CRITICAL=APP_REMOUNT_RO_FAILED; do not reboot; preserve session log'
    return 1
}
# What is on the unit now, read back after any write attempt.
report_state() {
    NOW_S=UNKNOWN; NOW_N=UNKNOWN
    if NOW_SHA=$(file_sha1 "$IMG"); then
        [ "$NOW_SHA" = "$OLD_SHA" ] && NOW_S=v5
        [ "$NOW_SHA" = "$NEW_SHA" ] && NOW_S=v6
    fi
    if NOW_SHA=$(file_sha1 "$NAV"); then
        [ "$NOW_SHA" = "$NAV_OLD_SHA" ] && NOW_N=original
        [ "$NOW_SHA" = "$NAV_NEW_SHA" ] && NOW_N=neoui
    fi
    emit "FINAL_STATE SKIN=$NOW_S NAV=$NOW_N"
    case "$NOW_S/$NOW_N" in
        *UNKNOWN*) emit 'STATE_WARNING=a file is not recognised; read the lines above before rebooting' ;;
        v5/neoui|v6/original) emit 'MIXED_STATE=both files are known good but only one is updated; RESTORE_V5 returns both to the starting point' ;;
    esac
}
# Undoes what this run did to the unit. INSTALL is one transaction over both files.
# RESTORE keeps a file that is already verified back on its original: only the failed one is undone.
write_failed() {
    # A second signal must not interrupt the rollback.
    trap '' 1 2 15
    emit "FAILED=$* PHASE=$PHASE"
    for P in N S; do
        use_target "$P"
        [ "$T_CHANGE" = 1 ] || continue
        if [ "$T_DONE" = 1 ]; then
            if [ "$COMMITTED" = 1 ] || [ "$ACTION" = RESTORE ]; then emit "${LABEL}_RESULT=new_bytes_verified_in_place"
            else emit "${LABEL}_RESULT=rolling_back_because_the_other_file_failed"; rollback_or_report; fi
        elif [ "$T_ATTEMPTED" = 1 ]; then
            # A failed mv can still have changed the target; inspect rather than assume.
            if [ "$T_RENAMED" = 0 ] && verify "$T_IMG" "$T_BEFORE_SHA" "$T_BEFORE_BYTES"; then emit "${LABEL}_RESULT=predecessor_bytes_still_present"; discard "$T_STAGE"
            else rollback_or_report; fi
        else
            emit "${LABEL}_RESULT=target_not_replaced"
            # Drop this run's partial files only while the target is proven to be the predecessor.
            if verify "$T_IMG" "$T_BEFORE_SHA" "$T_BEFORE_BYTES"; then discard "$T_STAGE"; discard "$T_DEV.partial"; fi
        fi
    done
    finish_ro
    report_state
    return 1
}
interrupted() {
    trap '' 1 2 15
    write_failed 'interrupted by signal; backups/stages preserved'
    exit 1
}
# Order: SD backups of both, one remount, unit backups of both, both staged and verified,
# then the two renames back to back.
perform_write() {
    [ "$RELEASE_APPROVED" = 1 ] && [ "$SKIN3_CONFIRMED" = 1 ] || { bad 'RELEASE_LOCKED: report approval and verified selected skin3 are missing'; return 1; }
    [ "$NAV_APPROVED" = 1 ] || { bad 'RELEASE_LOCKED: navigation file approval is missing'; return 1; }
    emit "PLAN SKIN_CHANGE=$S_CHANGE NAV_CHANGE=$N_CHANGE"
    for P in S N; do
        use_target "$P"
        [ "$T_CHANGE" = 1 ] || continue
        prepare_target || { bad "$LABEL SD backup/attribute step failed; application untouched"; return 1; }
    done
    checkpoint "WRITE_BEGIN ACTION=$ACTION" || return 1
    PHASE=REMOUNT_RW; RW_ATTEMPTED=1
    mount -uw "$APP" || { write_failed 'cannot remount application writable'; return 1; }
    if [ "$ACTION" = RESTORE ]; then
        PHASE=LEFTOVERS
        for P in S N; do
            use_target "$P"
            [ "$T_LEFTOVERS" = 1 ] || continue
            clear_leftovers || { write_failed 'leftover removal failed'; return 1; }
        done
    else
        PHASE=DEVICE_BACKUP
        for P in S N; do
            use_target "$P"
            device_backup || { write_failed "$LABEL device backup failed"; return 1; }
        done
    fi
    PHASE=STAGING
    for P in S N; do
        use_target "$P"
        [ "$T_CHANGE" = 1 ] || continue
        stage_target || { write_failed "$LABEL staging failed"; return 1; }
    done
    PHASE=REPLACING
    for P in S N; do
        use_target "$P"
        [ "$T_CHANGE" = 1 ] || continue
        commit_target || return 1
    done
    COMMITTED=1; PHASE=FINISH
    if ! finish_ro; then
        emit "RESULT=${ACTION}_BYTES_VERIFIED_BUT_REMOUNT_FAILED"
        write_failed 'application remount read-only failed'; return 1
    fi
    report_state
    if [ -n "$SKIPPED" ]; then
        checkpoint "RESULT=RESTORE_PARTIAL; NOT restored:$SKIPPED; remove marker on PC and bring the logs back" || emit 'LOG_WARNING=sync failed after partial restore'
        return 2
    fi
    checkpoint "RESULT=${ACTION}_VERIFIED; remove marker on PC; post-reboot visual/function checks still required" || emit 'LOG_WARNING=sync failed after verified write'
    return 0
}
neoui_main() {
    PHASE=PRECHECK; RW_ATTEMPTED=0; COMMITTED=0; SKIPPED=; ACTION=PRECHECK
    for P in S N; do for V in STATE ATTR PROBLEM; do eval "${P}_$V="; done; for V in LEFTOVERS CHANGE ATTEMPTED RENAMED DONE; do eval "${P}_$V=0"; done; done
    trap interrupted 1 2 15
    if [ -e "$V6/DIAGNOSTIC_ONLY" ]; then bad 'leftover DIAGNOSTIC_ONLY marker'; return 1; fi
    if [ -e "$V6/INSTALL_V6_NOW" ] && [ -e "$V6/RESTORE_V5" ]; then bad 'conflicting INSTALL_V6_NOW/RESTORE_V5 markers'; return 1; fi
    [ -e "$V6/INSTALL_V6_NOW" ] && ACTION=INSTALL
    [ -e "$V6/RESTORE_V5" ] && ACTION=RESTORE
    emit "MODE=$ACTION RELEASE_APPROVED=$RELEASE_APPROVED NAV_APPROVED=$NAV_APPROVED"
    precheck || { emit 'END=FAILED_PRECHECK APPLICATION_WRITES=0'; return 1; }
    if [ "$ACTION" = PRECHECK ]; then emit 'END=PRECHECK_COMPLETE_NOT_INSTALL_AUTHORIZATION'; return 0; fi
    perform_write
    case $? in
        0) emit "END=${ACTION}_COMPLETED"; return 0 ;;
        2) emit 'END=RESTORE_PARTIAL'; return 2 ;;
    esac
    emit "END=FAILED ACTION=$ACTION PHASE=$PHASE; read exact outcome above; do not assume no change"
    return 1
}
