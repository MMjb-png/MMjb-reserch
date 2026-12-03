import gzip
import json
from pathlib import Path
from urllib.parse import unquote
from collections import Counter

ROOT = Path(__file__).resolve().parents[1]
GAME_ID = "2018-19-regular-001-A1"

raw_path = ROOT / "data/mleague/raw/games_all" / f"{GAME_ID}.json"
mjai_path = ROOT / "data/mleague/mjai" / f"{GAME_ID}.jsonl.gz"


def load_payload(round_data):
    payload = round_data["payload"]
    if isinstance(payload, str):
        payload = json.loads(unquote(payload))
    return payload


# 元データを局ごとに取得
with raw_path.open(encoding="utf-8") as f:
    game = json.load(f)

raw_kyokus = [
    load_payload(r)["log"][0]
    for r in game["rounds"]
]

# MJAIを局ごとに分割
mjai_kyokus = []
current = None

with gzip.open(mjai_path, "rt", encoding="utf-8") as f:
    for line in f:
        event = json.loads(line)

        if event["type"] == "start_kyoku":
            if current is not None:
                mjai_kyokus.append(current)
            current = []

        if current is not None:
            current.append(event)

if current is not None:
    mjai_kyokus.append(current)


print("元データ局数:", len(raw_kyokus))
print("MJAI局数:", len(mjai_kyokus))

for i, (raw, events) in enumerate(zip(raw_kyokus, mjai_kyokus)):
    counts = Counter(e["type"] for e in events)

    print(f"\n{'=' * 65}")
    print(f"局 {i + 1}: meta={raw[0]}")
    print("ドラ表示牌:", raw[2])
    print("裏ドラ表示牌:", raw[3])

    print("\n[元データの文字列アクション]")
    for player in range(4):
        takes = raw[5 + 3 * player]
        discards = raw[6 + 3 * player]

        take_strings = [x for x in takes if isinstance(x, str)]
        discard_strings = [x for x in discards if isinstance(x, str)]

        if take_strings or discard_strings:
            print(
                f"Player {player}: "
                f"takes={take_strings}, discards={discard_strings}"
            )

    print("\n[MJAIイベント]")
    special_types = (
        "chi", "pon", "daiminkan", "ankan", "kakan",
        "dora", "reach", "reach_accepted",
        "hora", "ryukyoku",
    )

    print({
        t: counts[t]
        for t in special_types
        if counts[t]
    })

    for e in events:
        if e["type"] in special_types:
            print(json.dumps(e, ensure_ascii=False))
