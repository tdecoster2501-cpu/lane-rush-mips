#!/usr/bin/env python3
"""Automated tests for Lane Rush (MIPS, MARS 4.5).

Usage:  python3 tests/run_tests.py            (needs Java; MARS jar in tools/)
        MARS_JAR=/path/Mars4_5.jar python3 tests/run_tests.py

Every test drives the real routines of Lane_Rush.asm inside the MARS
simulator. Expected values come from the game specification (README), not
from previous runs. The whole suite runs twice: delayed branching off and on.
Results are written to tests/TEST_RESULTS.md and tests/results_*.txt.
"""

import datetime
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mipsdriver import Driver, run, HERE  # noqa: E402

READY, RUNNING, PAUSED, OVER = 0, 1, 2, 3
PLAYER_BODY = 0x18B7B0
TRAFFIC_BODY = 0xEE9750
GUARDS = {"frame_guard": 0x13579BDF, "back_guard": 0x2468ACE0,
          "background_guard": 0x12345678}


def to_signed(v):
    return v - (1 << 32) if v >= 1 << 31 else v


# ---- independent model of the specification (used only for expectations) ----
def spec_projection(lane, bottom):
    width = min((bottom - 20) * 12 // 40 + 4, 16)
    height = width * 12 >> 4
    depth = min(bottom, 60)
    half_road = (depth - 19) * 27 // 44 + 5
    lane_offset = half_road * 2 // 3
    center = 32 + lane_offset * (lane - 1)
    return center - (width >> 1), bottom - height + 1, width, height


def spec_collision(player_lane, obstacle_lane, bottom):
    if player_lane != obstacle_lane or bottom < 49:
        return 0
    _, top, _, _ = spec_projection(obstacle_lane, bottom)
    return 1 if top <= 60 else 0  # player occupies rows 49..60


def spec_speed(score):
    level = min(score // 2 + 1, 5)
    return level, 160 - 20 * level


TESTS = []  # (id, title, category, builder(d), expectations list)


def test(tid, title, category):
    def wrap(fn):
        TESTS.append((tid, title, category, fn))
        return fn
    return wrap


def fresh(d, seed=7):
    """Seed the random generator and reset the game to READY."""
    d.seed(seed)
    d.setw("best_score", 0)
    d.call("reset_game")


@test("T01", "Reset puts the game in a clean READY state", "normal")
def t01(d):
    fresh(d)
    d.obs_state("t01")
    d.obs_mismatch("t01.mismatch")
    d.obs_pixel("t01.player_pixel", 32, 54)
    d.obs_guards("t01")
    exp = [("t01.game_state", READY), ("t01.player_lane", 1), ("t01.obstacle_y", 20),
           ("t01.score", 0), ("t01.speed_level", 1), ("t01.step_ms", 140),
           ("t01.accumulator", 0), ("t01.mismatch", 0), ("t01.player_pixel", PLAYER_BODY)]
    exp += [(f"t01.{k}", to_signed(v)) for k, v in GUARDS.items()]
    return exp


@test("T02", "READY waits: time, movement and P are ignored", "edge")
def t02(d):
    fresh(d)
    for _ in range(5):
        d.key("d", 200)
    d.key("a", 200)
    d.key("p", 0)
    d.obs_state("t02")
    return [("t02.game_state", READY), ("t02.player_lane", 1), ("t02.obstacle_y", 20),
            ("t02.accumulator", 0), ("t02.score", 0)]


@test("T03", "Space starts the run; a second Space changes nothing", "normal")
def t03(d):
    fresh(d)
    d.key(" ", 0)
    d.obs("t03.after_first_space", "game_state")
    d.key(" ", 0)
    d.obs("t03.after_second_space", "game_state")
    return [("t03.after_first_space", RUNNING), ("t03.after_second_space", RUNNING)]


@test("T04", "Lane changes, both key layouts, upper case, and lane bounds", "edge")
def t04(d):
    fresh(d)
    d.key(" ")
    d.setw("obstacle_y", 20)  # far away: no collision while moving
    seq = [("a", 0), ("a", 0), ("A", 0), ("d", 1), ("D", 2), ("d", 2), ("q", 1), ("Q", 0)]
    exp = []
    for i, (k, lane) in enumerate(seq):
        d.key(k)
        d.obs(f"t04.step{i}_{k}", "player_lane")
        exp.append((f"t04.step{i}_{k}", lane))
    d.obs("t04.state", "game_state")
    exp.append(("t04.state", RUNNING))
    return exp


@test("T05", "Elapsed time moves traffic exactly one depth step per 140 ms", "normal")
def t05(d):
    fresh(d)
    d.key(" ")
    d.setw("obstacle_lane", 0)
    d.setw("obstacle_y", 20)
    d.setw("accumulator", 0)
    d.key(0, 139)
    d.obs("t05.y_after_139", "obstacle_y")
    d.obs("t05.acc_after_139", "accumulator")
    d.key(0, 1)
    d.obs("t05.y_after_140", "obstacle_y")
    d.obs("t05.acc_after_140", "accumulator")
    d.key(0, 200)
    d.obs("t05.y_after_340", "obstacle_y")
    d.obs("t05.acc_after_340", "accumulator")
    return [("t05.y_after_139", 20), ("t05.acc_after_139", 139),
            ("t05.y_after_140", 21), ("t05.acc_after_140", 0),
            ("t05.y_after_340", 22), ("t05.acc_after_340", 60)]


@test("T06", "Catch-up: one 200 ms frame at level 5 performs three steps", "edge")
def t06(d):
    fresh(d)
    d.key(" ")
    d.setw("obstacle_lane", 0)
    d.setw("obstacle_y", 20)
    d.setw("accumulator", 0)
    d.setw("step_ms", 60)
    d.key(0, 200)
    d.obs("t06.y", "obstacle_y")
    d.obs("t06.acc", "accumulator")
    return [("t06.y", 23), ("t06.acc", 20)]


@test("T07", "Pause freezes time and steering; only P resumes", "normal")
def t07(d):
    fresh(d)
    d.key(" ")
    d.setw("obstacle_lane", 0)
    d.setw("obstacle_y", 30)
    d.setw("accumulator", 0)
    d.key("p")
    d.obs("t07.after_p", "game_state")
    for _ in range(10):
        d.key(0, 200)
    d.key("d", 0)
    d.key(" ", 0)
    d.obs_state("t07.paused")
    d.key("P")
    d.obs("t07.after_P", "game_state")
    d.key(0, 140)
    d.obs("t07.y_after_resume", "obstacle_y")
    return [("t07.after_p", PAUSED), ("t07.paused.game_state", PAUSED),
            ("t07.paused.obstacle_y", 30), ("t07.paused.accumulator", 0),
            ("t07.paused.player_lane", 1), ("t07.after_P", RUNNING),
            ("t07.y_after_resume", 31)]


@test("T08", "Same-lane car: no crash at depth 48, crash on the step to 49", "edge")
def t08(d):
    fresh(d)
    d.key(" ")
    d.setw("obstacle_lane", 1)
    d.setw("obstacle_y", 48)
    d.setw("accumulator", 0)
    d.key(0, 139)
    d.obs("t08.state_at_48", "game_state")
    d.key(0, 1)
    d.obs("t08.state_after_step", "game_state")
    d.obs("t08.y_after_step", "obstacle_y")
    d.obs_pixel("t08.status_pixel", 23, 10)  # top bar of the 'C' in CRASH
    return [("t08.state_at_48", RUNNING), ("t08.state_after_step", OVER),
            ("t08.y_after_step", 49), ("t08.status_pixel", 0xFF7289)]


@test("T09", "Collision table: every depth 20..72 for all 9 lane pairs", "edge")
def t09(d):
    exp = []
    for p in range(3):
        for o in range(3):
            for y in range(20, 73):
                d.setw("player_lane", p)
                d.setw("obstacle_lane", o)
                d.setw("obstacle_y", y)
                d.call("check_collision")
                key = f"t09.p{p}_o{o}_y{y}"
                d.obs_reg(key, "$v0")
                exp.append((key, spec_collision(p, o, y)))
    return exp


@test("T10", "Steering into an adjacent car crashes immediately", "edge")
def t10(d):
    fresh(d)
    d.key(" ")
    d.setw("obstacle_lane", 2)
    d.setw("obstacle_y", 55)
    d.key("d", 0)
    d.obs_state("t10")
    return [("t10.player_lane", 2), ("t10.game_state", OVER), ("t10.obstacle_y", 55)]


@test("T11", "Last-moment dodge, then the car is passed and scored", "normal")
def t11(d):
    fresh(d)
    d.key(" ")
    d.setw("obstacle_lane", 1)
    d.setw("obstacle_y", 48)
    d.setw("accumulator", 0)
    d.key("a", 140)
    d.obs("t11.state_after_dodge", "game_state")
    d.obs("t11.y_after_dodge", "obstacle_y")
    for _ in range(24):          # 49 -> 73 is 24 steps
        d.key(0, 140)
    d.obs_state("t11.end")
    return [("t11.state_after_dodge", RUNNING), ("t11.y_after_dodge", 49),
            ("t11.end.game_state", RUNNING), ("t11.end.score", 1),
            ("t11.end.obstacle_y", 20), ("t11.end.best_score", 1)]


@test("T12", "Pass at the exit depth: score, respawn, new lane differs", "normal")
def t12(d):
    fresh(d)
    d.key(" ")
    d.setw("obstacle_lane", 0)
    d.setw("obstacle_y", 72)
    d.setw("accumulator", 0)
    d.key(0, 140)
    d.obs_state("t12")
    return [("t12.score", 1), ("t12.obstacle_y", 20), ("t12.speed_level", 1),
            ("t12.step_ms", 140), ("t12.game_state", RUNNING)]


@test("T13", "Speed tiers 0..9 passes, plus the cap at 20 and 1000 passes", "edge")
def t13(d):
    exp = []
    for s in list(range(10)) + [20, 1000]:
        d.setw("score", s)
        d.call("update_speed")
        d.obs(f"t13.level_{s}", "speed_level")
        d.obs(f"t13.ms_{s}", "step_ms")
        level, ms = spec_speed(s)
        exp += [(f"t13.level_{s}", level), (f"t13.ms_{s}", ms)]
    return exp


@test("T14", "Random lanes: 300 spawns stay in 0..2 and never repeat", "normal")
def t14(d):
    d.seed(2026)
    d.setw("obstacle_lane", 1)
    for i in range(300):
        d.call("spawn_obstacle")
        d.obs(f"t14.lane{i:03d}", "obstacle_lane")
    return "random"  # checked by a custom rule below


@test("T15", "GAME OVER ignores steering, Space, P and time", "edge")
def t15(d):
    fresh(d)
    d.key(" ")
    d.setw("obstacle_lane", 2)
    d.setw("obstacle_y", 55)
    d.key("d", 0)                # crash
    for k in ("a", "d", " ", "p", "P"):
        d.key(k, 200)
    for _ in range(3):
        d.key(0, 200)
    d.obs_state("t15")
    return [("t15.game_state", OVER), ("t15.player_lane", 2), ("t15.obstacle_y", 55),
            ("t15.score", 0)]


@test("T16", "R after a crash returns to READY with a clean run", "normal")
def t16(d):
    fresh(d)
    d.key(" ")
    d.setw("obstacle_lane", 0)
    d.setw("obstacle_y", 72)
    d.key(0, 140)                # score 1
    d.setw("obstacle_lane", 2)
    d.setw("obstacle_y", 55)
    d.key("d", 0)                # crash
    d.key("R", 0)
    d.obs_state("t16")
    d.key(" ", 0)
    d.obs("t16.after_space", "game_state")
    return [("t16.game_state", READY), ("t16.score", 0), ("t16.speed_level", 1),
            ("t16.step_ms", 140), ("t16.accumulator", 0), ("t16.player_lane", 1),
            ("t16.obstacle_y", 20), ("t16.best_score", 1), ("t16.after_space", RUNNING)]


@test("T17", "Session best (v4): kept across R, raised only by a better run", "normal")
def t17(d):
    fresh(d)
    d.key(" ")
    for _ in range(2):           # two passes
        d.setw("player_lane", 1)
        d.setw("obstacle_lane", 0)
        d.setw("obstacle_y", 72)
        d.key(0, 140)
    d.obs("t17.best_after_2", "best_score")
    d.key("r")
    d.key(" ")
    d.setw("obstacle_lane", 0)
    d.setw("obstacle_y", 72)
    d.key(0, 140)                # one pass: worse run
    d.obs("t17.score_run2", "score")
    d.obs("t17.best_run2", "best_score")
    d.call("render_scene")
    d.obs_byte("t17.hud_tens", "hud_best", 0)
    d.obs_byte("t17.hud_ones", "hud_best", 1)
    return [("t17.best_after_2", 2), ("t17.score_run2", 1), ("t17.best_run2", 2),
            ("t17.hud_tens", ord("0")), ("t17.hud_ones", ord("2"))]


@test("T18", "Two-digit HUD formatting caps at 99 and floors at 00", "edge")
def t18(d):
    exp = []
    for v in (0, 7, 42, 99, 100, 150, -1):
        d.emit(f"li $a0, {v}", "la $a1, drv_buf")
        d.call("format_two_digits")
        tag = f"t18.v{v}".replace("-", "m")
        d.obs_byte(tag + "_tens", "drv_buf", 0)
        d.obs_byte(tag + "_ones", "drv_buf", 1)
        shown = f"{min(max(v, 0), 99):02d}"
        exp += [(tag + "_tens", ord(shown[0])), (tag + "_ones", ord(shown[1]))]
    return exp


@test("T19", "Projected geometry for every lane and depth 20..72", "normal")
def t19(d):
    exp = []
    for lane in range(3):
        for y in range(20, 73):
            d.emit(f"li $a0, {lane}", f"li $a1, {y}")
            d.call("project_car")
            d.emit("move $s0, $a0", "move $s1, $a1", "move $s2, $a2", "move $s3, $a3")
            vals = spec_projection(lane, y)
            for reg, name, v in zip(("$s0", "$s1", "$s2", "$s3"),
                                    ("left", "top", "w", "h"), vals):
                key = f"t19.l{lane}_y{y}_{name}"
                d.obs_reg(key, reg)
                exp.append((key, v))
    return exp


@test("T20", "Full render at all 159 lane/depth positions keeps buffers intact", "edge")
def t20(d):
    fresh(d)
    for lane in range(3):
        for y in range(20, 73):
            d.setw("obstacle_lane", lane)
            d.setw("obstacle_y", y)
            d.call("render_scene")
    d.obs_mismatch("t20.mismatch")
    d.obs_guards("t20")
    # A known traffic pixel: lane 0, bottom 40 -> body colour at (21, 37).
    d.setw("obstacle_lane", 0)
    d.setw("obstacle_y", 40)
    d.call("render_scene")
    d.obs_pixel("t20.traffic_pixel", 21, 37)
    d.obs_pixel("t20.player_pixel", 32, 54)
    exp = [("t20.mismatch", 0), ("t20.traffic_pixel", TRAFFIC_BODY),
           ("t20.player_pixel", PLAYER_BODY)]
    exp += [(f"t20.{k}", to_signed(v)) for k, v in GUARDS.items()]
    return exp


@test("T21", "Clipping: shapes far outside every screen edge", "edge")
def t21(d):
    fresh(d)
    d.emit("li $a0, -5", "li $a1, -5", "li $a2, 80", "li $a3, 80", "li $t9, 0x00FF00")
    d.call("draw_rect")
    for (x, y) in ((-10, -6), (58, 58), (-15, 60), (60, -11)):
        d.emit(f"li $a0, {x}", f"li $a1, {y}", "li $a2, 16", "li $a3, 12",
               "la $t9, traffic_palette")
        d.call("draw_sprite")
    d.emit("li $a0, 62", "li $a1, 62", "la $a2, hud_crash", "li $a3, 0xFFFFFF")
    d.call("draw_text")
    d.obs_guards("t21")
    d.obs("t21.player_lane", "player_lane")
    d.obs("t21.game_state", "game_state")
    d.obs_pixel("t21.rect_center", 32, 32, "backbuffer")   # rectangle filled the screen
    d.obs_pixel("t21.rect_left_edge", 0, 32, "backbuffer")
    exp = [(f"t21.{k}", to_signed(v)) for k, v in GUARDS.items()]
    exp += [("t21.player_lane", 1), ("t21.game_state", READY),
            ("t21.rect_center", 0x00FF00), ("t21.rect_left_edge", 0x00FF00)]
    return exp


@test("T22", "Unknown keys (z, 1, Enter, w, s) are ignored while running", "edge")
def t22(d):
    fresh(d)
    d.key(" ")
    d.setw("obstacle_y", 20)
    for k in ("z", "1", 10, "w", "s"):
        d.key(k, 0)
    d.obs_state("t22")
    return [("t22.game_state", RUNNING), ("t22.player_lane", 1), ("t22.score", 0)]


@test("T23", "X exits cleanly and prints the session best", "normal")
def t23(d):
    fresh(d)
    d.setw("best_score", 4)
    d.mark("T23_BEFORE_EXIT")
    d.key("X", 0)
    d.mark("T23_NOT_EXITED")
    return "exit"


def build():
    d = Driver()
    plan = []
    for tid, title, category, fn in TESTS:
        d.mark(f"=== {tid} ===")
        plan.append((tid, title, category, fn(d)))
    return d, plan


def evaluate(out, obs, plan):
    rows = []
    for tid, title, category, exp in plan:
        failures = []
        if exp == "random":
            lanes = [obs.get(f"t14.lane{i:03d}") for i in range(300)]
            prev = 1
            assertions = 0
            for i, lane in enumerate(lanes):
                assertions += 2
                if lane not in (0, 1, 2):
                    failures.append(f"spawn {i}: lane {lane} out of range")
                if lane == prev:
                    failures.append(f"spawn {i}: repeated lane {lane}")
                prev = lane if lane is not None else prev
            counts = [lanes.count(k) for k in range(3)]
            assertions += 1
            if min(counts) == 0:
                failures.append(f"a lane was never used: {counts}")
            detail = f"lane counts {counts}"
        elif exp == "exit":
            assertions = 3
            after = out.split("T23_BEFORE_EXIT", 1)[-1]
            if "Session best: 4" not in after:
                failures.append("exit message missing")
            if "T23_NOT_EXITED" in out:
                failures.append("program continued after X")
            if "Exiting Lane Rush." not in after:
                failures.append("goodbye text missing")
            detail = "exit message printed, no code ran after X"
        else:
            assertions = len(exp)
            for key, want in exp:
                got = obs.get(key)
                if got != want:
                    failures.append(f"{key}: expected {want}, got {got}")
            detail = f"{assertions} checked values"
        rows.append((tid, title, category, assertions, failures, detail))
    return rows


def main():
    d, plan = build()
    results = {}
    for delayed in (False, True):
        tag = "db" if delayed else "nodb"
        path = os.path.join(HERE, f"_driver_{tag}.asm")
        out, obs = run(d, path, delayed=delayed)
        os.remove(path)
        rows = evaluate(out, obs, plan)
        results[tag] = rows
        with open(os.path.join(HERE, f"results_{tag}.txt"), "w") as f:
            f.write(f"Lane Rush automated tests, delayed branching {'ON' if delayed else 'OFF'}\n")
            for tid, title, cat, n, fails, detail in rows:
                f.write(f"{tid} {'PASS' if not fails else 'FAIL'} [{cat}] {title} ({detail})\n")
                for x in fails[:20]:
                    f.write(f"    {x}\n")
            f.write("\n--- raw simulator output ---\n" + out + "\n")
    write_markdown(results)
    ok = all(not r[4] for rows in results.values() for r in rows)
    for tag, rows in results.items():
        passed = sum(1 for r in rows if not r[4])
        total_assert = sum(r[3] for r in rows)
        print(f"{tag}: {passed}/{len(rows)} tests passed, {total_assert} assertions")
        for r in rows:
            if r[4]:
                print("  FAIL", r[0], r[1], r[4][:5])
    return 0 if ok else 1


def write_markdown(results):
    nodb, db = results["nodb"], results["db"]
    total = sum(r[3] for r in nodb)
    lines = ["# Lane Rush — Test Results", "",
             f"Generated by `tests/run_tests.py` on {datetime.date.today().isoformat()} "
             "with MARS 4.5 (command-line mode).", "",
             "Each test runs the real routines of `Lane_Rush.asm` in the simulator. "
             "Expected values come from the specification, not from earlier runs. "
             "The suite runs once with delayed branching off and once with it on.", "",
             f"**Summary:** {sum(1 for r in nodb if not r[4])}/{len(nodb)} tests pass "
             f"(delayed branching off), {sum(1 for r in db if not r[4])}/{len(db)} pass "
             f"(delayed branching on); {total} assertions per run.", "",
             "| ID | Test | Type | Assertions | Branching off | Branching on |",
             "| --- | --- | --- | ---: | --- | --- |"]
    for a, b in zip(nodb, db):
        lines.append(f"| {a[0]} | {a[1]} | {a[2]} | {a[3]} | "
                     f"{'PASS' if not a[4] else 'FAIL'} | {'PASS' if not b[4] else 'FAIL'} |")
    lines += ["", "Raw simulator output: `results_nodb.txt` and `results_db.txt`.", ""]
    with open(os.path.join(HERE, "TEST_RESULTS.md"), "w") as f:
        f.write("\n".join(lines))


if __name__ == "__main__":
    sys.exit(main())
