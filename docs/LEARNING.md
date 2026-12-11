# How the creatures learn

Each map has its own model per scope (ordinary play, daily, campaign). It is plain data: counts and arithmetic, no neural network.

## What is stored

- **Turn tables.** At every *decision point* (a junction, or a stair or ladder cell) the model counts which way the explorer went, keyed by the direction they came from (`previous cell > current cell → next cell`). There are two tables: one for exploring before the key and one for the escape after it, because people run differently with the key.
- **Visits and regions:** how often cells and areas were walked.
- **Hiding preferences:** how often each hiding place was used, plus scratch marks where creatures already checked.
- **Habits:** early sprinting, hiding, doubling back, gear use (decoys, wedges), saving gear, share of time running.
- **Map memories:** Bell Tower ladder escapes and how often the empty cage was used as a bluff; habit-trap weights.

## Training

After every escape and every capture:

- Old counts decay by the *retention* setting (default 0.82). Decisions the run never reached fade four times more slowly, so being caught early does not erase what the creature knew about the far end of the maze.
- The run's decisions add counts scaled by the *learning rate* setting and difficulty, capped per run so one run cannot dominate.
- Hiding choices, habits, map memories and trap weights update the same way. A trap the explorer slipped past loses weight; one that caught them keeps it.

Challenge codes and the tutorial never train or save anything.

## Prediction

Probabilities are smoothed (Laplace-style, alpha 0.35) over the legal next moves. The forecast walks the most likely move at each decision point and straight through corridors, from the explorer's current position, for several decisions ahead.

**Ambush planning.** When a creature plans (at the key and periodically after), it forecasts the explorer's route, estimates when the explorer reaches each cell (walking speed along the route) and when the creature could reach a waiting spot one or two cells past each reliable turn (odds at least 0.6), avoiding the explorer's own trail. It picks a spot it can reach early, preferring forks where the explorer has an alternative (so the explorer can avoid it if warned), and holds until the explorer is due plus a margin, at most 14 s. Fresh claw marks appear where a creature settles; from the third attempt old marks show where they waited before. Strong close evidence (seeing the explorer nearby, a vault breaking) ends the commitment.

**Habit traps.** A familiar hiding place gets watched from outside; an explorer who doubles back finds the way back watched; a trained creature taking an intercept fakes retreating steps (with a dragging hitch as the tell). The Bell Tower creature waits under the ladder after two recent ladder escapes, with breathing audible from the top. Creatures imitate the gear the explorer relies on (a decoy with an uneven tick, a latch with a second scrape); imitations make no real lure.

## The Dungeon Remembers Everyone

A shared weekly dungeon (layout seed from the ISO week) with one model for every player, kept on balatrobot.com. After a run the browser extracts its junction decisions and sends only those, plus the cells walked, hiding places used, seconds per region, habit numbers, outcome and time. The server validates every field and bound, limits each network (by a salted hash of its address) to 20 runs an hour, and trains with the same counting step as personal models (`trainDecisions`) at a crowd rate: learning rate 0.6, retention 0.97 and at most two counts per decision per run, so the model reflects many players and no single run dominates. Writes are optimistic (an update applies only if the row is unchanged since it was read; otherwise it retries). The shared model is never trained into or saved as a personal one.

## Measuring it

The report scores the run against the model as it was at the start of the run: how often the forecast got the next four decisions right. `node bots/harness.mjs` runs route, hiding and switching bots for nine attempts on committed seeds and prints turn odds at the first split between two escapes, four-step accuracy, intercept plans, waiting creatures and outcomes; `--json` gives machine-readable output and `--rate`, `--retention` and `--difficulty` tune it.


## Latest full harness run

`node bots/harness.mjs --difficulty=all --count=3`: three committed seeds per difficulty (seeds whose two escapes part at a real junction, not at the key where one escape just turns back), nine attempts per bot, averaged over the seeds. Split odds are the probability, from memory before each attempt, that the bot takes the branch it then took at the first split between its two escapes; the switch bot changes branch from attempt 5.

| Difficulty | Bot | Captures | Split odds, attempt 1 → 4 | Split odds, attempt 5 → 9 | 4-step accuracy, 1 → 4 | Intercepts on route per attempt | First reach after key (attempts 2–9) | Walked into a waiting creature | Escapes / captures (of 27) |
|---|---|---|---|---|---|---|---|---|---|
| cellar | route | off | 0.44 → 0.83 | 0.85 → 0.89 | 0.41 → 1.00 | 1.4 | 3.5 s | 8 | 27 / 0 |
| cellar | hide | off | 0.44 → 0.83 | 0.85 → 0.89 | 0.43 → 1.00 | 1.3 | 3.3 s | 0 | 27 / 0 |
| cellar | switch | off | 0.44 → 0.83 | 0.12 → 0.64 | 0.41 → 1.00 | 0.9 | 5.1 s | 3 | 27 / 0 |
| cellar | route | on | 0.44 → 0.70 | 0.71 → 0.74 | 0.39 → 1.00 | 0.9 | 2.9 s | 0 | 1 / 26 |
| cellar | hide | on | 0.44 → 0.70 | 0.71 → 0.74 | 0.39 → 1.00 | 0.9 | 2.9 s | 0 | 1 / 26 |
| cellar | switch | on | 0.44 → 0.70 | 0.23 → 0.57 | 0.39 → 1.00 | 0.7 | 4.8 s | 0 | 7 / 20 |
| dark | route | off | 0.44 → 0.87 | 0.89 → 0.92 | 0.53 → 1.00 | 2.6 | 5.6 s | 2 | 27 / 0 |
| dark | hide | off | 0.44 → 0.87 | 0.89 → 0.92 | 0.51 → 1.00 | 2.7 | 6.6 s | 20 | 27 / 0 |
| dark | switch | off | 0.44 → 0.87 | 0.09 → 0.65 | 0.53 → 1.00 | 1.6 | 3.8 s | 4 | 27 / 0 |
| dark | route | on | 0.44 → 0.73 | 0.74 → 0.76 | 0.50 → 1.00 | 1.5 | 5.2 s | 0 | 1 / 26 |
| dark | hide | on | 0.44 → 0.73 | 0.74 → 0.76 | 0.47 → 1.00 | 1.4 | 5.7 s | 1 | 1 / 26 |
| dark | switch | on | 0.44 → 0.73 | 0.21 → 0.58 | 0.50 → 1.00 | 1.0 | 3.7 s | 0 | 4 / 23 |
| remembers | route | off | 0.44 → 0.90 | 0.91 → 0.94 | 0.44 → 1.00 | 4.4 | 3.7 s | 16 | 27 / 0 |
| remembers | hide | off | 0.44 → 0.90 | 0.91 → 0.94 | 0.45 → 1.00 | 5.3 | 3.1 s | 26 | 27 / 0 |
| remembers | switch | off | 0.44 → 0.90 | 0.07 → 0.66 | 0.44 → 1.00 | 2.3 | 5.1 s | 15 | 27 / 0 |
| remembers | route | on | 0.44 → 0.90 | 0.91 → 0.94 | 0.44 → 1.00 | 0.3 | 2.5 s | 0 | 0 / 27 |
| remembers | hide | on | 0.44 → 0.90 | 0.91 → 0.94 | 0.44 → 1.00 | 0.3 | 2.5 s | 0 | 0 / 27 |
| remembers | switch | on | 0.44 → 0.90 | 0.07 → 0.66 | 0.44 → 1.00 | 0.3 | 2.5 s | 2 | 0 / 27 |

The scripted bots never hide from or flee a chase, so with captures on they are caught far more often than a person would be; the captures-off rows isolate learning.
