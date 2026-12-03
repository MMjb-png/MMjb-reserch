#!/usr/bin/env bash
set -u
set -o pipefail

DATA_ROOT="data"
BASE="data/tenhou"
LOG="$BASE/conversion_80_20.log"

command -v zstd >/dev/null || {
    echo "ERROR: zstdが見つかりません"
    exit 1
}

command -v gzip >/dev/null || {
    echo "ERROR: gzipが見つかりません"
    exit 1
}

total=0
converted=0
skipped=0
failed=0

convert_list() {
    local list="$1"
    local output_root="$2"

    if [ ! -f "$list" ]; then
        echo "ERROR: 一覧ファイルがありません: $list"
        return 1
    fi

    echo
    echo "===== $output_root の変換開始 ====="

    while IFS= read -r rel || [ -n "$rel" ]; do
        [ -z "$rel" ] && continue

        total=$((total + 1))

        local src="$DATA_ROOT/$rel"
        local year
        local filename
        local out_dir
        local dst
        local tmp

        year=$(basename "$(dirname "$src")" | sed 's/tenhou-houou-//')
        filename=$(basename "$src" .mjai.json.zst)
        out_dir="$output_root/$year"
        dst="$out_dir/$filename.jsonl.gz"
        tmp="$dst.tmp.$$"

        if [ -s "$dst" ]; then
            skipped=$((skipped + 1))
            continue
        fi

        if [ ! -f "$src" ]; then
            echo "SOURCE_MISSING: $src" >> "$LOG"
            failed=$((failed + 1))
            continue
        fi

        mkdir -p "$out_dir"

        if zstd -dc "$src" | gzip -c > "$tmp"; then
            mv "$tmp" "$dst"
            converted=$((converted + 1))
        else
            rm -f "$tmp"
            echo "CONVERSION_ERROR: $src" >> "$LOG"
            failed=$((failed + 1))
        fi

        if (( total % 1000 == 0 )); then
            printf '\r処理数: %s / 2,512,433 | 成功: %s | スキップ: %s | エラー: %s' \
                "$total" "$converted" "$skipped" "$failed"
        fi

    done < "$list"

    echo
    echo "===== $output_root の変換終了 ====="
}

touch "$LOG"

convert_list "$BASE/splits_80_20/train_files.txt" \
    "$BASE/mortal_train_all" || exit 1

convert_list "$BASE/splits_80_20/test_files.txt" \
    "$BASE/mortal_test_all" || exit 1

echo
echo "===== 全変換結果 ====="
echo "処理対象数: $total"
echo "新規変換数: $converted"
echo "スキップ数: $skipped"
echo "エラー数: $failed"
echo "エラーログ: $LOG"

if (( failed > 0 )); then
    echo "変換エラーがあります。ログを確認してください。"
    exit 1
fi
