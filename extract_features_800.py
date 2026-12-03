#!/usr/bin/env python3

import argparse
import json
from pathlib import Path
import csv
import statistics

SEATS = ["私", "下家", "対面", "上家"]

FEATURES = [
    "kyoku_count",
    "discard_count",
    "riichi_count",
    "riichi_rate",
    "avg_riichi_dapai",
    "furo_kyoku_count",
    "furo_rate",
    "agari_count",
    "agari_rate",
    "tsumo_agari_count",
    "ron_agari_count",
    "houju_count",
    "houju_rate",
    "avg_agari_points",
    "min_agari_points",
    "max_agari_points",
    "ryukyoku_count",
]

BASE_COLUMNS = [
    "game_id",
    "group",
    "player",
    "model",
    "rank",
    "final_point",
] + FEATURES


def valid_seat(seat):
    return isinstance(seat, int) and 0 <= seat < 4


def safe_rate(n, d):
    return n / d if d else 0.0


def clean_player_name(name):
    name = str(name)
    if " [" in name:
        name = name.split(" [", 1)[0]
    return name


def get_model(seat):
    return "Low-score-trained" if seat == 0 else "Original"


def extract_game(game, game_id, group_name):
    players = game.get("player", [])
    ranks = game.get("rank", [])
    scores = game.get("defen", [])
    hands = game.get("log", [])

    per = [
        {
            "discard": 0,
            "riichi": 0,
            "riichi_discards": [],
            "furo_hands": set(),
            "agari": 0,
            "tsumo": 0,
            "ron": 0,
            "houju": 0,
            "agari_points": [],
            "ryukyoku": 0,
        }
        for _ in range(4)
    ]

    hand_count = len(hands)

    for hand_idx, hand in enumerate(hands):
        if not isinstance(hand, list):
            continue

        hand_riichi = set()
        hand_furo = set()
        hand_discards = [0, 0, 0, 0]

        for event in hand:
            if not isinstance(event, dict):
                continue

            # Discards and riichi
            dapai = event.get("dapai")
            if isinstance(dapai, dict):
                seat = dapai.get("l")
                tile = dapai.get("p", "")

                if valid_seat(seat):
                    per[seat]["discard"] += 1
                    hand_discards[seat] += 1

                    if (
                        isinstance(tile, str)
                        and tile.endswith("*")
                        and seat not in hand_riichi
                    ):
                        hand_riichi.add(seat)
                        per[seat]["riichi"] += 1
                        per[seat]["riichi_discards"].append(
                            hand_discards[seat]
                        )

            # Calls: count once per kyoku per player
            fulou = event.get("fulou")
            if isinstance(fulou, dict):
                seat = fulou.get("l")
                if valid_seat(seat):
                    hand_furo.add(seat)

            # Wins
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

                    if discarder is None:
                        per[winner]["tsumo"] += 1
                    elif valid_seat(discarder):
                        per[winner]["ron"] += 1
                        per[discarder]["houju"] += 1

            # Exhaustive draw
            if "pingju" in event:
                for stats in per:
                    stats["ryukyoku"] += 1

        for seat in hand_furo:
            per[seat]["furo_hands"].add(hand_idx)

    rows = []

    for seat in range(4):
        stats = per[seat]

        player = (
            clean_player_name(players[seat])
            if seat < len(players)
            else SEATS[seat]
        )

        rank = ranks[seat] if seat < len(ranks) else None
        final_point = scores[seat] if seat < len(scores) else None

        riichi_discards = stats["riichi_discards"]
        agari_points = stats["agari_points"]
        furo_count = len(stats["furo_hands"])

        rows.append({
            "game_id": game_id,
            "group": group_name,
            "player": player,
            "model": get_model(seat),
            "rank": rank,
            "final_point": final_point,

            "kyoku_count": hand_count,
            "discard_count": stats["discard"],

            "riichi_count": stats["riichi"],
            "riichi_rate": safe_rate(stats["riichi"], hand_count),
            "avg_riichi_dapai": (
                statistics.mean(riichi_discards)
                if riichi_discards else 0.0
            ),

            "furo_kyoku_count": furo_count,
            "furo_rate": safe_rate(furo_count, hand_count),

            "agari_count": stats["agari"],
            "agari_rate": safe_rate(stats["agari"], hand_count),
            "tsumo_agari_count": stats["tsumo"],
            "ron_agari_count": stats["ron"],

            "houju_count": stats["houju"],
            "houju_rate": safe_rate(stats["houju"], hand_count),

            "avg_agari_points": (
                statistics.mean(agari_points)
                if agari_points else 0.0
            ),
            "min_agari_points": (
                min(agari_points) if agari_points else 0.0
            ),
            "max_agari_points": (
                max(agari_points) if agari_points else 0.0
            ),

            "ryukyoku_count": stats["ryukyoku"],
        })

    return rows


