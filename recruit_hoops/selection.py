"""Scoring outreach and defensive standout selection for final games."""
from .analytics import CATEGORIES, top_three

LEADER_CATEGORIES = {k: v for k, v in CATEGORIES.items() if k not in ('Efficiency', 'Steals', 'Blocks')}


def scoring_outreach(games):
    return [(game, player) for game in games if game.final and not game.issue
            for player in top_three(game.players, 'Points')]


def standouts(games):
    return [(game, player, category, getattr(player, stat))
            for game in games if game.final and not game.issue
            for player in game.players
            for category, stat in (('Steals', 'stl'), ('Blocks', 'blk'))
            if getattr(player, stat) >= 5]
