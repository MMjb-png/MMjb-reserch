import json
import csv
from pathlib import Path
from collections import Counter
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data/mleague/raw/games_all"
FAILED_FILE = ROOT / "data/mleague/raw/failed_conversion.txt"
OUT_DIR = ROOT / "data/mleague/analysis"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def decode_payload(value):
    if isinstance(value, str):
        return json.loads(unquote(value))
    return value


def extract_logs(obj):
    """試合データから各局のlogを取得する"""
    found = []

    def walk(x):
        if isinstance(x, dict):
            if "payload" in x:
                try:
                    payload = decode_payload(x["payload"])
                    if isinstance(payload, dict) and isinstance(payload.get("log"), list):
                        found.append(payload["log"])
                        return
                except Exception:
                    pass

            if "log" in x and isinstance(x["log"], list):
                if x["log"] and isinstance(x["log"][0], list):
                    found.append(x["log"])
                    return

            for value in x.values():
                walk(value)

        elif isinstance(x, list):
            for value in x:
                walk(value)

    walk(obj)
    return found


def analyze_game(path):
    result = {
        "game": path.stem,
        "kyokus": 0,
        "invalid_kyokus": 0,
        "take_total": 0,
        "discard_total": 0,
        "mismatch_kyokus": 0,
        "take_less_kyokus": 0,
        "discard_less_kyokus": 0,
        "max_abs_diff": 0,
        "dora_total": 0,
        "ura_dora_total": 0,
        "string_actions": 0,
        "special_values": 0,
        "end_types": Counter(),
        "string_tokens": Counter(),
        "diff_histogram": Counter(),
    }

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        logs_list = extract_logs(data)

        for logs in logs_list:
            for kyoku in logs:
                if not isinstance(kyoku, list) or len(kyoku) < 17:
                    result["invalid_kyokus"] += 1
                    continue

                result["kyokus"] += 1

                # ドラ表示牌・裏ドラ表示牌
                for index, key in [(2, "dora_total"), (3, "ura_dora_total")]:
                    if isinstance(kyoku[index], list):
                        result[key] += len(kyoku[index])

                # 4人分のtakes / discards
                for player in range(4):
                    take_idx = 5 + player * 3
                    discard_idx = 6 + player * 3

                    takes = kyoku[take_idx]
                    discards = kyoku[discard_idx]

                    if not isinstance(takes, list) or not isinstance(discards, list):
                        continue

                    nt = len(takes)
                    nd = len(discards)
                    diff = nt - nd

                    result["take_total"] += nt
                    result["discard_total"] += nd
                    result["diff_histogram"][diff] += 1
                    result["max_abs_diff"] = max(
                        result["max_abs_diff"], abs(diff)
                    )

                    if diff != 0:
                        result["mismatch_kyokus"] += 1
                    if diff < 0:
                        result["take_less_kyokus"] += 1
                    if diff > 0:
                        result["discard_less_kyokus"] += 1

                    for action in takes + discards:
                        if isinstance(action, str):
                            result["string_actions"] += 1
                            result["string_tokens"][action] += 1
                        elif not isinstance(action, int):
                            result["special_values"] += 1
                        elif action > 60 or action < 0:
                            result["special_values"] += 1

                # 局終了情報
                end = kyoku[16]
                if isinstance(end, list) and end:
                    result["end_types"][str(end[0])] += 1

    except Exception as e:
        result["read_error"] = str(e)

    return result


def summarize(name, rows):
    print(f"\n===== {name} =====")
    print("試合数:", len(rows))

    if not rows:
        return

    total_kyokus = sum(r["kyokus"] for r in rows)
    print("局数:", total_kyokus)
    print("takes合計:", sum(r["take_total"] for r in rows))
    print("discards合計:", sum(r["discard_total"] for r in rows))
    print("不一致のある局:", sum(r["mismatch_kyokus"] for r in rows))
    print("takes不足の局:", sum(r["take_less_kyokus"] for r in rows))
    print("takes超過の局:", sum(r["discard_less_kyokus"] for r in rows))
    print("文字列アクション数:", sum(r["string_actions"] for r in rows))
    print("特殊値の数:", sum(r["special_values"] for r in rows))
    print("ドラ表示牌数:", sum(r["dora_total"] for r in rows))
    print("裏ドラ表示牌数:", sum(r["ura_dora_total"] for r in rows))

    diffs = Counter()
    tokens = Counter()
    endings = Counter()

    for r in rows:
        diffs.update(r["diff_histogram"])
        tokens.update(r["string_tokens"])
        endings.update(r["end_types"])

    print("\nプレイヤー別 takes - discards の分布:")
    for diff, count in sorted(diffs.items()):
        print(f"  {diff:+}: {count}")

    print("\n文字列アクション上位:")
    for token, count in tokens.most_common(20):
        print(f"  {token!r}: {count}")

    print("\n局終了情報:")
    for token, count in endings.most_common():
        print(f"  {token}: {count}")


def main():
    failed = {
        line.strip().removesuffix(".json")
        for line in FAILED_FILE.read_text(encoding="utf-8").splitlines()
        if line.strip()
    }

    files = sorted(RAW_DIR.glob("*.json"))

    success_rows = []
    failed_rows = []

    print("対象ファイル数:", len(files))
    print("失敗一覧の件数:", len(failed))

    for i, path in enumerate(files, 1):
        row = analyze_game(path)

        if row["game"] in failed:
            row["conversion"] = "failed"
            failed_rows.append(row)
        else:
            row["conversion"] = "success"
            success_rows.append(row)

        if i % 200 == 0:
            print(f"分析中: {i}/{len(files)}")

    summarize("SUCCESS", success_rows)
    summarize("FAILED", failed_rows)

    # 試合単位のCSV
    csv_path = OUT_DIR / "all_game_features.csv"
    fields = [
        "game", "conversion", "kyokus", "invalid_kyokus",
        "take_total", "discard_total", "mismatch_kyokus",
        "take_less_kyokus", "discard_less_kyokus",
        "max_abs_diff", "dora_total", "ura_dora_total",
        "string_actions", "special_values", "read_error"
    ]

    with csv_path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(success_rows + failed_rows)

    print("\n===== 分析完了 =====")
    print("成功:", len(success_rows))
    print("失敗:", len(failed_rows))
    print("CSV:", csv_path)


if __name__ == "__main__":
    main()
