import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data/mleague/raw/games_all"
MJAI_DIR = ROOT / "data/mleague/mjai"
CONVERTER = ROOT / "tools/mleague_to_mjai.py"

failed = sorted(
    p for p in RAW_DIR.glob("*.json")
    if not (MJAI_DIR / f"{p.stem}.jsonl.gz").exists()
)

print("失敗試合数:", len(failed))

results = []

for i, path in enumerate(failed, 1):
    result = subprocess.run(
        [sys.executable, str(CONVERTER), str(path)],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )

    output = result.stdout + "\n" + result.stderr

    lines = [
        line.strip()
        for line in output.splitlines()
        if any(word in line for word in (
            "Insufficient",
            "Unexpected",
            "Invalid",
            "No rounds found",
            "Error",
            "error",
        ))
    ]

    error = " | ".join(lines[-5:]) if lines else (
        f"終了コード {result.returncode}"
    )

    results.append((path.stem, result.returncode, error))

    print(f"[{i:02}/{len(failed)}] {path.stem}")
    print(" ", error)

print("\n===== エラー別集計 =====")

from collections import Counter
counts = Counter()

for game_id, returncode, error in results:
    if "InsufficientDoraIndicators" in error:
        category = "InsufficientDoraIndicators"
    elif "InsufficientTakes" in error:
        category = "InsufficientTakes"
    elif "UnexpectedNaki" in error:
        category = "UnexpectedNaki"
    elif "InvalidNaki" in error:
        category = "InvalidNaki"
    elif "InvalidJSON" in error:
        category = "InvalidJSON"
    elif "No rounds found" in error:
        category = "No rounds found"
    else:
        category = "その他"

    counts[category] += 1

for category, count in counts.most_common():
    print(f"{category:30}: {count}")

output_path = ROOT / "data/mleague/analysis/failed_error_details.txt"

with output_path.open("w", encoding="utf-8") as f:
    for game_id, returncode, error in results:
        f.write(f"{game_id}\t{returncode}\t{error}\n")

print("\n詳細出力:", output_path)
