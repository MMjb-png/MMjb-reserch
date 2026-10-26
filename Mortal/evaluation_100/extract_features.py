#!/usr/bin/env python3
"""Extract player features from mjai-test-server matches.json."""

import argparse
import json
from pathlib import Path

import pandas as pd


BASE_COLUMNS = [
    'game_id',
    'm_league_game_id',
    'date',
    'player',
    'rank',
    'final_point',
    'kyoku_count',
    'discard_count',
    'riichi_count',
    'riichi_rate',
    'avg_riichi_dapai',
    'furo_kyoku_count',
    'furo_rate',
    'agari_count',
    'agari_rate',
    'tsumo_agari_count',
    'ron_agari_count',
    'houju_count',
    'houju_rate',
    'avg_agari_points',
    'min_agari_points',
    'max_agari_points',
    'ryukyoku_count',
]


def event_payload(event, name):
    """Return an event payload if it is a dictionary."""
    payload = event.get(name)
    return payload if isinstance(payload, dict) else None


def safe_rate(numerator, denominator):
    """Return a rate, using zero when the denominator is zero."""
    return numerator / denominator if denominator else 0.0


def valid_seat(seat):
    """Check whether a seat index is valid."""
    return isinstance(seat, int) and 0 <= seat < 4


def main():
    parser = argparse.ArgumentParser(
        description="Extract player features from mjai-test-server matches.json"
    )
    parser.add_argument('--input', default='matches.json')
    parser.add_argument('--output', default='mortal_features.csv')
    parser.add_argument('--summary', default='summary.csv')
    args = parser.parse_args()

    input_path = Path(args.input)
    games = json.loads(input_path.read_text(encoding='utf-8'))

    rows = []

    for game_idx, game in enumerate(games, start=1):
        players = game.get('player', [])
        ranks = game.get('rank', [])
        scores = game.get('defen', [])
        game_log = game.get('log', [])

        # One feature accumulator per seat.
        per = [
            {
                'discard': 0,
                'riichi': 0,
                'riichi_discards': [],
                'furo_hands': set(),
                'agari': 0,
                'tsumo': 0,
                'ron': 0,
                'houju': 0,
                'agari_points': [],
                'ryukyoku': 0,
            }
            for _ in range(4)
        ]

        # Each item in game_log represents one hand/kyoku.
        hand_count = len(game_log)

        for hand_idx, hand in enumerate(game_log):
            if not isinstance(hand, list):
                continue

            hand_riichi = set()
            hand_furo = set()

            # Number of discards by each player during this hand.
            hand_discards = [0, 0, 0, 0]

            for event in hand:
                if not isinstance(event, dict):
                    continue

                # --------------------------------------------------
                # Discards and riichi
                # In this log format, a riichi declaration discard
                # has a tile string ending with '*'.
                # --------------------------------------------------
                discard = event_payload(event, 'dapai')

                if discard is not None:
                    seat = discard.get('l')
                    tile = discard.get('p', '')

                    if valid_seat(seat):
                        per[seat]['discard'] += 1
                        hand_discards[seat] += 1

                        if (
                            isinstance(tile, str)
                            and tile.endswith('*')
                            and seat not in hand_riichi
                        ):
                            hand_riichi.add(seat)
                            per[seat]['riichi'] += 1

                            # Number of discards up to and including
                            # the riichi declaration discard.
                            per[seat]['riichi_discards'].append(
                                hand_discards[seat]
                            )

                # --------------------------------------------------
                # Calls / melds
                # Count a hand once per player, even if that player
                # makes multiple calls in the same hand.
                # --------------------------------------------------
                furo = event_payload(event, 'fulou')

                if furo is not None:
                    seat = furo.get('l')

                    if valid_seat(seat):
                        hand_furo.add(seat)

                # --------------------------------------------------
                # Wins
                # Observed log format:
                # hule = {
                #   'l': winner,
                #   'baojia': discarder or None,
                #   'defen': winning hand points,
                #   ...
                # }
                # --------------------------------------------------
                hule = event_payload(event, 'hule')

                if hule is not None:
                    winner = hule.get('l')
                    discarder = hule.get('baojia')
                    agari_points = hule.get('defen')

                    if valid_seat(winner):
                        per[winner]['agari'] += 1

                        if (
                            isinstance(agari_points, (int, float))
                            and not isinstance(agari_points, bool)
                            and agari_points > 0
                        ):
                            per[winner]['agari_points'].append(
                                agari_points
                            )

                        if discarder is None:
                            # Tsumo
                            per[winner]['tsumo'] += 1

                        elif valid_seat(discarder):
                            # Ron
                            per[winner]['ron'] += 1
                            per[discarder]['houju'] += 1

                # --------------------------------------------------
                # Exhaustive draw
                # --------------------------------------------------
                if 'pingju' in event:
                    for seat_stats in per:
                        seat_stats['ryukyoku'] += 1

            # Record players who called at least once in this hand.
            for seat in hand_furo:
                per[seat]['furo_hands'].add(hand_idx)

        # ----------------------------------------------------------
        # One output row per player per game.
        # ----------------------------------------------------------
        for seat in range(4):
            stats = per[seat]

            player = (
                str(players[seat])
                if seat < len(players)
                else f'player_{seat}'
            )

            # Remove wrapper annotations, e.g. "私 [/path/to/mortal]".
            if ' [' in player:
                player = player.split(' [', 1)[0]

            rank = ranks[seat] if seat < len(ranks) else None
            final_point = scores[seat] if seat < len(scores) else None

            riichi_discards = stats['riichi_discards']
            agari_points = stats['agari_points']
            furo_kyoku_count = len(stats['furo_hands'])

            rows.append({
                'game_id': game_idx,
                'm_league_game_id': f'MORTAL_{game_idx:03d}',
                'date': '',
                'player': player,
                'rank': rank,
                'final_point': final_point,

                'kyoku_count': hand_count,
                'discard_count': stats['discard'],

                'riichi_count': stats['riichi'],
                'riichi_rate': safe_rate(
                    stats['riichi'], hand_count
                ),
                'avg_riichi_dapai': (
                    sum(riichi_discards) / len(riichi_discards)
                    if riichi_discards else 0.0
                ),

                'furo_kyoku_count': furo_kyoku_count,
                'furo_rate': safe_rate(
                    furo_kyoku_count, hand_count
                ),

                'agari_count': stats['agari'],
                'agari_rate': safe_rate(
                    stats['agari'], hand_count
                ),
                'tsumo_agari_count': stats['tsumo'],
                'ron_agari_count': stats['ron'],

                'houju_count': stats['houju'],
                'houju_rate': safe_rate(
                    stats['houju'], hand_count
                ),

                'avg_agari_points': (
                    sum(agari_points) / len(agari_points)
                    if agari_points else 0.0
                ),
                'min_agari_points': (
                    min(agari_points) if agari_points else 0.0
                ),
                'max_agari_points': (
                    max(agari_points) if agari_points else 0.0
                ),

                'ryukyoku_count': stats['ryukyoku'],
            })

    # Write the feature CSV.
    df = pd.DataFrame(rows, columns=BASE_COLUMNS)
    df.to_csv(args.output, index=False, encoding='utf-8-sig')

    # Preserve the previous summary behavior:
    # summarize the player labelled "私" or "mortal".
    mortal = df[
        df['player'].str.contains('私|mortal', case=False, regex=True)
    ].copy()

    summary_rows = []

    if not mortal.empty:
        summary_rows.append({
            'player': 'Mortal',
            'games': len(mortal),
            'top_rate': mortal['rank'].eq(1).mean(),
            'rank1_count': int(mortal['rank'].eq(1).sum()),
            'avg_rank': mortal['rank'].mean(),
            'avg_final_point': mortal['final_point'].mean(),
            'avg_discard_count': mortal['discard_count'].mean(),
            'avg_riichi_count': mortal['riichi_count'].mean(),
            'avg_agari_count': mortal['agari_count'].mean(),
            'avg_houju_count': mortal['houju_count'].mean(),
            'avg_ryukyoku_count': mortal['ryukyoku_count'].mean(),
        })
    else:
        # If no Mortal-labelled player is found, summarize every label.
        for name, group in df.groupby('player', dropna=False):
            summary_rows.append({
                'player': name,
                'games': len(group),
                'top_rate': group['rank'].eq(1).mean(),
                'rank1_count': int(group['rank'].eq(1).sum()),
                'avg_rank': group['rank'].mean(),
                'avg_final_point': group['final_point'].mean(),
                'avg_discard_count': group['discard_count'].mean(),
                'avg_riichi_count': group['riichi_count'].mean(),
                'avg_agari_count': group['agari_count'].mean(),
                'avg_houju_count': group['houju_count'].mean(),
                'avg_ryukyoku_count': group['ryukyoku_count'].mean(),
            })

    pd.DataFrame(summary_rows).to_csv(
        args.summary, index=False, encoding='utf-8-sig'
    )

    print(f'対局数: {len(games)}')
    print(f'特徴量行数: {len(df)}')
    print(f'列数: {len(df.columns)}')
    print(f'特徴量CSV: {Path(args.output).resolve()}')
    print(f'集計CSV: {Path(args.summary).resolve()}')
    print('league_points: 削除済み')
    print(
        '注意: 各率は「回数 ÷ 局数」です。'
        'avg_riichi_dapai はリーチ宣言打牌を含む打牌数の平均です。'
    )


if __name__ == '__main__':
    main()
