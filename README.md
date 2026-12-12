# Lane Rush — Final Version (v4)

**CS 240 Final Project — Raphael Mainguy and Tobias Decoster**

Lane Rush is a three-lane arcade driving game written entirely in MIPS assembly for the MARS 4.5 simulator. The player sees a rear view of their car on a road that narrows toward the horizon. Traffic appears small in the distance and grows as it approaches. The player changes lanes to avoid it and earns one point for each car passed. All graphics are drawn by the program: it uses 2D drawing and integer scaling to suggest depth, not a 3D engine.

![Lane Rush at speed level 5](Lane_Rush_Preview.png)

*Image rendered from the program's framebuffer during Scenario 1 (8 cars passed, speed level 5).*

## What changed since Part I

| Part I prototype (v3) | Final version (v4) |
| --- | --- |
| Playable game: READY, RUNNING, PAUSED, GAME OVER; lanes; perspective; collisions; speed levels | Same gameplay, unchanged rules and timing |
| Score shown only for the current run | **Session best (HI)** shown under PASS; kept across R resets, printed on crash and on exit |
| Tests described but not published | **23 automated tests (1,850 checks)** in `tests/`, run with delayed branching off and on, results committed |
| — | **Two reproducible demo scenarios** with input, expected result, actual result, and framebuffer images in `demo/` |

The session best lives in memory only: it resets when the program is run again (no saved records).

## Repository contents

| Path | Contents |
| --- | --- |
| `Lane_Rush.asm` | Final source code (the only file needed to play) |
| `Lane_Rush_Preview.png` | Framebuffer image used above |
| `tests/run_tests.py`, `tests/mipsdriver.py` | Automated test suite |
| `tests/TEST_RESULTS.md` | Test results table (23/23 pass, both branching modes) |
| `tests/results_nodb.txt`, `tests/results_db.txt` | Full simulator output of each test run |
| `demo/DEMO_SCENARIOS.md` | The two demonstration scenarios: input, expected and actual results |
| `demo/run_scenarios.py` | Script that reproduces both scenarios headlessly |
| `demo/*.png`, `demo/*_log.txt` | Framebuffer images and console logs of the scenarios |

## Requirements

- Java (8 or later) and MARS 4.5: https://github.com/dpetersanderson/MARS/releases
- To run the automated tests: Python 3. To regenerate the demo images: Python 3 with Pillow.
- No external graphics, music, libraries, or game engine.

## How to run the game

1. Open `Lane_Rush.asm` in MARS with **File > Open**. The console shows **LANE RUSH - Final version v4** when the program starts.
2. Keep the default memory configuration and allow extended (pseudo) instructions. Delayed branching may be on or off.
3. Choose **Run > Assemble** (F3). Set **Run speed** to its maximum (**Unlimited**).
4. Open **Tools > Bitmap Display**, set it as below, and click **Connect to MIPS**.

| Setting | Value |
| --- | --- |
| Unit Width in Pixels | 4 |
| Unit Height in Pixels | 4 |
| Display Width in Pixels | 256 |
| Display Height in Pixels | 256 |
| Base address for display | `0x10010000 (static data)` |

5. Open **Tools > Keyboard and Display MMIO Simulator** and click **Connect to MIPS**.
6. Choose **Run > Go** (F5). The screen shows **READY** and nothing moves.
7. Arrange the windows so the Bitmap Display and the keyboard tool are both visible.
8. Click **inside the lower KEYBOARD text area** of the MMIO tool, then press **Space** to start.

## Controls

| Key | Action |
| --- | --- |
| Space | Start from READY |
| A or Q | Move one lane left |
| D | Move one lane right |
| P | Pause / resume |
| R | Reset to READY (the session best is kept) |
| X | Exit the program (prints the session best) |

Keys must be typed in the lower **KEYBOARD** area of the MMIO tool. Upper case works too, and Enter is not needed. Press P before moving windows or switching applications.

## Gameplay

- The turquoise car is the player's. Amber traffic approaches from the horizon.
- One traffic car is active at a time. Each new car takes one of the two lanes the previous car did not use, chosen at random, and keeps that lane.
- A car in the player's lane causes a **CRASH** as soon as their rows overlap on screen.
- **PASS** counts cars avoided; **HI** shows the best PASS of the session. Both display up to 99; the console shows the full numbers.
- The bars next to **S** show the speed level:

| Cars passed | Speed level | Milliseconds per depth step |
| --- | --- | --- |
| 0–1 | 1 | 140 |
| 2–3 | 2 | 120 |
| 4–5 | 3 | 100 |
| 6–7 | 4 | 80 |
| 8 or more | 5 | 60 |

## How it works

