
import json
from urllib.parse import unquote

INPUT = "data/mleague/raw/sample_game.json"

# 成立したリーチを確認できた局だけ記入する。
# 局番号: [成立したプレイヤー番号]
#
# プレイヤー番号は0～3。
# まだ確認できていない局は空のままにする。
ACCEPTED_REACHES = {
    # 例:
    # 4: [3],
    # 10: [0],
    # 11: [1, 2],
}

def load_game():
    with open(INPUT, encoding="utf-8") as f:
        return json.load(f)


def get_log(round_data):
    payload = json.loads(unquote(round_data["payload"]))
    return payload["log"][0]


def get_reach_declarers(log):
    """rXX形式の打牌からリーチ宣言者を取得"""
    players = []

    for p in range(4):
        discards = log[4 + p * 3 + 2]

        if any(
            isinstance(x, str) and x.startswith("r")
            for x in discards
        ):
            players.append(p)

    return players


def main():
    game = load_game()
    rounds = game["rounds"]

    print("========== Mリーグ点数検証 ==========")

    for i, round_data in enumerate(rounds):
        kyoku_no = i + 1
        log = get_log(round_data)

        start_scores = log[1]
        result_deltas = log[16][1]

        declarers = get_reach_declarers(log)
        accepted = ACCEPTED_REACHES.get(kyoku_no, [])

        # 次局の開始点数との差
        if i + 1 < len(rounds):
            next_log = get_log(rounds[i + 1])
            next_scores = next_log[1]

            residual = [
                next_scores[p]
                - start_scores[p]
                - result_deltas[p]
                for p in range(4)
            ]
        else:
            next_scores = None
            residual = None

        # Mortal用のdeltas
        # ReachAcceptedで1000点差し引かれるため、
        # 成立したリーチ分を戻す
        mortal_deltas = [
            result_deltas[p]
            + 1000 * accepted.count(p)
            for p in range(4)
        ]

        # MortalでReachAcceptedが発生した後の点数変動
        mortal_net = [
            mortal_deltas[p] - 1000 * accepted.count(p)
            for p in range(4)
        ]

        print(f"\n--- {kyoku_no}局目 ---")
        print("局情報:", log[0])
        print("開始点数:", start_scores)
        print("Mリーグ結果点数:", result_deltas)
        print("リーチ宣言者:", declarers)
        print("成立リーチ指定:", accepted)
        print("Mortal用deltas:", mortal_deltas)
        print("Mortalの実質点数変動:", mortal_net)
        print("Mortal用deltas合計:", sum(mortal_deltas))

        if residual is not None:
            print("次局開始点数:", next_scores)
            print("次局との差:", residual)

            predicted = [
                start_scores[p] + mortal_net[p]
                for p in range(4)
            ]

            print("Mortal計算後の予測点数:", predicted)

            if predicted == next_scores:
                print("判定: OK")
            else:
                print("判定: 要確認")

        else:
            print("最終局のため次局との比較なし")
            final_scores = [
                start_scores[p] + mortal_net[p]
                for p in range(4)
            ]
            print("Mortal計算後の予測最終点数:", final_scores)
            print("最終点数合計:", sum(final_scores))


if __name__ == "__main__":
    main()