def summarize(rows, group_name):
    result = []

    for seat_name in SEATS:
        seat_rows = [
            r for r in rows
            if r["player"] == seat_name
        ]

        if not seat_rows:
            continue

        ranks = [r["rank"] for r in seat_rows if r["rank"] is not None]
        points = [
            r["final_point"]
            for r in seat_rows
            if r["final_point"] is not None
        ]

        row = {
            "group": group_name,
            "player": seat_name,
            "model": (
                "Low-score-trained"
                if seat_name == "私"
                else "Original"
            ),
            "games": len(seat_rows),
            "rank1_count": sum(r == 1 for r in ranks),
            "top_rate": safe_rate(
                sum(r == 1 for r in ranks), len(ranks)
            ),
            "avg_rank": statistics.mean(ranks) if ranks else 0,
            "avg_final_point": statistics.mean(points) if points else 0,
        }

        for feature in FEATURES:
            vals = [r[feature] for r in seat_rows]
            row[f"avg_{feature}"] = statistics.mean(vals) if vals else 0

        result.append(row)

    return result


def write_csv(path, rows):
    if not rows:
        print("WARNING: no rows:", path)
        return

    columns = list(rows[0].keys())

    with path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--input-dir",
        default="match_logs/low_score_vs_base_1v3",
    )
    parser.add_argument(
        "--output-dir",
        default="evaluation_800/low_score_vs_base_1v3",
    )
    parser.add_argument("--expected-games", type=int, default=800)
    args = parser.parse_args()

    input_dir = Path(args.input_dir)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    files = sorted(
        input_dir.glob("game_*.json"),
        key=lambda p: int(p.stem.split("_")[-1])
    )

    print("Input:", input_dir)
    print("Files:", len(files))

    if len(files) != args.expected_games:
        raise SystemExit(
            f"ERROR: expected {args.expected_games} games, "
            f"found {len(files)}"
        )

    all_rows = []

    for file_idx, path in enumerate(files, start=1):
        game_id = int(path.stem.split("_")[-1])

        group_start = ((game_id - 1) // 200) * 200 + 1
        group_end = min(group_start + 199, args.expected_games)
        group_name = f"{group_start:03d}-{group_end:03d}"

        data = json.loads(path.read_text(encoding="utf-8"))

        if not isinstance(data, list) or len(data) != 1:
            raise ValueError(f"Unexpected game data: {path}")

        game_rows = extract_game(data[0], game_id, group_name)
        all_rows.extend(game_rows)

        if file_idx % 100 == 0:
            print(f"Processed {file_idx}/{len(files)}")

    # Detailed 800-game × 4-seat data
    detailed_path = output_dir / "player_features_800.csv"
    write_csv(detailed_path, all_rows)

    # Four 200-game groups
    group_summaries = []

    for start in range(1, args.expected_games + 1, 200):
        end = min(start + 199, args.expected_games)
        group_name = f"{start:03d}-{end:03d}"

        group_rows = [
            r for r in all_rows
            if r["group"] == group_name
        ]

        group_summaries.extend(
            summarize(group_rows, group_name)
        )

    group_path = output_dir / "summary_200games.csv"
    write_csv(group_path, group_summaries)

    # Overall 800 games
    overall = summarize(all_rows, "ALL_800")
    overall_path = output_dir / "summary_all_800.csv"
    write_csv(overall_path, overall)

    print("\n===== Output =====")
    print(detailed_path)
    print(group_path)
    print(overall_path)

    print("\n===== Overall summary =====")
    for row in overall:
        print(
            row["player"],
            "model=", row["model"],
            "games=", row["games"],
            "top_rate=", round(row["top_rate"], 4),
            "avg_rank=", round(row["avg_rank"], 4),
            "avg_final_point=", round(row["avg_final_point"], 2),
        )


if __name__ == "__main__":
    main()
