import gzip
import json
from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parents[1]

GAME_ID = "2018-19-regular-001-A1"
RAW = ROOT / "data/mleague/raw/games_all" / f"{GAME_ID}.json"
MJAI = ROOT / "data/mleague/mjai" / f"{GAME_ID}.jsonl.gz"


def load_raw():
    from urllib.parse import unquote

    game = json.loads(RAW.read_text(encoding="utf-8"))
    payload = game["rounds"][0]["payload"]

    if isinstance(payload, str):
        payload = json.loads(unquote(payload))

    return payload["log"][0], payload["name"]


def load_mjai():
    with gzip.open(MJAI, "rt", encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def main():
    raw, names = load_raw()
    events = load_mjai()

    # 最初の局を抽出
    kyoku_events = []
    started = False

    for event in events:
        if event["type"] == "start_kyoku":
            if started:
                break
            started = True

        if started:
            kyoku_events.append(event)

    print("===== 基本情報 =====")
    print("試合:", GAME_ID)
    print("局情報:", raw[0])
    print("プレイヤー:", names)
    print("MJAIイベント数:", len(kyoku_events))

    counts = Counter(e["type"] for e in kyoku_events)

    print("\n===== MJAIイベント全体 =====")
    for event_type, count in sorted(counts.items()):
        print(f"{event_type:15}: {count}")

    print("\n===== プレイヤー別比較 =====")

    for player in range(4):
        haipai = raw[4 + player * 3]
        takes = raw[5 + player * 3]
        discards = raw[6 + player * 3]

        player_events = [
            e for e in kyoku_events
            if e.get("actor") == player
        ]

        player_counts = Counter(
            e["type"] for e in player_events
        )

        numeric_takes = [
            x for x in takes if isinstance(x, int)
        ]
        string_takes = [
            x for x in takes if isinstance(x, str)
        ]

        numeric_discards = [
            x for x in discards if isinstance(x, int)
        ]
        string_discards = [
            x for x in discards if isinstance(x, str)
        ]

        print(f"\n--- Player {player}: {names[player]} ---")
        print("配牌数:", len(haipai))
        print("takes総数:", len(takes))
        print("  数値:", len(numeric_takes))
        print("  文字列:", len(string_takes))
        print("discards総数:", len(discards))
        print("  数値:", len(numeric_discards))
        print("  うち60:", numeric_discards.count(60))
        print("  文字列:", len(string_discards))

        print("MJAI:")
        for event_type in [
            "tsumo", "dahai", "chi", "pon",
            "daiminkan", "ankan", "kakan",
            "reach", "hora", "ryukyoku"
        ]:
            if player_counts[event_type]:
                print(f"  {event_type}: {player_counts[event_type]}")

        print("takes内の文字列:", string_takes)
        print("discards内の文字列:", string_discards)

    print("\n===== MJAIの鳴きイベント =====")

    for event in kyoku_events:
        if event["type"] in (
            "chi", "pon", "daiminkan", "ankan", "kakan"
        ):
            print(json.dumps(event, ensure_ascii=False))

    print("\n===== MJAIのドラ・終了イベント =====")

    for event in kyoku_events:
        if event["type"] in (
            "dora", "hora", "ryukyoku", "end_kyoku"
        ):
            print(json.dumps(event, ensure_ascii=False))


if __name__ == "__main__":
    main()
