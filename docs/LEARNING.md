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

## Measuring it

The report scores the run against the model as it was at the start of the run: how often the forecast got the next four decisions right. `node bots/harness.mjs` runs route, hiding and switching bots for nine attempts on committed seeds and prints turn odds at the first split between two escapes, four-step accuracy, intercept plans, waiting creatures and outcomes; `--json` gives machine-readable output and `--rate`, `--retention` and `--difficulty` tune it.
