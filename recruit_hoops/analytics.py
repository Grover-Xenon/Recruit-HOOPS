"""Exact top-three ranks, not competition ranks; ties use efficiency then minutes."""
CATEGORIES = {
    "Efficiency": "efficiency", "Points": "pts", "Rebounds": "reb", "Assists": "ast",
    "Steals": "stl", "Blocks": "blk", "3-pointers made": "tpm",
}


def top_three(players, category):
    stat = CATEGORIES[category]
    eligible = [p for p in players if p.minutes > 0]
    return sorted(eligible, key=lambda p: (-getattr(p, stat), -p.efficiency, -p.minutes, p.name, str(p.id)))[:3]


def outreach_candidates(games):
    unique = {}
    for game in games:
        if not game.final or game.issue:
            continue
        for category in ("Efficiency", "Points"):
            for player in top_three(game.players, category):
                if player.key not in unique or player.efficiency > unique[player.key][1].efficiency:
                    unique[player.key] = (game, player)
    return list(unique.values())
