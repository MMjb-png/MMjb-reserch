#!/bin/bash

set -u

BASE="/mnt/c/Users/amazm.MSI/MMjb-reserch"
LOG_DIR="$BASE/match_logs"
SHAN="$HOME/majiang-ai-test/shan.json.gz"
BOT="$HOME/bin/mjai-mortal"

mkdir -p "$LOG_DIR"

START=36
END=45

for i in $(seq "$START" "$END"); do
    output="$LOG_DIR/mortal_match_${i}.json"

    if [ -s "$output" ]; then
        echo "Skip: match $i already exists"
        continue
    fi

    echo "Starting match $i"

    mjai-test-server -t 1 \
        -s "$((i - 1))" \
        -i "$SHAN" \
        -o "$output" \
        "$BOT" "$BOT"

    result=$?

    if [ "$result" -ne 0 ] || [ ! -s "$output" ]; then
        echo "Match $i failed. Stopping."
        exit 1
    fi

    echo "Saved: $output"
done

echo "All matches completed."
