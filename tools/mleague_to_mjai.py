import json
import gzip
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]

INPUT = ROOT / "data/mleague/raw/sample_game.json"
OUTPUT_DIR = ROOT / "data/mleague/mjai"

BINARY = ROOT / "tools/mjai-reviewer/target/release/mleague_to_mjai"


def load_payload(round_data):
    payload = round_data["payload"]

    if isinstance(payload, str):
        payload = json.loads(unquote(payload))

    return payload


def main(input_path=None):
    input_path = Path(input_path) if input_path else INPUT

    with input_path.open(encoding="utf-8") as f:
        game = json.load(f)

    rounds = game["rounds"]

    if not rounds:
        raise ValueError("No rounds found")

    first_payload = load_payload(rounds[0])

    names = first_payload["name"]
    rule = dict(first_payload["rule"])

    # Mリーグは東南戦
    rule["disp"] = "東南戦"

    all_kyokus = []

    for i, round_data in enumerate(rounds):
        payload = load_payload(round_data)

        if payload["name"] != names:
            raise ValueError(f"Player names differ at round {i}")

        if len(payload["log"]) != 1:
            raise ValueError(
                f"Expected one kyoku at round {i}, "
                f"got {len(payload['log'])}"
            )

        kyoku = payload["log"][0]
        all_kyokus.append(kyoku)

    tenhou_log = {
        "name": names,
        "rule": rule,
        "log": all_kyokus,
    }

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    output_path = OUTPUT_DIR / f"{game['gameId']}.jsonl.gz"

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)

        input_json = tmp / "input.json"
        output_jsonl = tmp / "output.jsonl"

        input_json.write_text(
            json.dumps(tenhou_log, ensure_ascii=False),
            encoding="utf-8",
        )

        subprocess.run(
            [
                str(BINARY),
                str(input_json),
                str(output_jsonl),
            ],
            cwd=ROOT,
            check=True,
        )

        with output_jsonl.open("rb") as src:
            with gzip.open(output_path, "wb") as dst:
                dst.writelines(src)

    print(f"Output: {output_path}")
    print(f"Size: {output_path.stat().st_size:,} bytes")


if __name__ == "__main__":
    import sys
    main(sys.argv[1] if len(sys.argv) > 1 else None)
