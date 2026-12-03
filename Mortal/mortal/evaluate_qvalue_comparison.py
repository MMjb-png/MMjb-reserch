import argparse
import csv
import gzip
import json
from pathlib import Path

import numpy as np
import torch

from libriichi.dataset import GameplayLoader
from model import Brain, DQN


BASE_DIR = Path(__file__).resolve().parent
REPO_DIR = BASE_DIR.parent.parent

ORIGINAL_PATH = BASE_DIR / "mortal_582500.pth"
TRAINED_PATH = BASE_DIR / "mortal_582500_low_score_step_604000.pth"

TEST_DIR = REPO_DIR / "data/tenhou/mortal_test_all"

OUTPUT_DIR = BASE_DIR / "runs/qvalue_comparison_604000_gpu"

LOW_DIR = OUTPUT_DIR / "low_score_4000"
ALL_DIR = OUTPUT_DIR / "all_test"

LOW_DECISIONS = LOW_DIR / "decisions.csv"
LOW_SUMMARY = LOW_DIR / "summary.csv"
LOW_ERRORS = LOW_DIR / "errors.csv"

ALL_DECISIONS = ALL_DIR / "decisions.csv"
ALL_SUMMARY = ALL_DIR / "summary.csv"
ALL_ERRORS = ALL_DIR / "errors.csv"

PROGRESS_JSON = OUTPUT_DIR / "progress.json"

DEVICE = torch.device(
    "cuda:0" if torch.cuda.is_available() else "cpu"
)

THRESHOLD = 4000

DECISION_FIELDS = [
    "file",
    "player",
    "player_name",
    "kyoku",
    "turn",
    "decision",
    "start_score",
    "actual_action_id",
    "actual_action",
    "original_best_action_id",
    "original_best_action",
    "original_best_q",
    "original_actual_q",
    "original_regret",
    "original_best_action_match",
    "trained_best_action_id",
    "trained_best_action",
    "trained_best_q",
    "trained_actual_q",
    "trained_regret",
    "trained_best_action_match",
    "best_action_changed",
    "regret_change",
]

ERROR_FIELDS = ["file", "error"]

TILES = [
    "1m", "2m", "3m", "4m", "5m", "6m", "7m", "8m", "9m",
    "1p", "2p", "3p", "4p", "5p", "6p", "7p", "8p", "9p",
    "1s", "2s", "3s", "4s", "5s", "6s", "7s", "8s", "9s",
    "東", "南", "西", "北", "白", "發", "中",
    "5mr", "5pr", "5sr",
]

SPECIAL_ACTIONS = {
    37: "リーチ",
    38: "チー(下)",
    39: "チー(中)",
    40: "チー(上)",
    41: "ポン",
    42: "カン",
    43: "ロン",
    44: "流局",
    45: "パス",
}


def action_name(action):
    action = int(action)

    if 0 <= action < len(TILES):
        return TILES[action]

    return SPECIAL_ACTIONS.get(action, f"UNKNOWN_{action}")


def load_model(checkpoint_path):
    print(f"Loading model: {checkpoint_path}")

    state = torch.load(
        checkpoint_path,
        map_location="cpu",
        weights_only=True,
    )

    cfg = state["config"]
    version = cfg["control"].get("version", 1)

    brain = Brain(
        version=version,
        num_blocks=cfg["resnet"]["num_blocks"],
        conv_channels=cfg["resnet"]["conv_channels"],
    ).to(DEVICE).eval()

    dqn = DQN(version=version).to(DEVICE).eval()

    brain.load_state_dict(state["mortal"])
    dqn.load_state_dict(state["current_dqn"])

    print("  version:", version)
    print("  steps:", state["steps"])

    return {
        "brain": brain,
        "dqn": dqn,
        "version": version,
        "steps": state["steps"],
    }


def evaluate_model(model, obs_tensor, masks_tensor):
    with torch.inference_mode():
        phi = model["brain"](obs_tensor)
        q_values = model["dqn"](phi, masks_tensor)

    return q_values.cpu().numpy()


def read_kyoku_start_scores(path):
    """
    Read StartKyoku scores directly from the MJAI gzip log.

    Returns:
        scores_by_kyoku[kyoku_index] = [score_p0, score_p1, score_p2, score_p3]
    """
    scores_by_kyoku = []

    with gzip.open(path, "rt", encoding="utf-8") as f:
        for line_number, line in enumerate(f, start=1):
            event = json.loads(line)

            if event.get("type") != "start_kyoku":
                continue

            scores = event.get("scores")

            if scores is None or len(scores) != 4:
                raise ValueError(
                    f"Invalid StartKyoku scores at line {line_number}: "
                    f"{scores!r}"
                )

            scores_by_kyoku.append(
                [int(score) for score in scores]
            )

    if not scores_by_kyoku:
        raise ValueError("No StartKyoku events found")

    return scores_by_kyoku


