"""Small helper that generates MIPS driver programs for Lane Rush.

The driver is appended to the real game source (Lane_Rush.asm). The game's
`main` label is renamed so that the driver's `main` runs first, and the
driver then calls the game's own routines (process_frame, check_collision,
project_car, render_scene, ...). Nothing in the game logic is re-implemented
in MIPS: the driver only sets inputs, calls routines and prints observations
in the form `name=value`, which Python then compares with expected values.
"""

import os
import re
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
GAME = os.path.join(ROOT, "Lane_Rush.asm")
MARS = os.environ.get("MARS_JAR", os.path.join(ROOT, "tools", "Mars4_5.jar"))


class Driver:
    def __init__(self):
        self.data = []
        self.text = []
        self.n = 0

    # ---- low-level emitters -------------------------------------------------
    def emit(self, *lines):
        self.text.extend("    " + line for line in lines)

    def label(self, name):
        self.text.append(name + ":")

    def string(self, value):
        self.n += 1
        name = f"drv_str{self.n}"
        safe = value.replace('"', '\\"')
        self.data.append(f'{name}: .asciiz "{safe}"')
        return name

    def call(self, routine):
        # A nop follows every jump so the driver also works with delayed branching.
        self.emit(f"jal {routine}", "nop")

    # ---- game-level helpers -------------------------------------------------
    def key(self, key, ms=0):
        code = ord(key) if isinstance(key, str) else key
        self.emit(f"li $a0, {code}", f"li $a1, {ms}")
        self.call("process_frame")

    def setw(self, label, value):
        self.emit(f"li $t0, {value}", f"sw $t0, {label}")

    def seed(self, value):
        self.emit("li $v0, 40", "li $a0, 0", f"li $a1, {value}", "syscall")

    def _print_name(self, name):
        s = self.string(name + "=")
        self.emit("li $v0, 4", f"la $a0, {s}", "syscall")

    def _print_a0_int_nl(self):
        self.emit("li $v0, 1", "syscall", "li $v0, 11", "li $a0, 10", "syscall")

    def obs(self, name, label):
        """Print the word stored at a data label."""
        self._print_name(name)
        self.emit(f"lw $a0, {label}")
        self._print_a0_int_nl()

    def obs_reg(self, name, reg):
        """Print a register. Copy it to $s7 first because printing uses $a0/$v0."""
        self.emit(f"move $s7, {reg}")
        self._print_name(name)
        self.emit("move $a0, $s7")
        self._print_a0_int_nl()

    def obs_byte(self, name, label, offset=0):
        self._print_name(name)
        self.emit(f"la $t0, {label}", f"lbu $a0, {offset}($t0)")
        self._print_a0_int_nl()

    def obs_pixel(self, name, x, y, buffer="framebuffer"):
        self._print_name(name)
        self.emit(f"la $t0, {buffer}", f"lw $a0, {(y * 64 + x) * 4}($t0)")
        self._print_a0_int_nl()

    def mark(self, text):
        s = self.string(text + "\\n")
        self.emit("li $v0, 4", f"la $a0, {s}", "syscall")

    def obs_state(self, prefix):
        for name in ("game_state", "player_lane", "obstacle_lane", "obstacle_y",
                     "score", "speed_level", "step_ms", "accumulator", "best_score"):
            self.obs(f"{prefix}.{name}", name)

    def obs_guards(self, prefix):
        self.obs(f"{prefix}.frame_guard", "frame_guard")
        self.obs(f"{prefix}.back_guard", "back_guard")
        self.obs(f"{prefix}.background_guard", "background_guard")

    def obs_mismatch(self, name):
        """Count words that differ between framebuffer and backbuffer."""
        self.call("drv_count_mismatch")
        self.obs_reg(name, "$v0")

    def exit(self):
        self.emit("li $v0, 10", "syscall")

    # ---- program assembly ---------------------------------------------------
    HELPERS = """
drv_count_mismatch:
    la $t0, framebuffer
    la $t1, backbuffer
    li $t2, 4096
    move $v0, $zero
drv_mismatch_loop:
    lw $t3, 0($t0)
    lw $t4, 0($t1)
    beq $t3, $t4, drv_mismatch_same
    nop
    addiu $v0, $v0, 1
drv_mismatch_same:
    addiu $t0, $t0, 4
    addiu $t1, $t1, 4
    addiu $t2, $t2, -1
    bnez $t2, drv_mismatch_loop
    nop
    jr $ra
    nop
"""

    def program(self):
        game = open(GAME).read()
        game = game.replace(".globl main", ".globl game_main")
        game = re.sub(r"^main:", "game_main:", game, flags=re.M)
        parts = [game, "", "# ---------------- generated test driver ----------------",
                 ".data", ".align 2", "drv_buf: .asciiz \"??\"", ".align 2"]
        parts += self.data
        # Same start-up as the game's own main: build the static background once.
        parts += [".text", ".globl main", "main:", "    jal build_background", "    nop"]
        parts += self.text
        parts += ["    li $v0, 10", "    syscall", self.HELPERS]
        return "\n".join(parts) + "\n"


def run(driver, path, delayed=False, dump=None, timeout=600):
    """Assemble and run a driver in MARS. Returns (stdout, observations)."""
    with open(path, "w") as f:
        f.write(driver.program())
    cmd = ["java", "-jar", MARS, "nc", "sm", "ae2", "se3"]
    if delayed:
        cmd.append("db")
    if dump:
        cmd += ["dump", ".data", "HexText", dump]
    cmd.append(path)
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    out = "\n".join(l for l in proc.stdout.splitlines() if not l.startswith("Picked up"))
    if proc.returncode != 0:
        raise RuntimeError(f"MARS exit {proc.returncode}\n{out}\n{proc.stderr}")
    obs = {}
    for line in out.splitlines():
        m = re.match(r"^([A-Za-z0-9_.\[\]:-]+)=(-?\d+)$", line.strip())
        if m:
            obs[m.group(1)] = int(m.group(2))
    return out, obs


def read_framebuffer(dump_path):
    """Return the 4096 framebuffer words from a MARS HexText .data dump."""
    words = []
    with open(dump_path) as f:
        for line in f:
            line = line.strip()
            if line:
                words.append(int(line, 16))
            if len(words) == 4096:
                break
    return words
