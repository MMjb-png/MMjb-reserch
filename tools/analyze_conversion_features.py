import csv
import gzip
import json
from collections import Counter
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data/mleague/raw/games_all"
MJAI_DIR = ROOT / "data/mleague/mjai"
OUTPUT_DIR = ROOT / "data/mleague/analysis"

# 元データの文字列アクションを、文字列の形で分類する。
# これらは調査用の分類であり、変換仕様を確定するものではない。
def classify_action(value):
    if value.startswith("c"):
        return "starts_c"
    if value.startswith("p"):
        return "starts_p"
    if value.startswith("r"):
        return "starts_r"
    if "a" in value:
        return "contains_a"
    return "other"


def load_payload(round_data):
    payload = round_data["payload"]

    if isinstance(payload, str):
        payload = json.loads(unquote(payload))

    return payload


def empty_record(game_id):
    return {
        "game_id": game_id,
        "status": "",
        "rounds": 0,
        "empty_rounds": 0,
        "invalid_rounds": 0,
        "string_takes": 0,
        "string_discards": 0,
        "takes_starts_c": 0,
        "takes_starts_p": 0,
        "takes_starts_r": 0,
        "takes_contains_a": 0,
        "takes_other": 0,
        "discards_starts_c": 0,
        "discards_starts_p": 0,
        "discards_starts_r": 0,
        "discards_contains_a": 0,
        "discards_other": 0,
        "dora_markers": 0,
        "ura_markers": 0,
        "raw_ankan_like": 0,
        "raw_kan_like": 0,
        "mjai_events_read": 0,
        "mjai_chi": 0,
        "mjai_pon": 0,
        "mjai_daiminkan": 0,
        "mjai_ankan": 0,
        "mjai_kakan": 0,
        "mjai_reach": 0,
        "mjai_reach_accepted": 0,
        "mjai_dora": 0,
        "mjai_hora": 0,
        "mjai_ryukyoku": 0,
        "error": "",
    }


def analyze_game(raw_path):
    game_id = raw_path.stem
    output_path = MJAI_DIR / f"{game_id}.jsonl.gz"

    record = empty_record(game_id)
    record["status"] = "success" if output_path.exists() else "failed"

    string_values = Counter()

    try:
        with raw_path.open(encoding="utf-8") as f:
            game = json.load(f)

        rounds = game.get("rounds", [])
        record["rounds"] = len(rounds)

        for round_data in rounds:
            try:
                payload = load_payload(round_data)
                log = payload["log"]

                if not log:
                    record["empty_rounds"] += 1
                    continue

                kyoku = log[0]

                # log[4]〜[15] は各プレイヤーの
                # 配牌・ツモ・打牌の3要素
                for player in range(4):
                    takes = kyoku[5 + 3 * player]
                    discards = kyoku[6 + 3 * player]

                    for field_name, actions in (
                        ("takes", takes),
                        ("discards", discards),
                    ):
                        for action in actions:
                            if not isinstance(action, str):
                                continue

                            string_values[action] += 1
                            category = classify_action(action)

                            record[f"string_{field_name}"] += 1
                            record[f"{field_name}_{category}"] += 1

                            if "a" in action:
                                record["raw_ankan_like"] += 1

                            if any(k in action for k in ("a", "k", "m")):
                                record["raw_kan_like"] += 1

                # ドラ・裏ドラ表示牌
                record["dora_markers"] += len(kyoku[2])
                record["ura_markers"] += len(kyoku[3])

            except Exception:
                record["invalid_rounds"] += 1

        # 変換済みMJAIイベントを集計
        if output_path.exists():
            event_counts = Counter()

            with gzip.open(output_path, "rt", encoding="utf-8") as f:
                for line in f:
                    if not line.strip():
                        continue
                    event = json.loads(line)
                    event_counts[event["type"]] += 1

            record["mjai_events_read"] = sum(event_counts.values())

            for event_type in (
                "chi", "pon", "daiminkan", "ankan", "kakan",
                "reach", "reach_accepted", "dora", "hora", "ryukyoku",
            ):
                record[f"mjai_{event_type}"] = event_counts[event_type]

    except Exception as e:
        record["error"] = f"{type(e).__name__}: {e}"

    return record, string_values


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    raw_files = sorted(RAW_DIR.glob("*.json"))

    records = []
    success_strings = Counter()
    failed_strings = Counter()
    success_totals = Counter()
    failed_totals = Counter()

    for i, raw_path in enumerate(raw_files, 1):
        record, strings = analyze_game(raw_path)
        records.append(record)

        if record["status"] == "success":
            success_strings.update(strings)
            success_totals.update(record)
        else:
            failed_strings.update(strings)
            failed_totals.update(record)

        if i % 100 == 0 or i == len(raw_files):
            print(f"分析中: {i}/{len(raw_files)}")

    if not records:
        print("元データが見つかりません:", RAW_DIR)
        return

    csv_path = OUTPUT_DIR / "conversion_feature_comparison.csv"

    with csv_path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(records[0].keys()))
        writer.writeheader()
        writer.writerows(records)

    success = [r for r in records if r["status"] == "success"]
    failed = [r for r in records if r["status"] == "failed"]

    feature_names = [
        "rounds",
        "empty_rounds",
        "invalid_rounds",
        "string_takes",
        "string_discards",
        "takes_starts_c",
        "takes_starts_p",
        "takes_starts_r",
        "takes_contains_a",
        "takes_other",
        "discards_starts_c",
        "discards_starts_p",
        "discards_starts_r",
        "discards_contains_a",
        "discards_other",
        "dora_markers",
        "ura_markers",
        "raw_ankan_like",
        "raw_kan_like",
    ]

    print("\n===== 試合数 =====")
    print("元データ:", len(records))
    print("変換成功:", len(success))
    print("変換失敗:", len(failed))

    print("\n===== 成功・失敗の特徴比較 =====")
    print(f"{'項目':24} {'成功合計':>12} {'失敗合計':>12} "
          f"{'成功/試合':>12} {'失敗/試合':>12}")

    for name in feature_names:
        s = sum(r[name] for r in success)
        e = sum(r[name] for r in failed)
        s_avg = s / len(success) if success else 0
        e_avg = e / len(failed) if failed else 0

        print(f"{name:24} {s:12,} {e:12,} "
              f"{s_avg:12.2f} {e_avg:12.2f}")

    print("\n===== MJAIイベント：変換成功試合 =====")
    event_names = [
        "chi", "pon", "daiminkan", "ankan", "kakan",
        "reach", "reach_accepted", "dora", "hora", "ryukyoku",
    ]

    for name in event_names:
        total = sum(r[f"mjai_{name}"] for r in success)
        print(f"{name:20}: {total:,}")

    print("\n===== 文字列アクションの種類：成功試合 =====")
    for value, count in success_strings.most_common(20):
        print(f"{value:20}: {count:,}")

    print("\n===== 文字列アクションの種類：失敗試合 =====")
    for value, count in failed_strings.most_common(30):
        print(f"{value:20}: {count:,}")

    print("\n===== 読み取りエラー =====")
    for r in records:
        if r["error"]:
            print(r["game_id"], r["error"])

    print("\nCSV出力:", csv_path)


if __name__ == "__main__":
    main()
