#!/usr/bin/env python3
"""Exit 1 if the game server and the recording drifted apart during a scene (a loaded machine makes the server lag,
then catch up in a burst: the replay then shows the world in slow or fast motion). Prints the worst half second."""
import json, sys
rows = json.load(open(sys.argv[1], encoding="utf-8"))["player"]["rows"]
limit = int(sys.argv[2]) if len(sys.argv) > 2 else 4
worst, at = 0, (rows[0][0], 10, 10)
for i in range(len(rows) - 10):
    dt, dr = rows[i + 10][0] - rows[i][0], rows[i + 10][1] - rows[i][1]
    if abs(dr - dt) > worst:
        worst, at = abs(dr - dt), (rows[i][0], dt, dr)
print(f"timing: worst half second at t={at[0]}: {at[1]} game ticks recorded as {at[2]} ({'OK' if worst <= limit else 'DRIFT'})")
if worst > limit:
    print("  if a retake drifts at the same moment, the scene is too heavy there for one tick: give that stretch a"
          " \"slow\" window in the plan (see the engine README)")
sys.exit(0 if worst <= limit else 1)
