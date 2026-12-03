#!/bin/bash
set -u

BASE="/mnt/c/Users/amazm.MSI/MMjb-reserch"
LOG_DIR="$BASE/match_logs/low_score_vs_base_1v3"
SHAN="$HOME/majiang-ai-test/shan.json.gz"

BOT_BASE="$BASE/match_scripts/mjai-mortal-base"
BOT_LOW="$BASE/match_scripts/mjai-mortal-low-score"

START=1
END=800

mkdir -p "$LOG_DIR"

if [ ! -s "$SHAN" ]; then
    echo "ERROR: Shan file not found: $SHAN"
    exit 1
fi

echo "===== 1 vs 3: Low-score model vs Base ====="
echo "Challenger: Low-score 604000 steps"
echo "Champion:   Base 582500 steps x 3"
echo "Games:      $START - $END"
echo "Log dir:    $LOG_DIR"
echo

for i in $(seq "$START" "$END"); do
    output="$LOG_DIR/game_$(printf '%04d' "$i").json"
    logfile="$LOG_DIR/game_$(printf '%04d' "$i").log"

    if [ -s "$output" ]; then
        # Skip only if the JSON file is valid and contains a game.
        if python -c 'import json,sys; d=json.load(open(sys.argv[1])); sys.exit(0 if d else 1)' "$output" 2>/dev/null; then
            echo "[$i/$END] Skip: already completed"
            continue
        else
            echo "[$i/$END] Invalid existing log; rerunning"
            rm -f "$output"
        fi
    fi

    echo "[$i/$END] Starting match"

    mjai-test-server \
        -t 1 \
        -s "$((i - 1))" \
        -i "$SHAN" \
        -o "$output" \
        "$BOT_BASE" \
        "$BOT_LOW" \
        > "$logfile" 2>&1

    result=$?

    if [ "$result" -ne 0 ] || [ ! -s "$output" ]; then
        echo "ERROR: Match $i failed."
        tail -50 "$logfile"
        exit 1
    fi

    if ! python -c 'import json,sys; d=json.load(open(sys.argv[1])); sys.exit(0 if len(d)==1 else 1)' "$output" 2>/dev/null; then
        echo "ERROR: Match $i produced invalid/incomplete JSON."
        tail -50 "$logfile"
        exit 1
    fi

    echo "[$i/$END] Saved"
done

echo
echo "All matches completed."
