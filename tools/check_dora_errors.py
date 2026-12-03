import json
import re
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import unquote

ROOT = Path.cwd()
RAW_DIR = ROOT / "data/mleague/raw/games_all"
BINARY = ROOT / "tools/mjai-reviewer/target/release/mleague_to_mjai"

GAME_IDS = [
    "2018-19-regular-036-A2",
    "2019-20-regular-002-A2",
    "2019-20-regular-003-A2",
    "2021-22-regular-011-A1",
    "2021-22-regular-014-A2",
    "2023-24-regular-107-A2",
    "2024-25-final-004-A1",
    "2024-25-final-004-A2",
    "2024-25-regular-044-A2",
]


def load_payload(round_data):
    payload = round_data["payload"]
    if isinstance(payload, str):
        payload = json.loads(unquote(payload))
    return payload


def is_kan_action(action):
    if not isinstance(action, str):
        return False

    # Tenhou形式のカン表記を検出
    return action.startswith("m") or "a" in action or "k" in action


def main():
    for game_id in GAME_IDS:
        print(f"\n===== {game_id} =====")

        game_path = RAW_DIR / f"{game_id}.json"
        if not game_path.exists():
            print("RAW FILE NOT FOUND")
            continue

        with open(game_path, encoding="utf-8") as f:
            game = json.load(f)

        rounds = game["rounds"]
        if not rounds:
            print("No rounds found")
            continue

        first_payload = load_payload(rounds[0])
        names = first_payload["name"]
        rule = dict(first_payload["rule"])
        rule["disp"] = "東南戦"

        all_kyokus = []
        for round_data in rounds:
            payload = load_payload(round_data)

            if payload["name"] != names:
                raise ValueError(f"{game_id}: player names differ")

            if len(payload["log"]) != 1:
                raise ValueError(
                    f"{game_id}: unexpected log length "
                    f"{len(payload['log'])}"
                )

            all_kyokus.append(payload["log"][0])

        tenhou_log = {
            "name": names,
            "rule": rule,
            "log": all_kyokus,
        }

        # 一時ファイルでRust変換を実行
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

        error_text = result.stderr.strip() or result.stdout.strip()
        match = re.search(
            r"InsufficientDoraIndicators\s*\{\s*kyoku:\s*(\d+),\s*honba:\s*(\d+)",
            error_text,
        )

        if result.returncode == 0:
            print("変換成功（InsufficientDoraIndicators は再現せず）")
            continue

        if not match:
            print("別のエラー:")
            print(error_text[-1000:])
            continue

        target_kyoku = int(match.group(1))
        target_honba = int(match.group(2))

        print(f"Rust error: kyoku={target_kyoku}, honba={target_honba}")

        targets = [
            (i, kyoku)
            for i, kyoku in enumerate(all_kyokus)
            if int(kyoku[0][0]) == target_kyoku
            and int(kyoku[0][1]) == target_honba
        ]

        if not targets:
            print("該当する局が見つかりません")
            continue

        for index, kyoku in targets:
            dora = kyoku[2]
            print(f"\n  raw index: {index}")
            print(f"  meta: {kyoku[0]}")
            print(f"  dora indicators: {dora}")
            print(f"  dora count: {len(dora)}")

            kans = []
            for player in range(4):
                takes = kyoku[5 + player * 3]
                discards = kyoku[6 + player * 3]

                for source, actions in [
                    ("takes", takes),
                    ("discards", discards),
                ]:
                    for action_index, action in enumerate(actions):
                        if is_kan_action(action):
                            kans.append(
                                (player, source, action_index, action)
                            )

            print(f"  detected kan count: {len(kans)}")
            for kan in kans:
                print(f"    player={kan[0]}, {kan[1]}, "
                      f"index={kan[2]}: {kan[3]}")

            print(
                "  expected dora count (initial + kan): "
                f"{1 + len(kans)}"
            )


if __name__ == "__main__":
    main()
