"""Counting-stat invariants before player lines enter outreach."""


def verify_player_line(player):
    counts = (player.pts, player.reb, player.ast, player.stl, player.blk, player.to,
              player.fgm, player.fga, player.tpm, player.tpa, player.ftm, player.fta)
    if any(n < 0 for n in counts):
        raise ValueError('A player counting stat is negative')
    if not (player.tpm <= player.fgm <= player.fga and player.tpm <= player.tpa <= player.fga
            and player.ftm <= player.fta):
        raise ValueError('Player makes and attempts are inconsistent')
    if player.pts != 2 * player.fgm + player.tpm + player.ftm:
        raise ValueError('Player points do not match made shots')
