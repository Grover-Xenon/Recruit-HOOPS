from dataclasses import dataclass, field


@dataclass
class Player:
    id: str
    name: str
    team: str
    school: str
    team_id: str
    league: str
    game_id: str
    opponent: str
    minutes: float
    pts: int = 0
    reb: int = 0
    ast: int = 0
    stl: int = 0
    blk: int = 0
    to: int = 0
    fgm: int = 0
    fga: int = 0
    tpm: int = 0
    tpa: int = 0
    ftm: int = 0
    fta: int = 0

    @property
    def efficiency(self):
        return self.pts + self.reb + self.ast + self.stl + self.blk - (self.fga - self.fgm) - (self.fta - self.ftm) - self.to

    @property
    def key(self):
        return f"{self.league}:{self.id or self.name + ':' + self.team_id}"

    @property
    def stat_line(self):
        total_seconds = round(self.minutes * 60)
        minutes = f"{total_seconds // 60}:{total_seconds % 60:02d}"  # never '10:60' 
        return (f"{self.pts} PTS / {self.reb} REB / {self.ast} AST / {self.stl} STL / {self.blk} BLK / "
                f"{self.to} TO | FG {self.fgm}-{self.fga} / 3PT {self.tpm}-{self.tpa} / "
                f"FT {self.ftm}-{self.fta} | {minutes} MIN | EFF {self.efficiency}")


@dataclass
class Game:
    id: str
    league: str
    name: str
    score: str
    status: str
    state: str
    final: bool
    terminal: bool
    event: dict = field(default_factory=dict)
    players: list[Player] = field(default_factory=list)
    issue: str = ""
