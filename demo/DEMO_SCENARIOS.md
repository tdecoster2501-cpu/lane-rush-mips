# Lane Rush — Demonstration Scenarios

The project follows **Route 2**: two scenarios show how the game works. For each one, this page gives the input, the expected result, and what actually happened.

The "actual" results below come from `demo/run_scenarios.py`. It feeds the same keys to the real routines of `Lane_Rush.asm` in MARS 4.5, with time advancing 20 ms per frame (the game's frame delay). The images are dumped from the program's framebuffer at the moments shown. Full console logs: `scenario1_normal_play_log.txt` and `scenario2_pause_crash_reset_log.txt`. The demo video shows the same scenarios played live in MARS.

To reproduce: `python3 demo/run_scenarios.py` (Java and `tools/Mars4_5.jar` required).

---

## Scenario 1 — A normal run: dodging, scoring and speed progression

**Goal:** show the full game loop: start, approaching traffic with perspective scaling, lane changes, scoring, and the five speed levels.

**Input**

1. Run the program. The game waits on READY.
2. Press **Space**.
3. Change lanes only when a car is in the player's lane and close (depth ≥ 40): **A** if the player is in the middle or right lane, otherwise **D**.
4. Keep driving until 8 cars have been passed.

**Expected result**

- Nothing moves on READY; Space switches the status to DRIVE.
- Each car starts small near the horizon, grows as it approaches, and stays in its lane.
- Each car that leaves the screen adds 1 to PASS. HI follows PASS because this is the best run of the session.
- Speed rises every two passes: level 2 after 2 cars, 3 after 4, 4 after 6, 5 after 8 (140 → 120 → 100 → 80 → 60 ms per depth step).
- No crash: every same-lane car is avoided.
- About 46.6 s of game time (53 depth steps per car: 2×53×140 + 2×53×120 + 2×53×100 + 2×53×80 ms).

**What actually happened**

| Moment | Console / state | Screen |
| --- | --- | --- |
| Start | `READY`, then `RUNNING` after Space | ![](s1_ready.png) |
| Car 2 approaching | PASS 01, traffic in right lane at depth 44, player in middle | ![](s1_approach.png) |
| End | PASS 08, HI 08, speed level 5, step 60 ms, no crash | ![](s1_level5.png) |

Console excerpt:

```
RUNNING - Press P before switching windows.
Passed: 1 | Speed level: 1
Passed: 2 | Speed level: 2
Passed: 3 | Speed level: 2
  [pilot] press A -> lane 0 at t=23620 ms
Passed: 4 | Speed level: 3
Passed: 5 | Speed level: 3
  [pilot] press D -> lane 1 at t=34880 ms
Passed: 6 | Speed level: 4
  [pilot] press A -> lane 0 at t=39780 ms
Passed: 7 | Speed level: 4
Passed: 8 | Speed level: 5
```

Three of the eight cars were in the player's lane and needed a dodge; the other five used another lane. The final state was score 8, speed level 5, 60 ms per step, still RUNNING. **The result matches the expectation.**

---

## Scenario 2 — Pause, crash, ignored input, reset, and session best

**Goal:** show how the game handles the non-driving states: PAUSED, GAME OVER, and READY after a reset, plus the session best score added in the final version.

**Input**

1. Press **Space** and dodge as in Scenario 1 until 3 cars have been passed and the next car is at depth 36.
2. Press **P**. Wait 2 seconds. Press **D** (while paused).
3. Press **P** again to resume, then stop steering.
4. After the crash, press **A** and wait 1 second.
5. Press **R**, then **Space**.

**Expected result**

- Pause: status PAUSE; for 2 s the traffic stays at depth 36, the player stays in the middle lane, and D is ignored.
- Resume continues from the same position. Without steering, the next car in the player's lane causes CRASH; the console prints `GAME OVER` and the session best.
- After the crash, A and elapsed time change nothing.
- R returns to READY with PASS 00 and speed level 1, while **HI keeps the best score**. Space starts a fresh run.

**What actually happened**

| Moment | Console / state | Screen |
| --- | --- | --- |
| Paused for 2 s, D pressed | PAUSED, depth 36, lane 1, score 3 (unchanged) | ![](s2_paused.png) |
| Crash | Cars 4 and 5 passed in other lanes; car 6 in the player's lane hit at depth 49. Console: `GAME OVER`, `Session best: 5` | ![](s2_crash.png) |
| After A + 1 s | Still GAME OVER, lane 1, depth 49 (unchanged) | — |
| After R | READY, PASS 00, speed level 1, step 140 ms, HI 05 | ![](s2_reset.png) |
| After Space | RUNNING, score 0 | — |

**The result matches the expectation.** The crash happened at depth 49, the first depth where a same-lane car overlaps the player's rows (49–60), so it occurs exactly when the cars touch on screen.
