#!/usr/bin/env python3
"""Reproducible headless runs of the two demonstration scenarios.

Each scenario feeds a scripted key sequence to the real game routines in MARS,
with simulated time advancing 20 ms per frame (the game's FRAME_DELAY). A tiny
"pilot" decides when to change lanes, the way a careful player would: it only
looks at the same variables the screen shows (lanes and traffic depth).
The framebuffer is dumped at chosen moments and saved as PNG images.

Usage: python3 demo/run_scenarios.py   (writes demo/*.png and demo/*_log.txt)
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "tests"))
from mipsdriver import Driver, run, read_framebuffer  # noqa: E402

try:
    from PIL import Image
except ImportError:  # pragma: no cover
    Image = None

FRAME_MS = 20


class Scenario:
    def __init__(self, name, seed):
        self.name = name
        self.seed = seed
        self.steps = []        # callables taking a Driver
        self.snapshots = {}    # step index -> image name
        self.pilots = 0

    def step(self, fn):
        self.steps.append(fn)

    def snapshot(self, image):
        self.snapshots[len(self.steps)] = image

    def pilot(self, dodge_until_score, stop_score=None, stop_y=None, limit=6000):
        """Advance frames. Dodge while score < dodge_until_score.
        Stop when the game is over, or when score >= stop_score and the traffic
        depth >= stop_y."""
        self.pilots += 1
        n = self.pilots

        def fn(d):
            p = f"pilot{n}"
            k_a = d.string("  [pilot] press A -> lane ")
            k_d = d.string("  [pilot] press D -> lane ")
            at = d.string(" at t=")
            ms = d.string(" ms\\n")
            d.emit("li $s4, 0")
            d.label(f"{p}_loop")
            d.emit("lw $t0, game_state", "li $t1, 3", f"beq $t0, $t1, {p}_end", "nop")
            if stop_score is not None:
                d.emit("lw $t0, score", f"blt $t0, {stop_score}, {p}_go", "nop",
                       "lw $t0, obstacle_y", f"bge $t0, {stop_y}, {p}_end", "nop")
            d.label(f"{p}_go")
            d.emit("li $s6, 0",
                   "lw $t0, score", f"bge $t0, {dodge_until_score}, {p}_send", "nop",
                   "lw $t0, obstacle_lane", "lw $t1, player_lane",
                   f"bne $t0, $t1, {p}_send", "nop",
                   "lw $t2, obstacle_y", f"blt $t2, 40, {p}_send", "nop",
                   "li $s6, 97", f"la $s3, {k_a}",
                   f"bnez $t1, {p}_send", "nop",
                   "li $s6, 100", f"la $s3, {k_d}")
            d.label(f"{p}_send")
            d.emit("move $a0, $s6", f"li $a1, {FRAME_MS}")
            d.call("process_frame")
            d.emit(f"addiu $s5, $s5, {FRAME_MS}")
            d.emit(f"beqz $s6, {p}_next", "nop",
                   "li $v0, 4", "move $a0, $s3", "syscall",
                   "li $v0, 1", "lw $a0, player_lane", "syscall",
                   "li $v0, 4", f"la $a0, {at}", "syscall",
                   "li $v0, 1", "move $a0, $s5", "syscall",
                   "li $v0, 4", f"la $a0, {ms}", "syscall")
            d.label(f"{p}_next")
            d.emit("addiu $s4, $s4, 1", f"blt $s4, {limit}, {p}_loop", "nop")
            d.label(f"{p}_end")
        self.step(fn)

    def key(self, k, note):
        def fn(d):
            d.mark(f"  [input] {note}")
            d.key(k, 0)
        self.step(fn)

    def wait(self, ms, note):
        def fn(d):
            d.mark(f"  [input] {note}")
            for _ in range(ms // FRAME_MS):
                d.key(0, FRAME_MS)
            d.emit(f"addiu $s5, $s5, {ms}")
        self.step(fn)

    def observe(self, label):
        def fn(d):
            d.mark(f"--- {label} ---")
            d.obs_state(label)
        self.step(fn)

    def build(self, upto):
        d = Driver()
        d.seed(self.seed)
        d.emit("li $s5, 0")      # simulated clock in ms
        d.call("reset_game")
        for fn in self.steps[:upto]:
            fn(d)
        return d

    def run(self):
        work = os.path.join(HERE, "_work")
        os.makedirs(work, exist_ok=True)
        out, obs = run(self.build(len(self.steps)), os.path.join(work, "full.asm"))
        with open(os.path.join(HERE, f"{self.name}_log.txt"), "w") as f:
            f.write(out + "\n")
        for idx, image in self.snapshots.items():
            dump = os.path.join(work, image + ".hex")
            run(self.build(idx), os.path.join(work, image + ".asm"), dump=dump)
            save_png(read_framebuffer(dump), os.path.join(HERE, image + ".png"))
        return out, obs


def save_png(words, path, scale=6):
    if Image is None:
        return
    img = Image.new("RGB", (64, 64))
    img.putdata([((w >> 16) & 255, (w >> 8) & 255, w & 255) for w in words])
    img.resize((64 * scale, 64 * scale), Image.NEAREST).save(path)


def scenario_one():
    s = Scenario("scenario1_normal_play", seed=240)
    s.snapshot("s1_ready")
    s.key(" ", "Space: start the run")
    s.pilot(dodge_until_score=99, stop_score=1, stop_y=44)
    s.snapshot("s1_approach")
    s.observe("s1.mid")
    s.pilot(dodge_until_score=99, stop_score=8, stop_y=40)
    s.snapshot("s1_level5")
    s.observe("s1.end")
    return s


def scenario_two():
    s = Scenario("scenario2_pause_crash_reset", seed=95)
    s.key(" ", "Space: start the run")
    s.pilot(dodge_until_score=99, stop_score=3, stop_y=36)
    s.observe("s2.before_pause")
    s.key("p", "P: pause")
    s.wait(2000, "wait 2000 ms while paused (100 frames), pressing nothing")
    s.key("d", "D while paused (must be ignored)")
    s.snapshot("s2_paused")
    s.observe("s2.paused")
    s.key("p", "P: resume")
    s.pilot(dodge_until_score=0)  # stop steering: the next same-lane car hits
    s.snapshot("s2_crash")
    s.observe("s2.crash")
    s.key("a", "A after the crash (must be ignored)")
    s.wait(1000, "wait 1000 ms after the crash")
    s.observe("s2.after_crash_input")
    s.key("r", "R: reset")
    s.snapshot("s2_reset")
    s.observe("s2.reset")
    s.key(" ", "Space: start a second run")
    s.observe("s2.restart")
    return s


if __name__ == "__main__":
    for sc in (scenario_one(), scenario_two()):
        out, obs = sc.run()
        print(f"==== {sc.name} ====")
        for k, v in obs.items():
            print(f"{k}={v}")
