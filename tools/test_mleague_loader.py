from pathlib import Path
from libriichi.dataset import GameplayLoader

project_root = Path(__file__).resolve().parents[1]
log_path = project_root / "data/mleague/mjai/2018-19-regular-001-A1.jsonl.gz"

print("入力ファイル:", log_path)
print("ファイル存在:", log_path.exists())

loader = GameplayLoader(
    version=4,
    oracle=False,
)

print("\nMortalで牌譜を読み込みます...")

result = loader.load_gz_log_files([str(log_path)])

print("\n===== 読み込み結果 =====")
print("ファイル数:", len(result))

games = result[0]
print("生成されたGameplay数:", len(games))

for i, game in enumerate(games):
    obs = game.take_obs()
    actions = game.take_actions()
    masks = game.take_masks()
    at_kyoku = game.take_at_kyoku()
    dones = game.take_dones()
    apply_gamma = game.take_apply_gamma()

    print(f"\nPlayer {i}")
    print("  状態データ数:", len(obs))
    print("  行動ラベル数:", len(actions))
    print("  マスク数:", len(masks))
    print("  局情報数:", len(at_kyoku))
    print("  終了フラグ数:", len(dones))
    print("  Gamma適用情報数:", len(apply_gamma))

    assert len(obs) > 0
    assert len(obs) == len(actions)
    assert len(obs) == len(masks)

print("\nMortal GameplayLoader: 読み込み成功")