- **Main loop:** reads the keyboard without blocking, measures elapsed time with the MARS time system call, clamps long stalls to 200 ms, calls `process_frame`, then sleeps 20 ms.
- **States:** READY, RUNNING, PAUSED and GAME OVER. Only RUNNING accumulates time and accepts steering.
- **Simulation:** elapsed time is added to an accumulator. Each full `step_ms` moves the traffic one depth step and checks for a collision, so a slow frame can never skip over a crash.
- **Perspective:** `project_car` turns a lane and a depth into a screen rectangle. Road half-width grows with depth, lanes spread apart, and the sprite grows from 4 to 16 cells wide.
- **Rendering:** a static background is built once. Each frame copies it to an off-screen back buffer, draws road markings, both cars (a 16×12 indexed sprite scaled with nearest-neighbour sampling), and the HUD with a 3×5 pixel font. Only words that changed are copied to the displayed framebuffer.
- **Safety:** every drawing routine clips to the 64×64 screen. Guard words between the buffers detect any overflow during testing.

## Demonstration (Route 2)

Two scenarios are documented in [`demo/DEMO_SCENARIOS.md`](demo/DEMO_SCENARIOS.md), each with its input, expected result and actual result:

1. **Normal run:** start, dodge same-lane cars, pass 8 cars and reach speed level 5. Result as expected: PASS 08, level 5, 60 ms per step, no crash.
2. **Pause, crash and reset:** pause for 2 s (nothing moves, steering ignored), resume, crash, check that input is ignored after the crash, then reset with R. Result as expected: crash at depth 49 with PASS 05; after R, PASS 00 and speed 1, while HI stays at 05.

Reproduce them with `python3 demo/run_scenarios.py`.

## Testing

The test suite drives the real routines of `Lane_Rush.asm` inside MARS (command-line mode). A small generated driver calls the game's routines with chosen inputs and prints the resulting state. Python compares each value with the value expected from the specification. The suite runs twice: delayed branching off and on.

```
# download Mars4_5.jar into tools/ (or set MARS_JAR=/path/to/Mars4_5.jar)
python3 tests/run_tests.py
```

**Result: 23/23 tests pass in both modes, 1,850 checks per run.** The table is in [`tests/TEST_RESULTS.md`](tests/TEST_RESULTS.md).

| Normal cases | Edge cases |
| --- | --- |
| Clean reset; Space starts the run; traffic moves one step per 140 ms; pause and resume; last-moment dodge and scoring; pass at the exit depth with respawn; random lanes never repeat (300 spawns); R after a crash; session best kept across resets; projected geometry for all 159 positions; X exits | READY ignores time and keys; lane bounds and both key layouts; three catch-up steps in one 200 ms frame; crash exactly at depth 49 and not at 48; collision table for all 477 lane/depth pairs; steering into a car; GAME OVER ignores input; speed cap at 20 and 1,000 passes; HUD formatting of −1, 100 and 150; full render at every position with buffer guards intact; drawing far outside every screen edge; unknown keys |

As a sanity check, deliberately breaking the collision threshold (49 → 50) and the speed formula (160 → 170) made 5 tests fail, so the suite does detect real errors.

## Limitations

- The 2D perspective is an illusion: lanes stay discrete and there is no free steering.
- One traffic car at a time keeps every situation escapable, but limits difficulty after level 5.
- Smoothness depends on the Java simulator and the computer. The game is timed by elapsed time, but no frame-rate figure is claimed.
- Keyboard input only works when the lower MMIO text area has focus. MARS cannot capture keys sent to other windows.
- The session best is not saved after the program exits. There is no music, menu, or multiplayer.
- Automated tests call the game routines directly. They do not test the MMIO window itself or the main loop's 200 ms clamp; those are exercised by playing the game interactively, as in the demo video.

## Troubleshooting

- **Space disconnects a tool:** a tool button still had focus. Click inside the lower KEYBOARD area first.
- **Blank or old image:** check the display settings and connection, then press R in the keyboard area to force a full redraw.
- **Nothing moves:** READY needs Space; PAUSE needs P; CRASH needs R, then Space.
- **No input:** make sure the keyboard tool is connected and its lower text area has focus.
- **Slow animation:** set Run speed to Unlimited.
- **After X:** use Run > Reset, then Run > Go, with both tools still connected.

## Authors and contributions

Raphael Mainguy and Tobias Decoster shared the work equally: game design, MIPS implementation, testing, and documentation were done together.

## Acknowledgments

- MARS 4.5 simulator by Pete Sanderson and Kenneth Vollmar, and its documentation on the Bitmap Display, the Keyboard and Display MMIO Simulator, and system calls (time, sleep, random numbers).
- AI assistance (Anthropic's Claude) was used for parts of the implementation, the test harness, and the documentation. The team reviewed the code, ran it in MARS, and checked the behaviour through the automated tests and by playing the game.
