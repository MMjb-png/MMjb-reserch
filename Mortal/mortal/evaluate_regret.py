import torch
import numpy as np
from pathlib import Path
from libriichi.dataset import GameplayLoader
from model import Brain, DQN

# ========================================
# 設定
# ========================================
BASE_DIR = Path(__file__).resolve().parent

CHECKPOINT_PATH = BASE_DIR / "mortal_582500.pth"

LOG_PATH = (
    BASE_DIR.parent.parent
    / "data/tenhou/test/sample.jsonl.gz"
)

DEVICE = torch.device(
    "cuda:0" if torch.cuda.is_available() else "cpu"
)

# ========================================
# 入力確認
# ========================================
print("===== Configuration =====")
print("device:", DEVICE)
print("checkpoint:", CHECKPOINT_PATH)
print("log:", LOG_PATH)

if not CHECKPOINT_PATH.is_file():
    raise FileNotFoundError(CHECKPOINT_PATH)

if not LOG_PATH.is_file():
    raise FileNotFoundError(LOG_PATH)

# ========================================
# Mortalモデル読み込み
# ========================================
state = torch.load(
    CHECKPOINT_PATH,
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

print("\n===== Model =====")
print("version:", version)
print("checkpoint steps:", state["steps"])
print("model loaded successfully")

# ========================================
# 牌譜読み込み
# ========================================
loader = GameplayLoader(
    version=version,
    oracle=False,
    augmented=False,
)

data = loader.load_gz_log_files([str(LOG_PATH)])

print("\n===== Dataset =====")
print("files:", len(data))

# ========================================
# Regret計算
# ========================================
all_regrets = []
all_matches = []

with torch.inference_mode():

    for file_idx, games in enumerate(data):

        print(f"\n===== File {file_idx} =====")
        print("players:", len(games))

        for player_idx, game in enumerate(games):

            # Mortalの既存データ取得機能
            obs = np.asarray(game.take_obs())
            actions = np.asarray(
                game.take_actions(),
                dtype=np.int64,
            )
            masks = np.asarray(
                game.take_masks(),
                dtype=np.bool_,
            )

            if len(obs) == 0:
                print(f"Player {player_idx}: no decisions")
                continue

            if not (
                len(obs) == len(actions) == len(masks)
            ):
                raise ValueError(
                    f"Data length mismatch: Player {player_idx}"
                )

            obs_tensor = torch.as_tensor(
                obs,
                dtype=torch.float32,
                device=DEVICE,
            )

            actions_tensor = torch.as_tensor(
                actions,
                dtype=torch.long,
                device=DEVICE,
            )

            masks_tensor = torch.as_tensor(
                masks,
                dtype=torch.bool,
                device=DEVICE,
            )

            # Mortalの既存モデルでQ値を取得
            phi = brain(obs_tensor)
            q_values = dqn(phi, masks_tensor)

            # 人間の行動が合法手であることを確認
            legal = masks_tensor.gather(
                1,
                actions_tensor.unsqueeze(1),
            ).squeeze(1)

            if not legal.all():
                invalid_count = int((~legal).sum().item())
                raise ValueError(
                    f"Illegal actions: Player {player_idx}, "
                    f"count={invalid_count}"
                )

            # 各局面のMortalの最高Q値
            best_q = q_values.max(dim=1).values

            # 人間が実際に選んだ行動のQ値
            human_q = q_values.gather(
                1,
                actions_tensor.unsqueeze(1),
            ).squeeze(1)

            # Regret = 最高Q値 - 人間の行動のQ値
            regrets = best_q - human_q

            # Mortalの最善手と人間の行動が一致したか
            # 同じ最高Q値の行動が複数ある場合も一致とする
            matches = torch.isclose(
                human_q,
                best_q,
                rtol=1e-6,
                atol=1e-6,
            )

            regrets_np = regrets.cpu().numpy()
            matches_np = matches.cpu().numpy()

            all_regrets.extend(regrets_np.tolist())
            all_matches.extend(matches_np.tolist())

            print(f"\nPlayer {player_idx}")
            print("  Decisions:", len(regrets_np))
            print("  Mean Regret:", f"{regrets_np.mean():.6f}")
            print("  Median Regret:", f"{np.median(regrets_np):.6f}")
            print("  Max Regret:", f"{regrets_np.max():.6f}")
            print(
                "  Best action match:",
                f"{matches_np.mean() * 100:.2f}%"
            )

# ========================================
# 全体集計
# ========================================
all_regrets = np.asarray(all_regrets, dtype=np.float64)
all_matches = np.asarray(all_matches, dtype=np.bool_)

if len(all_regrets) == 0:
    raise RuntimeError("No decisions were evaluated.")

print("\n===== Overall Regret Evaluation =====")
print("Total decisions:", len(all_regrets))
print("Mean Regret:", f"{all_regrets.mean():.6f}")
print("Median Regret:", f"{np.median(all_regrets):.6f}")
print("Max Regret:", f"{all_regrets.max():.6f}")
print("Min Regret:", f"{all_regrets.min():.6f}")
print("Std Regret:", f"{all_regrets.std():.6f}")
print(
    "Best action match:",
    f"{all_matches.mean() * 100:.2f}%"
)
