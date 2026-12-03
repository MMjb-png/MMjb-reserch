import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import mleague_to_mjai as converter

INPUT_DIR = ROOT / "data/mleague/raw/games_all"
OUTPUT_DIR = ROOT / "data/mleague/mjai"

files = sorted(INPUT_DIR.glob("*.json"))

success = 0
skipped = 0
failed = []

print("変換対象:", len(files), "試合")

for i, input_path in enumerate(files, 1):
    output_path = OUTPUT_DIR / f"{input_path.stem}.jsonl.gz"

    if output_path.exists():
        skipped += 1
        continue

    try:
        converter.main(input_path)
        success += 1

    except Exception as e:
        failed.append((input_path.name, str(e)))
        print(f"\nERROR: {input_path.name}: {e}")

    if i % 50 == 0:
        print(
            f"\n進捗: {i}/{len(files)} "
            f"成功={success} "
            f"既存={skipped} "
            f"失敗={len(failed)}"
        )

print("\n===== 変換結果 =====")
print("対象:", len(files))
print("今回の成功:", success)
print("既存:", skipped)
print("失敗:", len(failed))

if failed:
    failed_path = ROOT / "data/mleague/raw/failed_conversion.txt"
    failed_path.write_text(
        "\n".join(name for name, _ in failed) + "\n",
        encoding="utf-8",
    )

    print("失敗一覧:", failed_path)
    for name, error in failed[:20]:
        print(name, error)

print("出力先:", OUTPUT_DIR)
