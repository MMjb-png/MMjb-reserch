import json
from pathlib import Path
from urllib.parse import unquote
from pprint import pformat

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data/mleague/raw/games_all"

SUCCESS_ID = "2018-19-regular-001-A1"
FAILED_ID = "2018-19-regular-002-A1"


def load_payload(round_data):
    payload = round_data["payload"]
    if isinstance(payload, str):
        payload = json.loads(unquote(payload))
    return payload


def make_tenhou_log(game_id):
    path = RAW_DIR / f"{game_id}.json"

    with path.open(encoding="utf-8") as f:
        game = json.load(f)

    rounds = game["rounds"]
    if not rounds:
        raise ValueError(f"{game_id}: rounds is empty")

    first_payload = load_payload(rounds[0])
    names = first_payload["name"]
    rule = dict(first_payload["rule"])
    rule["disp"] = "東南戦"

    all_kyokus = []

    for i, round_data in enumerate(rounds):
        payload = load_payload(round_data)

        if payload["name"] != names:
            raise ValueError(f"{game_id}: player names differ at round {i}")

        if len(payload["log"]) != 1:
            raise ValueError(
                f"{game_id}: expected one kyoku at round {i}, "
                f"got {len(payload['log'])}"
            )

        all_kyokus.append(payload["log"][0])

    return {
        "name": names,
        "rule": rule,
        "log": all_kyokus,
    }


def show_value(label, value):
    print(f"  {label}:")
    print(pformat(value, width=110, sort_dicts=False))


def compare_common_field(success, failed, index, name):
    s = success[index] if len(success) > index else None
    f = failed[index] if len(failed) > index else None

    print(f"\n  [{index}] {name}")
    print(f"    SUCCESS: {pformat(s, width=100)}")
    print(f"    FAILED : {pformat(f, width=100)}")
    print(f"    一致: {s == f}")


def compare_player_field(success, failed, player, field, index):
    s = success[index] if len(success) > index else None
    f = failed[index] if len(failed) > index else None

    print(f"\n  Player {player} / {field} (index={index})")
    print(f"    SUCCESS length: {len(s) if isinstance(s, list) else 'N/A'}")
    print(f"    FAILED  length: {len(f) if isinstance(f, list) else 'N/A'}")
    print(f"    SUCCESS: {pformat(s, width=110)}")
    print(f"    FAILED : {pformat(f, width=110)}")
    print(f"    一致: {s == f}")


def main():
    success = make_tenhou_log(SUCCESS_ID)
    failed = make_tenhou_log(FAILED_ID)

    print("=" * 100)
    print("Tenhou風JSON 比較")
    print("=" * 100)

    print("\n===== 試合全体の情報 =====")
    show_value("SUCCESS name", success["name"])
    show_value("FAILED name", failed["name"])
    show_value("SUCCESS rule", success["rule"])
    show_value("FAILED rule", failed["rule"])

    print(f"\nSUCCESS 局数: {len(success['log'])}")
    print(f"FAILED  局数: {len(failed['log'])}")

    max_kyoku = max(len(success["log"]), len(failed["log"]))

    for k in range(max_kyoku):
        print("\n" + "=" * 100)
        print(f"局 index: {k}")
        print("=" * 100)

        if k >= len(success["log"]):
            print("SUCCESS: この局は存在しません")
            show_value("FAILED kyoku", failed["log"][k])
            continue

        if k >= len(failed["log"]):
            print("FAILED: この局は存在しません")
            show_value("SUCCESS kyoku", success["log"][k])
            continue

        s = success["log"][k]
        f = failed["log"][k]

        print(f"\nSUCCESS kyoku の要素数: {len(s)}")
        print(f"FAILED  kyoku の要素数: {len(f)}")

        # 局共通項目
        common_fields = [
            (0, "meta"),
            (1, "scoreboard"),
            (2, "dora_indicators"),
            (3, "ura_indicators"),
        ]

        for index, name in common_fields:
            compare_common_field(s, f, index, name)

        # プレイヤー別項目
        for player in range(4):
            base = 4 + 3 * player

            compare_player_field(
                s, f, player, "haipai", base
            )
            compare_player_field(
                s, f, player, "takes", base + 1
            )
            compare_player_field(
                s, f, player, "discards", base + 2
            )

        # 要素数が異なる場合、末尾の項目も表示
        if len(s) != len(f):
            print("\n  !!! kyoku配列の要素数が異なります !!!")
            show_value("SUCCESS 全体", s)
            show_value("FAILED 全体", f)


if __name__ == "__main__":
    main()
