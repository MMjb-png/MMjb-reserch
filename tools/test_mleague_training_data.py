import sys
from glob import glob
from pathlib import Path

import torch
from torch.utils.data import DataLoader

sys.path.insert(0, str(Path.cwd() / "mortal"))

from config import config
from dataloader import FileDatasetsIter

version = config["control"]["version"]
pts = config["env"]["pts"]
batch_size = config["control"]["batch_size"]

print("===== Configuration =====")
print("version:", version)
print("pts:", pts)
print("batch_size:", batch_size)

# Mリーグ牌譜を取得
file_list = []
for pattern in config["dataset"]["globs"]:
    file_list.extend(glob(pattern, recursive=True))

file_list.sort()

print("\n===== Dataset files =====")
print("Number of files:", len(file_list))

if not file_list:
    raise RuntimeError("Mリーグの牌譜ファイルが見つかりません")

# 1ファイルだけ使用
dataset = FileDatasetsIter(
    version=version,
    file_list=file_list[:1],
    pts=pts,
    file_batch_size=1,
    reserve_ratio=0,
    num_epochs=1,
    enable_augmentation=False,
    augmented_first=False,
)

# 512件のバッチとして取り出す
data_loader = DataLoader(
    dataset,
    batch_size=batch_size,
    drop_last=False,
    num_workers=0,
)

print("\n===== Generating training batch =====")
batch = next(iter(data_loader))

obs, actions, masks, steps_to_done, rewards, ranks = batch

print("\n===== Batch result =====")
for name, value in zip(
    ["obs", "actions", "masks", "steps_to_done",
     "kyoku_rewards", "player_ranks"],
    batch
):
    print(
        f"{name}: shape={tuple(value.shape)}, "
        f"dtype={value.dtype}"
    )

print("\n===== Value checks =====")
print("Number of samples:", len(actions))
print("Reward finite:", torch.isfinite(rewards).all().item())
print("Rank values:", torch.unique(ranks).tolist())

print("\n===== Action mask validation =====")

# 各サンプルについて、実際の行動が選択可能か確認
valid_actions = masks[
    torch.arange(len(actions)),
    actions
]

invalid_indices = (~valid_actions).nonzero(as_tuple=True)[0]

print("\n===== Invalid action details =====")
for idx in invalid_indices.tolist():
    action = actions[idx].item()
    legal_actions = masks[idx].nonzero(as_tuple=True)[0].tolist()

    print(f"Sample index: {idx}")
    print(f"Action: {action}")
    print(f"Mask[action]: {masks[idx, action].item()}")
    print(f"Legal actions: {legal_actions}")

print("Valid actions:", valid_actions.sum().item())
print("Invalid actions:", (~valid_actions).sum().item())

assert valid_actions.all(), "Invalid action detected!"

print("Action mask validation: SUCCESS")

assert len(obs) == len(actions)
assert len(actions) == len(masks)
assert len(actions) == len(steps_to_done)
assert len(actions) == len(rewards)
assert len(actions) == len(ranks)
assert torch.isfinite(rewards).all()

print("\nSUCCESS: M-League training batch generated.")
