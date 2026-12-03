import json
from urllib.parse import unquote

PATH = "data/mleague/raw/sample_game.json"

with open(PATH, encoding="utf-8") as f:
    game = json.load(f)

players = game["players"]


def decode_payload(round_data):
    payload = round_data["payload"]

    if isinstance(payload, str):
        payload = json.loads(unquote(payload))

    return payload


def show_action(action):
    if isinstance(action, int):
        if action == 60:
            return "60 (ツモ切りマーカー)"
        return str(action)

    if isinstance(action, str):
        if action.startswith("r"):
            return f"{action} (リーチ宣言)"
        if action.startswith("c"):
            return f"{action} (チー)"
        if action.startswith("p"):
            return f"{action} (ポン)"
        if action.startswith("m"):
            return f"{action} (大明槓)"
        if action.startswith("a"):
            return f"{action} (暗槓)"
        if action.startswith("k"):
            return f"{action} (加槓)"

    return str(action)


for round_index, round_data in enumerate(game["rounds"]):
    payload = decode_payload(round_data)

    # logは[局データ]という構造なので、先頭の局データを取り出す
    hand = payload["log"][0]

    meta = hand[0]
    start_scores = hand[1]
    result = hand[16]

    print()
    print("=" * 70)
    print(f"{round_index + 1}局目")
    print(f"局情報 [局番号, 本場, 供託]: {meta}")
    print(f"開始点数: {start_scores}")

    for player in range(4):
        takes = hand[4 + player * 3 + 1]
        discards = hand[4 + player * 3 + 2]

        player_name = players[player].get("name", f"player {player}")

        print()
        print(f"--- player {player}: {player_name} ---")

        print("takes:")
        for i, action in enumerate(takes):
            print(f"  [{i:02d}] {show_action(action)}")

        print("discards:")
        for i, action in enumerate(discards):
            print(f"  [{i:02d}] {show_action(action)}")

        # リーチ宣言の位置と前後のデータを表示
        for i, action in enumerate(discards):
            if isinstance(action, str) and action.startswith("r"):
                print()
                print(f"  ★ リーチ宣言: discards[{i}] = {action}")

                if i > 0:
                    print(
                        f"    直前の打牌: "
                        f"{show_action(discards[i - 1])}"
                    )

                if i + 1 < len(discards):
                    print(
                        f"    次の打牌: "
                        f"{show_action(discards[i + 1])}"
                    )

                if i < len(takes):
                    print(
                        f"    同じ位置のtakes[{i}]: "
                        f"{show_action(takes[i])}"
                    )

    print()
    print("局の結果:")
    print(json.dumps(result, ensure_ascii=False))

    if round_index + 1 < len(game["rounds"]):
        next_payload = decode_payload(game["rounds"][round_index + 1])
        next_hand = next_payload["log"][0]

        print(f"次局開始点数: {next_hand[1]}")
        print(f"次局の供託本数: {next_hand[0][2]}")

