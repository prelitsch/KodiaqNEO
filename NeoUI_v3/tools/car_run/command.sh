#!/bin/sh
# M.I.B. launcher: SD writes only here; complete child stdout/stderr saved.
SD=/net/mmx/fs/sda0
V6="$SD/mod/neoui/v6"
RUN="$V6/run.sh"
SHA=/net/rcc/usr/bin/sha1sum
EXPECTED_RUN_SHA=@RUN_SHA@
LOG="$V6/NeoUI_v6_result.txt"
LOCK="$V6/.run-lock"
# Only commands already seen working on this unit. There is no rmdir, so the lock is a file.
MISSING=
for CMD in sh mkdir cat sync mount rm; do
    command -v "$CMD" >/dev/null 2>&1 || MISSING="$MISSING $CMD"
done
[ -z "$MISSING" ] || { echo "LOG_SETUP_FAILED=missing$MISSING; application untouched"; exit 1; }
[ -d "$V6" ] || { echo 'LOG_SETUP_FAILED=SD package directory missing; application untouched'; exit 1; }
PROBE="$V6/.log-probe-$$"
REMOUNT=not_needed
if ! (set -C; echo NEOUI_SD_LOG_TEST > "$PROBE") 2>/dev/null; then
    REMOUNT=attempted
    echo 'SD log is not writable; attempting the previously observed SD-only remount.'
    mount -uw "$SD/" || { echo 'LOG_SETUP_FAILED=SD remount failed; application untouched'; exit 1; }
    (set -C; echo NEOUI_SD_LOG_TEST > "$PROBE") || { echo 'LOG_SETUP_FAILED=SD probe failed; application untouched'; exit 1; }
fi
READBACK=$(cat "$PROBE") || { echo 'LOG_SETUP_FAILED=probe read failed; application untouched'; exit 1; }
[ "$READBACK" = NEOUI_SD_LOG_TEST ] || { echo 'LOG_SETUP_FAILED=probe readback mismatch; application untouched'; exit 1; }
rm "$PROBE" && sync || { echo 'LOG_SETUP_FAILED=probe cleanup/sync failed; application untouched'; exit 1; }
(set -C; echo NEOUI_RUN_LOCK > "$LOCK") 2>/dev/null || { echo 'LOG_SETUP_FAILED=run lock exists; preserve logs, stop and review; application untouched'; exit 1; }
mkdir -p "$V6/sessions" || { rm "$LOCK"; echo 'LOG_SETUP_FAILED=cannot create sessions; application untouched'; exit 1; }
N=1
while [ -e "$V6/sessions/session_$N.log" ]; do N=$((N+1)); done
SESSION="$V6/sessions/session_$N.log"
if ! (set -C; echo 'NEOUI_CAR_RUN_LOG=1' > "$SESSION"); then rm "$LOCK"; echo 'LOG_SETUP_FAILED=cannot create session; application untouched'; exit 1; fi
if ! (echo '--- SESSION BEGIN ---' >> "$LOG"); then rm "$LOCK"; echo 'LOG_SETUP_FAILED=cannot append persistent log; application untouched'; exit 1; fi
sync || { rm "$LOCK"; echo 'LOG_SETUP_FAILED=initial sync; application untouched'; exit 1; }
echo "Running NeoUI diagnostics; output is being saved to $SESSION"
echo 'Wait for RUN_EXIT and the exact result. Do not interrupt or reboot during a write.'
# Stays 1 if the session redirect itself fails.
RESULT=1
{
    echo "SESSION=$N SD_REMOUNT_RW=$REMOUNT"
    if [ -f "$RUN" ] && [ ! -L "$RUN" ]; then
        RUN_HASH_LINE=$("$SHA" "$RUN")
        HASH_STATUS=$?
        set -- $RUN_HASH_LINE
        if [ "$HASH_STATUS" -eq 0 ] && [ "$1" = "$EXPECTED_RUN_SHA" ]; then
            sh "$RUN"
            RESULT=$?
        else
            echo 'FAILED=entry script checksum mismatch/unavailable; mixed or damaged package; application untouched'
            RESULT=1
        fi
    else
        echo 'FAILED=run.sh missing or linked; application untouched'
        RESULT=1
    fi
    echo "LAUNCHER_CHILD_EXIT=$RESULT"
} >> "$SESSION" 2>&1
STATUS=$RESULT
sync
cat "$SESSION"
if ! cat "$SESSION" >> "$LOG"; then
    echo 'LOG_WARNING=aggregate append failed; use the numbered session file; inspect actual child outcome'
    STATUS=1
fi
echo '--- SESSION END ---' >> "$LOG" || STATUS=1
sync || STATUS=1
rm "$LOCK" || { echo 'LOG_WARNING=lock removal failed; preserve and review'; STATUS=1; }
echo "LAUNCHER_EXIT=$STATUS SESSION_FILE=$SESSION"
exit "$STATUS"
