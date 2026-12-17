# Recruit Hoops bot: handoff to Muse

This is the whole working bot, the handle list it uses (your v3 list) and the players who still need a handle.

> **2026-12-17 integration checkpoint:** the master handle list
> (`work/master-handles.csv`, 36,116 players, 6,602 high / 648 medium at the
> checkpoint) is merged into `cloud/handles.json` by the new
> `cloud/import_master.py` — one idempotent command, re-run it as search
> batches land (see `README.md`). Highs land ready, mediums check-first,
> existing by-id entries are preserved. Live Dec 16 re-run: 1,296 scorers,
> 1,146 ready / 89 check / 61 none. Details in
> `work/INTEGRATION-CHECKPOINT.md`. Tests: 103 pass. Do not run the PC
> `build_bundle.py`/`new_list.py` over this index yet; they rebuild from the
> PC database + v3 sheet and would drop the master additions.
>
> **2026-12-17 update:** code review + matching/engine pass done — see
> `README.md` for how matching works now and `work/CODE-REVIEW.md` (in the
> fix folder) for every bug, fix, test and benchmark. Short version:
> matching is O(1) after `match.prepare()` (find x1,292: 3,206 ms -> 6.6 ms),
> `handles.json` is compact (421,426 -> 373,975 bytes, same contents), the
> two left-alone suffix bugs are fixed, 16 fragile school aliases are pinned
> in `cloud/school_aliases.json`, and `python cloud/coverage.py` reports
> coverage / exports the missing queue with no network or database.
> Tests: 96 pass. Jobs 1-2 below are unchanged; Job 3 is done.

## What the bot does

Every hour during game times it collects finished men's and women's college games (Divisions 1, 2 and 3), picks the standouts from each one, finds their Instagram handle, and updates one private report page. A person opens each profile, copies the message and sends it. The bot never sends anything.

**Who makes the list** (`cloud/picks.py`, the only place this is set):

- the top 5 scorers in each game
- anyone else with 10+ rebounds, 7+ assists, 4+ steals or 4+ blocks

The old 13-points-a-game limit is gone.

## Job 1: fill in the missing handles (this matters most)

On December 16 the bot listed 1,292 players. 608 have a handle to message, 26 have one to check first, and 658 have none. Your list was built from players averaging 13+ points, so most of the 658 were never on it.

| File | Players | What it is |
|---|---|---|
| `lists/1-fill-first-last-night.csv` | 658 | Everyone who showed "No handle yet" on December 16 |
| `lists/2-fill-next-whole-season.csv` | 11,203 | Everyone this season who would make the list and has no handle, most frequent first. 4,227 of them have come up three or more times |

Fill in these columns and leave the rest as they are:

- `instagram_handle`: the handle only, no @
- `instagram_url`: `https://www.instagram.com/HANDLE/`
- `confidence`: `high` or `medium`. Medium means a person looks before messaging
- `match_evidence`: what ties the account to this player and this school

Rules:

1. Leave it blank if you can't prove it. A wrong handle means messaging a stranger.
2. Don't change `player_name`, `school`, `division` or `gender`. The bot matches on them.
3. `possible_handle` is an unchecked guess. Check it like any other.
4. Send back either file, or part of one. Rows can come back in batches.

## Job 2: settle these

- **@bj.davis3.** Your list gives it to BJ Davis at Creighton and says the player transferred to Northern Kentucky. They are two people: BJ Davis (Creighton) and B.J. Davis-Ray (Northern Kentucky) both played on December 15. The bio names Northern Kentucky and Davis-Ray's Opendorse page links the handle, so the bot now gives it to Davis-Ray. Please find the right handle for BJ Davis at Creighton.
- **Jacolb Fredson-Cole, Georgia State.** Likely @jacolbcole: https://opendorse.com/profile/jacolb-cole links it and names Georgia State. Please confirm. It isn't in use yet.
- **The 54 flagged and 72 blank rows** from your v3 list are named in `lists/import-report.md`. (That report was made before the @bj.davis3 change above.)

## Job 3: review the bot

Look for real bugs: a player missed, a player given someone else's handle, a wrong stat, a crash on odd data. Codex has already reviewed the new rule. Three of its findings were real and are fixed. Two never happen in this season's 8,832 finished games and were left alone:

- two teammates whose names differ only by "Jr." count as one person in `cloud/missing_list.py`
- a player with a suffix-like first name who also has a suffix ("IV Pettit Jr.") wouldn't match "IV Pettit"

Please keep these as they are:

- The bot never sends a message, and never guesses a handle.
- Handles are matched on name, school, division and gender. Filter on `confidence`, never on `status`.
- Only two sites are allowed: `site.api.espn.com` and `sdataprod.ncaa.com`.
- The only add-on it needs is `requests`.
- The page keeps the last good night if a score source fails.

Send back changed files whole, with one line for each saying what was wrong and an example that shows it.

## Run it

Python 3.11 or newer, from this folder:

```
pip install requests
python -m unittest discover -s tests
python cloud/run_cloud.py --day 2026-12-16 --out report.html
```

The last command collects that night again and writes a page you can open. It takes one to two minutes.

| File | What it does |
|---|---|
| `cloud/run_cloud.py` | Collects games, builds the page, refuses to replace a good page with a bad one |
| `cloud/picks.py` | Who makes the list |
| `cloud/match.py` | Matches a box score player to a handle |
| `cloud/sheet_match.py` | Places every row of the handle list on a real player |
| `cloud/page.html` | The report page |
| `cloud/handles.json` | The finished lookup the bot reads |
| `data/nash_handles.csv` | Your v3 list, unchanged |
| `cloud/new_list.py`, `missing_list.py`, `build_bundle.py`, `fill_database.py` | PC tools. They need the PC's game database, which isn't in this package, so read them but don't expect them to run |

Not included: the game database, private page links, the list of people already contacted, and the cloud schedule.
