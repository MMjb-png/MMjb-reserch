import json
import re
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import unquote

ROOT = Path.cwd()

GAME_DIR = ROOT / "data/mleague/raw/games_all"
OUTPUT_DIR = ROOT / "data/mleague/mjai"

BINARY = ROOT / "tools/mjai-reviewer/target/release/mleague_to_mjai"

def load_payload(round_data):
    payload = round_data["payload"]

    if isinstance(payload, str):
        payload = json.loads(unquote(payload))

    return payload


def run_conversion(game):
    rounds = game["rounds"]

    first = load_payload(rounds[0])
    names = first["name"]
    rule = dict(first["rule"])
    rule["disp"] = "東南戦"

    kyokus = []

    for round_data in rounds:
        payload = load_payload(round_data)
        kyokus.append(payload["log"][0])

    tenhou_log = {
        "name": names,
        "rule": rule,
        "log": kyokus,
    }

    with tempfile.TemporaryDirectory() as tmp:
        input_path = Path(tmp) / "input.json"
        output_path = Path(tmp) / "output.jsonl"

        input_path.write_text(
            json.dumps(tenhou_log, ensure_ascii=False),
            encoding="utf-8",
        )

        result = subprocess.run(
            [str(BINARY), str(input_path), str(output_path)],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )

    return result, kyokus


def inspect_game(game_id, path):
    with open(path, encoding="utf-8") as f:
        game = json.load(f)

    if not game.get("rounds"):
        return

    result, intermediate_kyokus = run_conversion(game)

    error_text = result.stderr + result.stdout

    match = re.search(
        r"InsufficientTakes\s*\{\s*"
        r"kyoku:\s*(\d+),\s*"
        r"honba:\s*(\d+),\s*"
        r"actor:\s*(\d+)",
        error_text,
    )

    if not match:
        return

    kyoku_num, honba, actor = map(int, match.groups())

    print("\n" + "=" * 65)
    print("Game:", game_id)
    print(
        f"Rust error: kyoku={kyoku_num}, "
        f"honba={honba}, actor={actor}"
    )

    # 該当局を特定
    target = None
    target_index = None

    for i, kyoku in enumerate(intermediate_kyokus):
        meta = kyoku[0]

        if meta[0] == kyoku_num and meta[1] == honba:
            target = kyoku
            target_index = i
            break

    if target is None:
        print("該当局を特定できませんでした")
        return

    # 元データと中間データを比較
    round_data = game["rounds"][target_index]
    original_payload = load_payload(round_data)
    original = original_payload["log"][0]

    print("\n局 index:", target_index)
    print("meta:", target[0])
    print("元データと中間JSON:", "一致" if original == target else "不一致")

    # Tenhou形式の配列位置
    print("\n===== 各プレイヤーの履歴 =====")

    for player in range(4):
        takes_index = 5 + player * 3
        discards_index = 6 + player * 3

        original_takes = original[takes_index]
        original_discards = original[discards_index]

        intermediate_takes = target[takes_index]
        intermediate_discards = target[discards_index]

        print(f"\nPlayer {player}")
        print("  takes count:", len(intermediate_takes))
        print("  discards count:", len(intermediate_discards))

        print("  takes:", intermediate_takes)
        print("  discards:", intermediate_discards)

        print(
            "  takes comparison:",
            "一致" if original_takes == intermediate_takes else "不一致",
        )
        print(
            "  discards comparison:",
            "一致" if original_discards == intermediate_discards else "不一致",
        )

    print("\n===== エラー発生プレイヤー =====")
    print("actor:", actor)
    print("takes:", target[5 + actor * 3])
    print("discards:", target[6 + actor * 3])


print("InsufficientTakes の試合を検索します")

for path in sorted(GAME_DIR.glob("*.json")):
    game_id = path.stem

    # 変換済みの試合は再実行しない
    output_path = OUTPUT_DIR / f"{game_id}.jsonl.gz"

    if output_path.exists():
        continue

    inspect_game(game_id, path)

print("\n===== 調査終了 =====")