def write_summary(decisions_path, summary_path):
    aggregates = {}

    def new_aggregate():
        return {
            "count": 0,
            "original_regret_sum": 0.0,
            "trained_regret_sum": 0.0,
            "regret_change_sum": 0.0,
            "original_match_count": 0,
            "trained_match_count": 0,
            "best_action_changed_count": 0,
            "original_regret_max": float("-inf"),
            "trained_regret_max": float("-inf"),
        }

    with decisions_path.open(
        "r", newline="", encoding="utf-8"
    ) as f:
        reader = csv.DictReader(f)

        for row in reader:
            categories = ["ALL", row["actual_action"]]

            for category in categories:
                if category not in aggregates:
                    aggregates[category] = new_aggregate()

                a = aggregates[category]

                original_regret = float(row["original_regret"])
                trained_regret = float(row["trained_regret"])
                regret_change = float(row["regret_change"])

                a["count"] += 1
                a["original_regret_sum"] += original_regret
                a["trained_regret_sum"] += trained_regret
                a["regret_change_sum"] += regret_change

                a["original_match_count"] += (
                    row["original_best_action_match"] == "True"
                )

                a["trained_match_count"] += (
                    row["trained_best_action_match"] == "True"
                )

                a["best_action_changed_count"] += (
                    row["best_action_changed"] == "True"
                )

                a["original_regret_max"] = max(
                    a["original_regret_max"],
                    original_regret,
                )

                a["trained_regret_max"] = max(
                    a["trained_regret_max"],
                    trained_regret,
                )

    fields = [
        "action",
        "decisions",
        "original_mean_regret",
        "trained_mean_regret",
        "mean_regret_change",
        "original_best_action_match_rate",
        "trained_best_action_match_rate",
        "best_action_changed_rate",
        "original_max_regret",
        "trained_max_regret",
    ]

    with summary_path.open(
        "w", newline="", encoding="utf-8"
    ) as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()

        for category, a in sorted(
            aggregates.items(),
            key=lambda x: (x[0] != "ALL", x[0]),
        ):
            n = a["count"]

            if n == 0:
                continue

            writer.writerow({
                "action": category,
                "decisions": n,
                "original_mean_regret":
                    a["original_regret_sum"] / n,
                "trained_mean_regret":
                    a["trained_regret_sum"] / n,
                "mean_regret_change":
                    a["regret_change_sum"] / n,
                "original_best_action_match_rate":
                    a["original_match_count"] / n,
                "trained_best_action_match_rate":
                    a["trained_match_count"] / n,
                "best_action_changed_rate":
                    a["best_action_changed_count"] / n,
                "original_max_regret":
                    a["original_regret_max"],
                "trained_max_regret":
                    a["trained_regret_max"],
            })


def initialize_csv(path, fields):
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open(
        "w", newline="", encoding="utf-8"
    ) as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()


