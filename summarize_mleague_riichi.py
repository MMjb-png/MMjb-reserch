import json
from urllib.parse import unquote

PATH = "data/mleague/raw/sample_game.json"

with open(PATH, encoding="utf-8") as f:
    game = json.load(f)

def get_hand(round_data):
    payload = round_data["payload"]
    if isinstance(payload, str):
        payload = json.loads(unquote(payload))
    return payload["log"][0]

print("局 | 宣言者 | 開始供託 | 結果 | 次局供託")
print("-" * 75)

for i, round_data in enumerate(game["rounds"]):
    hand = get_hand(round_data)

    meta = hand[0]
    result = hand[16]

    declarers = []

    for player in range(4):
        discards = hand[4 + player * 3 + 2]

        for action in discards:
            if isinstance(action, str) and action.startswith("r"):
                declarers.append(player)
                break

    next_kyotaku = "-"
    if i + 1 < len(game["rounds"]):
        next_hand = get_hand(game["rounds"][i + 1])
        next_kyotaku = next_hand[0][2]

    print(
        f"{i + 1:2} | "
        f"{declarers!s:10} | "
        f"{meta[2]:4} | "
        f"{result[0]:4} | "
        f"{next_kyotaku}"
    )
