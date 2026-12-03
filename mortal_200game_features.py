#!/usr/bin/env python3
"""Mortalの対戦ログ800戦を200戦ずつ集計する。"""

import json
import csv
from pathlib import Path
from statistics import mean

BASE_DIR = Path(__file__).resolve().parent
LOG_DIR = BASE_DIR / "match_logs"
OUTPUT = BASE_DIR / "mortal_200game_features.csv"

GROUP_SIZE = 200
TOTAL_GAMES = 800

FIELDS = [
    "group",
    "kyoku_count",
    "riichi_rate",
    "furo_rate",
    "agari_rate",
    "houju_count",
    "avg_agari_points",
    "max_agari_points",
]


def valid_seat(seat):
    return isinstance(seat, int) and 0 <= seat < 4


def extract_game(path):
    """1ゲーム分のログから4人分の特徴量を取り出す。"""

    data = json.loads(path.read_text(encoding="utf-8"))

    # MortalのJSONはリストの中に対局データが入っている
    game = data[0] if isinstance(data, list) else data

    game_log = game.get("log", [])
    hand_count = len(game_log)

    per = [
        {
            "riichi": 0,
            "furo_hands": set(),
            "agari": 0,
            "houju": 0,
            "agari_points": [],
        }
        for _ in range(4)
    ]

    for hand_idx, hand in enumerate(game_log):

        if not isinstance(hand, list):
            continue

        hand_riichi = set()
        hand_furo = set()

        for event in hand:
            if not isinstance(event, dict):
                continue

            # リーチ
            discard = event.get("dapai")

            if isinstance(discard, dict):
                seat = discard.get("l")
                tile = discard.get("p", "")

                if (
                    valid_seat(seat)
                    and isinstance(tile, str)
                    and (tile.endswith("*"))
                    and seat not in hand_riichi
                ):
                    hand_riichi.add(seat)
                    per[seat]["riichi"] += 1

            # 副露
            furo = event.get("fulou")

            if isinstance(furo, dict):
                seat = furo.get("l")
                if valid_seat(seat):
                    hand_furo.add(seat)

            # 和了・放銃
            hule = event.get("hule")

            if isinstance(hule, dict):
                winner = hule.get("l")
                discarder = hule.get("baojia")
                points = hule.get("defen")

                if valid_seat(winner):
                    per[winner]["agari"] += 1

                    if (
                        isinstance(points, (int, float))
                        and not isinstance(points, bool)
                        and points > 0
                    ):
                        per[winner]["agari_points"].append(points)

                if discarder is not None and valid_seat(discarder):
                    per[discarder]["houju"] += 1

        # 1局で複数回鳴いても1局として数える
        for seat in hand_furo:
            per[seat]["furo_hands"].add(hand_idx)

    # 4人分の結果を返す
    rows = []

    for seat in range(4):
        stats = per[seat]
        points = stats["agari_points"]

        rows.append({
            "kyoku_count": hand_count,
            "riichi_count": stats["riichi"],
            "furo_kyoku_count": len(stats["furo_hands"]),
            "agari_count": stats["agari"],
            "houju_count": stats["houju"],
            "agari_points": points,
            "max_agari_points": max(points) if points else None,
        })

    return rows


def aggregate_group(game_files, group_number):
    """200ゲーム×4人分を集計する。"""

    all_rows = []

    for path in game_files:
        all_rows.extend(extract_game(path))

    total_kyoku = sum(r["kyoku_count"] for r in all_rows)
    total_riichi = sum(r["riichi_count"] for r in all_rows)
    total_furo = sum(r["furo_kyoku_count"] for r in all_rows)
    total_agari = sum(r["agari_count"] for r in all_rows)
    total_houju = sum(r["houju_count"] for r in all_rows)

    all_agari_points = [
        point
        for r in all_rows
        for point in r["agari_points"]
    ]

    # 各プレイヤー・各ゲームの最大和了点を平均する
    game_max_points = [
        r["max_agari_points"]
        for r in all_rows
        if r["max_agari_points"] is not None
    ]

    return {
        "group": f"{(group_number - 1) * GROUP_SIZE + 1}-"
                 f"{group_number * GROUP_SIZE}",

        "kyoku_count": round(
            total_kyoku / len(all_rows), 4
        ),

        "riichi_rate": round(
            total_riichi / total_kyoku, 6
        ) if total_kyoku else 0,

        "furo_rate": round(
            total_furo / total_kyoku, 6
        ) if total_kyoku else 0,

        "agari_rate": round(
            total_agari / total_kyoku, 6
        ) if total_kyoku else 0,

        "houju_count": round(
            total_houju / len(all_rows), 4
        ),

        "avg_agari_points": round(
            mean(all_agari_points), 2
        ) if all_agari_points else 0,

        "max_agari_points": round(
            mean(game_max_points), 2
        ) if game_max_points else 0,
    }


def main():
    # ファイル番号順に並べる
    game_files = sorted(
        LOG_DIR.glob("mortal_match_*.json"),
        key=lambda p: int(p.stem.split("_")[-1])
    )

    if len(game_files) != TOTAL_GAMES:
        raise ValueError(
            f"対象ログ数が800ではありません: {len(game_files)}"
        )

    # 1～800の連番になっているか確認
    numbers = [
        int(p.stem.split("_")[-1])
        for p in game_files
    ]

    if numbers != list(range(1, TOTAL_GAMES + 1)):
        raise ValueError("ログ番号が1～800の連番ではありません。")

    results = []

    for i in range(4):
        start = i * GROUP_SIZE
        end = start + GROUP_SIZE

        group_files = game_files[start:end]

        result = aggregate_group(group_files, i + 1)
        results.append(result)

        print(f"Group {i + 1}: {result}")

    # CSV出力
    with OUTPUT.open(
        "w", newline="", encoding="utf-8-sig"
    ) as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(results)

    print(f"\n集計完了: {OUTPUT}")


if __name__ == "__main__":
    main()