def save_progress(next_index):
    state = {
        "next_index": next_index,
        "offsets": {
            "low_decisions": LOW_DECISIONS.stat().st_size,
            "low_errors": LOW_ERRORS.stat().st_size,
            "all_decisions": ALL_DECISIONS.stat().st_size,
            "all_errors": ALL_ERRORS.stat().st_size,
        },
    }

    temp_path = PROGRESS_JSON.with_suffix(".tmp")

    with temp_path.open("w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)

    temp_path.replace(PROGRESS_JSON)


def truncate_to_progress(progress):
    paths = {
        "low_decisions": LOW_DECISIONS,
        "low_errors": LOW_ERRORS,
        "all_decisions": ALL_DECISIONS,
        "all_errors": ALL_ERRORS,
    }

    for key, path in paths.items():
        with path.open("r+b") as f:
            f.truncate(progress["offsets"][key])


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--max-files",
        type=int,
        default=None,
        help="Process at most this many files in this run.",
    )

    args = parser.parse_args()

    print("===== Configuration =====")
    print("Device:", DEVICE)
    print("Original:", ORIGINAL_PATH)
    print("Trained:", TRAINED_PATH)
    print("Test directory:", TEST_DIR)
    print("Low-score threshold:", THRESHOLD)
    print("Output directory:", OUTPUT_DIR)

    for path in [ORIGINAL_PATH, TRAINED_PATH, TEST_DIR]:
        if not path.exists():
            raise FileNotFoundError(path)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    LOW_DIR.mkdir(parents=True, exist_ok=True)
    ALL_DIR.mkdir(parents=True, exist_ok=True)

    original_model = load_model(ORIGINAL_PATH)
    trained_model = load_model(TRAINED_PATH)

    if original_model["version"] != trained_model["version"]:
        raise ValueError(
            "Model versions differ: "
            f"{original_model['version']} vs "
            f"{trained_model['version']}"
        )

    loader = GameplayLoader(
        version=original_model["version"],
        oracle=False,
        augmented=False,
    )

    files = sorted(TEST_DIR.rglob("*.jsonl.gz"))
    total_files = len(files)

    print("\n===== Test files =====")
    print("Total files:", total_files)

    # Initialize or resume.
    if PROGRESS_JSON.exists():
        with PROGRESS_JSON.open(
            "r", encoding="utf-8"
        ) as f:
            progress = json.load(f)

        next_index = progress["next_index"]

        truncate_to_progress(progress)

        print("\n===== Resume =====")
        print("Next file index:", next_index)

    else:
        output_files = [
            LOW_DECISIONS,
            LOW_ERRORS,
            ALL_DECISIONS,
            ALL_ERRORS,
        ]

        if any(path.exists() for path in output_files):
            raise RuntimeError(
                "Output CSVs exist without progress.json. "
                "Move or remove the output directory before starting."
            )

        initialize_csv(LOW_DECISIONS, DECISION_FIELDS)
        initialize_csv(ALL_DECISIONS, DECISION_FIELDS)

        initialize_csv(LOW_ERRORS, ERROR_FIELDS)
        initialize_csv(ALL_ERRORS, ERROR_FIELDS)

        next_index = 0
        save_progress(next_index)

    if next_index > total_files:
        raise RuntimeError(
            f"Progress index {next_index} exceeds "
            f"total files {total_files}"
        )

    end_index = total_files

    if args.max_files is not None:
        end_index = min(
            total_files,
            next_index + args.max_files,
        )

    print("\nProcessing range:")
    print(f"  {next_index} -> {end_index}")
    print(f"  Remaining: {total_files - next_index}")

    with (
        LOW_DECISIONS.open("a", newline="", encoding="utf-8") as low_decision_file,
        LOW_ERRORS.open("a", newline="", encoding="utf-8") as low_error_file,
        ALL_DECISIONS.open("a", newline="", encoding="utf-8") as all_decision_file,
        ALL_ERRORS.open("a", newline="", encoding="utf-8") as all_error_file,
    ):
        low_writer = csv.DictWriter(
            low_decision_file,
            fieldnames=DECISION_FIELDS,
        )
        low_error_writer = csv.DictWriter(
            low_error_file,
            fieldnames=ERROR_FIELDS,
        )
        all_writer = csv.DictWriter(
            all_decision_file,
            fieldnames=DECISION_FIELDS,
        )
        all_error_writer = csv.DictWriter(
            all_error_file,
            fieldnames=ERROR_FIELDS,
        )

        for file_index in range(next_index, end_index):
            path = files[file_index]
            relative_path = path.relative_to(REPO_DIR)

            print(
                f"\n[{file_index + 1}/{total_files}] "
                f"{relative_path}"
            )

            low_file_rows = []
            all_file_rows = []

            try:
                # Scores from StartKyoku events.
                scores_by_kyoku = read_kyoku_start_scores(path)

                # Gameplay observations and labels.
                data = loader.load_gz_log_files([str(path)])
                games = data[0]

                for game in games:
                    obs = np.asarray(game.take_obs())
                    actions = np.asarray(
                        game.take_actions(),
                        dtype=np.int64,
                    )
                    masks = np.asarray(
                        game.take_masks(),
                        dtype=np.bool_,
                    )
                    kyokus = np.frombuffer(
                        game.take_at_kyoku(),
                        dtype=np.uint8,
                    ).astype(np.int64)
                    turns = np.frombuffer(
                        game.take_at_turns(),
                        dtype=np.uint8,
                    ).astype(np.int64)

                    if len(obs) == 0:
                        continue

                    n = len(obs)

                    if not (
                        len(obs)
                        == len(actions)
                        == len(masks)
                        == len(kyokus)
                        == len(turns)
                    ):
                        raise ValueError(
                            "Gameplay data length mismatch"
                        )

                    if np.any(actions < 0) or np.any(actions >= 46):
                        raise ValueError("Action ID outside 0-45")

                    if not np.all(masks[np.arange(n), actions]):
                        raise ValueError(
                            "Actual action is not legal according to mask"
                        )

                    if np.any(kyokus < 0) or np.any(
                        kyokus >= len(scores_by_kyoku)
                    ):
                        raise ValueError(
                            "Gameplay kyoku index does not match "
                            "StartKyoku score list"
                        )

                    player_id = int(game.take_player_id())
                    player_name = ""

                    start_scores = np.asarray([
                        scores_by_kyoku[int(k)][player_id]
                        for k in kyokus
                    ], dtype=np.int64)

                    low_score_selection = (
                        start_scores <= THRESHOLD
                    )

                    obs_tensor = torch.as_tensor(
                        obs,
                        dtype=torch.float32,
                        device=DEVICE,
                    )

                    masks_tensor = torch.as_tensor(
                        masks,
                        dtype=torch.bool,
                        device=DEVICE,
                    )

                    # Evaluate the same observations and legal masks.
                    original_q = evaluate_model(
                        original_model,
                        obs_tensor,
                        masks_tensor,
                    )

                    trained_q = evaluate_model(
                        trained_model,
                        obs_tensor,
                        masks_tensor,
                    )

                    actual_q_original = original_q[
                        np.arange(n), actions
                    ]

                    actual_q_trained = trained_q[
                        np.arange(n), actions
                    ]

                    original_best_ids = original_q.argmax(axis=1)
                    trained_best_ids = trained_q.argmax(axis=1)

                    original_best_q = original_q.max(axis=1)
                    trained_best_q = trained_q.max(axis=1)

                    original_regret = (
                        original_best_q - actual_q_original
                    )

                    trained_regret = (
                        trained_best_q - actual_q_trained
                    )

                    original_match = np.isclose(
                        actual_q_original,
                        original_best_q,
                        rtol=1e-6,
                        atol=1e-6,
                    )

                    trained_match = np.isclose(
                        actual_q_trained,
                        trained_best_q,
                        rtol=1e-6,
                        atol=1e-6,
                    )

                    best_changed = (
                        original_best_ids != trained_best_ids
                    )

                    regret_change = (
                        trained_regret - original_regret
                    )

                    for i in range(n):
                        row = {
                            "file": str(relative_path),
                            "player": player_id,
                            "player_name": player_name,
                            "kyoku": int(kyokus[i]),
                            "turn": int(turns[i]),
                            "decision": i,
                            "start_score": int(start_scores[i]),

                            "actual_action_id": int(actions[i]),
                            "actual_action": action_name(actions[i]),

                            "original_best_action_id":
                                int(original_best_ids[i]),
                            "original_best_action":
                                action_name(original_best_ids[i]),
                            "original_best_q":
                                float(original_best_q[i]),
                            "original_actual_q":
                                float(actual_q_original[i]),
                            "original_regret":
                                float(original_regret[i]),
                            "original_best_action_match":
                                bool(original_match[i]),

                            "trained_best_action_id":
                                int(trained_best_ids[i]),
                            "trained_best_action":
                                action_name(trained_best_ids[i]),
                            "trained_best_q":
                                float(trained_best_q[i]),
                            "trained_actual_q":
                                float(actual_q_trained[i]),
                            "trained_regret":
                                float(trained_regret[i]),
                            "trained_best_action_match":
                                bool(trained_match[i]),

                            "best_action_changed":
                                bool(best_changed[i]),
                            "regret_change":
                                float(regret_change[i]),
                        }

                        # All test decisions.
                        all_file_rows.append(row)

                        # Decisions from kyoku where this player
                        # started with <= 4000 points.
                        if low_score_selection[i]:
                            low_file_rows.append(row)

                # Write completed file rows.
                low_writer.writerows(low_file_rows)
                all_writer.writerows(all_file_rows)

                low_decision_file.flush()
                all_decision_file.flush()

                print("  Players:", len(games))
                print("  All decisions:", len(all_file_rows))
                print("  <=4000 decisions:", len(low_file_rows))

            except Exception as e:
                error_row = {
                    "file": str(relative_path),
                    "error": repr(e),
                }

                low_error_writer.writerow(error_row)
                all_error_writer.writerow(error_row)

                low_error_file.flush()
                all_error_file.flush()

                print("  ERROR:", repr(e))

            # Commit progress after each file.
            low_decision_file.flush()
            low_error_file.flush()
            all_decision_file.flush()
            all_error_file.flush()

            save_progress(file_index + 1)

    # Rewrite summaries using all committed data.
    write_summary(LOW_DECISIONS, LOW_SUMMARY)
    write_summary(ALL_DECISIONS, ALL_SUMMARY)

    print("\n===== Finished this run =====")
    print("Next file:", end_index)
    print("Total files:", total_files)

    print("\nLow-score output:")
    print("  Decisions:", LOW_DECISIONS)
    print("  Summary:", LOW_SUMMARY)
    print("  Errors:", LOW_ERRORS)

    print("\nAll-test output:")
    print("  Decisions:", ALL_DECISIONS)
    print("  Summary:", ALL_SUMMARY)
    print("  Errors:", ALL_ERRORS)

    if end_index < total_files:
        print("\nEvaluation is incomplete.")
        print("Run the same command again to continue.")
    else:
        print("\nAll test files processed.")


if __name__ == "__main__":
    main()
