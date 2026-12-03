import json
from collections import Counter
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data/mleague/raw/games_all"
MJAI_DIR = ROOT / "data/mleague/mjai"


def load_payload(round_data):
    payload = round_data["payload"]
    if isinstance(payload, str):
        payload = json.loads(unquote(payload))
    return payload


def main():
    failed_files = sorted(
        p for p in RAW_DIR.glob("*.json")
        if not (MJAI_DIR / f"{p.stem}.jsonl.gz").exists()
    )

    total = Counter()

    print("失敗試合数:", len(failed_files))

    for path in failed_files:
        with path.open(encoding="utf-8") as f:
            game = json.load(f)

        game_counter = Counter()
        findings = []

        for kyoku_index, round_data in enumerate(game.get("rounds", [])):
            payload = load_payload(round_data)
            if not payload.get("log"):
                continue

            kyoku = payload["log"][0]

            for player in range(4):
                for field, pos in (
                    ("takes", 5 + 3 * player),
                    ("discards", 6 + 3 * player),
                ):
                    for action_index, action in enumerate(kyoku[pos]):
                        if not isinstance(action, str):
                            continue

                        # 成功試合で確認した槓関連の分類
                        if "a" in action:
                            category = "contains_a"
                        elif field == "discards":
                            category = "discards_other"
                        else:
                            continue

                        game_counter[category] += 1
                        total[category] += 1

                        findings.append(
                            (kyoku_index + 1, player, field,
                             action_index, action, category)
                        )

        print("\n" + "=" * 65)
        print("試合:", path.stem)
        print("局数:", len(game.get("rounds", [])))
        print("槓関連アクション:", dict(game_counter))

        for kyoku, player, field, index, action, category in findings:
            print(
                f"  局{kyoku:02} Player{player} "
                f"{field}[{index}] = {action} ({category})"
            )

    print("\n" + "=" * 65)
    print("===== 失敗28試合の槓関連アクション合計 =====")
    for category, count in sorted(total.items()):
        print(f"{category:20}: {count}")


if __name__ == "__main__":
    main()
