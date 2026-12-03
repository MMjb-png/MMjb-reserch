import json
from pathlib import Path
from urllib.parse import unquote

GAME_DIR = Path("data/mleague/raw/games_all")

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


for game_id in GAME_IDS:
    print(f"\n{'=' * 60}")
    print(game_id)

    path = GAME_DIR / f"{game_id}.json"

    if not path.exists():
        print("ERROR: 元データがありません")
        continue

    with open(path, encoding="utf-8") as f:
        game = json.load(f)

    rounds = game["rounds"]

    first_payload = load_payload(rounds[0])
    names = first_payload["name"]
    rule = dict(first_payload["rule"])
    rule["disp"] = "東南戦"

    intermediate_kyokus = []

    for round_data in rounds:
        payload = load_payload(round_data)
        intermediate_kyokus.append(payload["log"][0])

    print("局数:", len(rounds))

    for index, round_data in enumerate(rounds):
        original_payload = load_payload(round_data)

        # Mリーグ元データ
        original_dora = original_payload["log"][0][2]

        # Python変換後の中間データ
        intermediate_dora = intermediate_kyokus[index][2]

        meta = intermediate_kyokus[index][0]

        same = original_dora == intermediate_dora

        print(f"\n局 index={index}, meta={meta}")
        print("  元データ       :", original_dora)
        print("  中間JSON       :", intermediate_dora)
        print("  比較結果       :", "一致" if same else "不一致")

    print("\n全局の比較完了")

