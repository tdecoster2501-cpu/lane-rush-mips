# Lane Rush -- Final version (v4), CS 240 Final Project
# Authors: Raphael Mainguy and Tobias Decoster
# MIPS assembly for MARS 4.5. All graphics are drawn by this program.
# Bitmap Display: units 4x4, display 256x256, base 0x10010000.
# Keep Bitmap Display and Keyboard/Display MMIO open and connected.
# Click the lower KEYBOARD text area BEFORE pressing any game controls.
# Space: start | A/Q: left | D: right | P: pause | R: ready | X: exit
# v4 adds a session best score (HI). It survives R resets, not program exit.
#
# This is a 2D perspective illusion, not a 3D engine. Lane positions stay
# discrete. Traffic grows as it approaches; one active car keeps routes fair.
# A back buffer and changed-pixel output avoid clearing the visible image.

.eqv STATE_READY 0
.eqv STATE_RUNNING 1
.eqv STATE_PAUSED 2
.eqv STATE_OVER 3
.eqv PLAYER_BOTTOM 60
.eqv SPAWN_BOTTOM 20
.eqv EXIT_BOTTOM 73
.eqv FRAME_DELAY 20

.data 0x10010000
framebuffer: .space 16384       # The only buffer observed by Bitmap Display.
frame_guard: .word 0x13579bdf
backbuffer: .space 16384
back_guard: .word 0x2468ace0
background: .space 16384
background_guard: .word 0x12345678
player_lane: .word 1
obstacle_lane: .word 1
obstacle_y: .word SPAWN_BOTTOM  # Bottom edge of the projected traffic sprite.
game_state: .word STATE_READY
score: .word 0                 # Number of vehicles safely passed.
speed_level: .word 1           # 1..5; increases every two passes.
step_ms: .word 140             # 140, 120, 100, 80, 60 ms per depth step.
accumulator: .word 0
scroll_phase: .word 0
last_time: .word 0
scene_dirty: .word 0
best_score: .word 0            # Session best; kept across R, cleared on Run.
welcome: .asciiz "LANE RUSH - Final version v4\nKeep both MARS tools OPEN and CONNECTED.\nClick the lower MMIO KEYBOARD text area, not a tool button.\nSpace: start | A/Q: left | D: right | P: pause | R: reset | X: exit\nPASS counts vehicles avoided. HI is the session best. The top-right bars show speed level.\n"
ready_text: .asciiz "READY - Arrange the windows, then press SPACE in the MMIO keyboard area.\n"
running_text: .asciiz "RUNNING - Press P before switching windows.\n"
paused_text: .asciiz "PAUSED - Press P to resume.\n"
crash_text: .asciiz "GAME OVER - Press R, then SPACE when ready.\n"
pass_text: .asciiz "Passed: "
speed_text: .asciiz " | Speed level: "
newline: .asciiz "\n"
best_text: .asciiz "Session best: "
bye_text: .asciiz "Exiting Lane Rush. "
hud_pass: .asciiz "PASS"
hud_speed: .asciiz "S"
hud_number: .asciiz "00"
hud_hi: .asciiz "HI"
hud_best: .asciiz "00"
hud_ready: .asciiz "READY"
hud_drive: .asciiz "DRIVE"
hud_pause: .asciiz "PAUSE"
hud_crash: .asciiz "CRASH"
.align 2
# Sprite indices: transparent, outline, body, shadow, glass, reflection,
# taillight, license plate, tire, bumper, body highlight.
player_palette: .word 0, 0x101723, 0x18B7B0, 0x087B84, 0x193B51, 0xA9D9E5, 0xFF405D, 0xF8EDD2, 0x080D16, 0x405465, 0x64E6CD
traffic_palette: .word 0, 0x241C2B, 0xEE9750, 0xB45138, 0x29394D, 0xBED9DF, 0xFF274D, 0xF8EDD2, 0x080D16, 0x534956, 0xFFD18B
car_sprite:
    .byte 0, 0, 0, 0, 1, 1, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0
    .byte 0, 0, 0, 1, 10, 10, 10, 10, 10, 10, 10, 10, 1, 0, 0, 0
    .byte 0, 0, 1, 10, 4, 5, 5, 5, 5, 5, 5, 4, 10, 1, 0, 0
    .byte 0, 0, 1, 10, 4, 4, 4, 4, 4, 4, 4, 4, 10, 1, 0, 0
    .byte 0, 1, 1, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 1, 1, 0
    .byte 1, 8, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 8, 1
    .byte 1, 8, 6, 6, 6, 2, 2, 2, 2, 2, 2, 6, 6, 6, 8, 1
    .byte 1, 8, 3, 3, 3, 3, 7, 7, 7, 7, 3, 3, 3, 3, 8, 1
    .byte 1, 8, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 8, 1
    .byte 1, 8, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 8, 1
    .byte 0, 8, 8, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 8, 8, 0
    .byte 0, 8, 8, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 8, 8, 0
font_rows:
    .byte 2, 5, 7, 5, 5 # A
    .byte 6, 5, 6, 5, 6 # B
    .byte 3, 4, 4, 4, 3 # C
    .byte 6, 5, 5, 5, 6 # D
    .byte 7, 4, 6, 4, 7 # E
    .byte 7, 4, 6, 4, 4 # F
    .byte 3, 4, 5, 5, 3 # G
    .byte 5, 5, 7, 5, 5 # H
    .byte 7, 2, 2, 2, 7 # I
    .byte 1, 1, 1, 5, 2 # J
    .byte 5, 5, 6, 5, 5 # K
    .byte 4, 4, 4, 4, 7 # L
    .byte 5, 7, 7, 5, 5 # M
    .byte 5, 7, 7, 7, 5 # N
    .byte 2, 5, 5, 5, 2 # O
    .byte 6, 5, 6, 4, 4 # P
    .byte 2, 5, 5, 7, 3 # Q
    .byte 6, 5, 6, 5, 5 # R
    .byte 3, 4, 2, 1, 6 # S
    .byte 7, 2, 2, 2, 2 # T
    .byte 5, 5, 5, 5, 7 # U
    .byte 5, 5, 5, 5, 2 # V
    .byte 5, 5, 7, 7, 5 # W
    .byte 5, 5, 2, 5, 5 # X
    .byte 5, 5, 2, 2, 2 # Y
    .byte 7, 1, 2, 4, 7 # Z
    .byte 7, 5, 5, 5, 7 # 0
    .byte 2, 6, 2, 2, 7 # 1
    .byte 6, 1, 7, 4, 7 # 2
    .byte 6, 1, 3, 1, 6 # 3
    .byte 5, 5, 7, 1, 1 # 4
    .byte 7, 4, 6, 1, 6 # 5
    .byte 3, 4, 7, 5, 7 # 6
    .byte 7, 1, 2, 2, 2 # 7
    .byte 7, 5, 7, 5, 7 # 8
    .byte 7, 5, 7, 1, 6 # 9

.text
.globl main
main:
    li $v0, 4
    la $a0, welcome
    syscall
    jal build_background
    nop
    jal reset_game
    nop
    li $v0, 30
    syscall
    sw $a0, last_time
main_loop:
    jal read_key
    nop
    move $s6, $v0
    li $v0, 30
    syscall
    lw $t0, last_time
    subu $a1, $a0, $t0
    sw $a0, last_time
    # Clamp catch-up after a stalled window. Collision is checked each step.
    bltz $a1, clock_reset
    nop
    ble $a1, 200, clock_ready
    nop
    li $a1, 200
    j clock_ready
    nop
clock_reset:
    move $a1, $zero
clock_ready:
    move $a0, $s6
    jal process_frame
    nop
    li $v0, 32
    li $a0, FRAME_DELAY
    syscall
    j main_loop
    nop

# a0 = raw key (0 = no event), a1 = elapsed milliseconds (0..200).
# READY, PAUSED, and OVER do not accumulate simulation time.
process_frame:
    addiu $sp, $sp, -16
    sw $ra, 12($sp)
    sw $s0, 8($sp)
    sw $s1, 4($sp)
    move $s0, $a0
    move $s1, $a1
    beq $s0, 32, start_game    # Check real space before case conversion.
    nop
    ori $t0, $s0, 32
    beq $t0, 120, quit_game
    nop
    beq $t0, 114, restart_game
    nop
    beq $t0, 112, toggle_pause
    nop
check_running:
    lw $t0, game_state
    bne $t0, STATE_RUNNING, frame_done
    nop
    ori $t0, $s0, 32
    beq $t0, 97, input_left
    nop
    beq $t0, 113, input_left
    nop
    beq $t0, 100, input_right
    nop
    j update_frame
    nop
input_left:
    jal move_left
    nop
    j update_frame
    nop
input_right:
    jal move_right
    nop
update_frame:
    # A lane change can enter a car before any time step occurs.
    jal check_collision
    nop
    bnez $v0, crash_game
    nop
    lw $t0, accumulator
    addu $t0, $t0, $s1
    sw $t0, accumulator
simulation_steps:
    lw $t0, accumulator
    lw $t1, step_ms
    blt $t0, $t1, render_if_needed
    nop
    subu $t0, $t0, $t1
    sw $t0, accumulator
    jal advance_obstacle
    nop
    jal check_collision
    nop
    bnez $v0, crash_game
    nop
    j simulation_steps
    nop
render_if_needed:
    lw $t0, scene_dirty
    beqz $t0, frame_done
    nop
    j render_frame
    nop
crash_game:
    li $t0, STATE_OVER
    sw $t0, game_state
    li $v0, 4
    la $a0, crash_text
    syscall
    jal print_best
    nop
render_frame:
    jal render_scene
    nop
frame_done:
    lw $s1, 4($sp)
    lw $s0, 8($sp)
    lw $ra, 12($sp)
    addiu $sp, $sp, 16
    jr $ra
    nop
restart_game:
    jal reset_game
    nop
    j frame_done
    nop
start_game:
    lw $t0, game_state
    bne $t0, STATE_READY, check_running
    nop
    li $t0, STATE_RUNNING
    sw $t0, game_state
    li $v0, 4
    la $a0, running_text
    syscall
    j render_frame
    nop
toggle_pause:
    lw $t0, game_state
    beq $t0, STATE_PAUSED, resume_game
    nop
    bne $t0, STATE_RUNNING, frame_done
    nop
    li $t0, STATE_PAUSED
    sw $t0, game_state
    li $v0, 4
    la $a0, paused_text
    syscall
    j render_frame
    nop
resume_game:
    li $t0, STATE_RUNNING
    sw $t0, game_state
    li $v0, 4
    la $a0, running_text
    syscall
    j render_frame
    nop
quit_game:
    li $v0, 4
    la $a0, bye_text
    syscall
    jal print_best
    nop
    li $v0, 10
    syscall

# Print "Session best: N" and a newline on the Run I/O console.
print_best:
    li $v0, 4
    la $a0, best_text
    syscall
    li $v0, 1
    lw $a0, best_score
    syscall
    li $v0, 4
    la $a0, newline
    syscall
    jr $ra
    nop

read_key:
    move $v0, $zero
    lui $t0, 0xffff
    lw $t1, 0($t0)
    andi $t1, $t1, 1
    beqz $t1, key_done
    nop
    lw $v0, 4($t0)
key_done:
    jr $ra
    nop
move_left:
    lw $t0, player_lane
    blez $t0, move_done
    nop
    addiu $t0, $t0, -1
    sw $t0, player_lane
    li $t0, 1
    sw $t0, scene_dirty
move_done:
    jr $ra
    nop
move_right:
    lw $t0, player_lane
    bge $t0, 2, move_done
    nop
    addiu $t0, $t0, 1
    sw $t0, player_lane
    li $t0, 1
    sw $t0, scene_dirty
    jr $ra
    nop

reset_game:
    addiu $sp, $sp, -8
    sw $ra, 4($sp)
    li $t0, 1
    sw $t0, player_lane
    sw $t0, speed_level
    sw $zero, game_state
    sw $zero, score
    sw $zero, accumulator
    sw $zero, scroll_phase
    li $t0, 140
    sw $t0, step_ms
    jal spawn_obstacle
    nop
    # Force repaint even if the user just reconnected Bitmap Display.
    la $t0, framebuffer
    li $t1, 4096
    li $t2, -1
reset_pixels:
    sw $t2, 0($t0)
    addiu $t0, $t0, 4
    addiu $t1, $t1, -1
    bnez $t1, reset_pixels
    nop
    jal render_scene
    nop
    li $v0, 4
    la $a0, ready_text
    syscall
    lw $ra, 4($sp)
    addiu $sp, $sp, 8
    jr $ra
    nop

# Pick either of the other lanes. Consecutive cars cannot use the same lane.
spawn_obstacle:
    li $v0, 42
    li $a0, 0
    li $a1, 2
    syscall
    lw $t0, obstacle_lane
    addu $t0, $t0, $a0
    addiu $t0, $t0, 1
    li $t1, 3
    div $t0, $t1
    mfhi $t0
    sw $t0, obstacle_lane
    li $t0, SPAWN_BOTTOM
    sw $t0, obstacle_y
    jr $ra
    nop

advance_obstacle:
    addiu $sp, $sp, -8
    sw $ra, 4($sp)
    li $t0, 1
    sw $t0, scene_dirty
    lw $t0, scroll_phase
    addiu $t0, $t0, 1
    li $t1, 12
    div $t0, $t1
    mfhi $t0
    sw $t0, scroll_phase
    lw $t0, obstacle_y
    addiu $t0, $t0, 1
    sw $t0, obstacle_y
    blt $t0, EXIT_BOTTOM, advance_done
    nop
    lw $t0, score
    addiu $t0, $t0, 1
    sw $t0, score
    jal update_speed
    nop
    jal spawn_obstacle
    nop
    li $v0, 4
    la $a0, pass_text
    syscall
    li $v0, 1
    lw $a0, score
    syscall
    li $v0, 4
    la $a0, speed_text
    syscall
    li $v0, 1
    lw $a0, speed_level
    syscall
    # Raise the session best as soon as the current run beats it.
    lw $t0, score
    lw $t1, best_score
    ble $t0, $t1, best_unchanged
    nop
    sw $t0, best_score
best_unchanged:
    li $v0, 4
    la $a0, newline
    syscall
advance_done:
    lw $ra, 4($sp)
    addiu $sp, $sp, 8
    jr $ra
    nop
update_speed:
    lw $t0, score
    srl $t0, $t0, 1
    addiu $t0, $t0, 1
    ble $t0, 5, speed_ready
    nop
    li $t0, 5
speed_ready:
    sw $t0, speed_level
    li $t1, 20
    mul $t0, $t0, $t1
    li $t1, 160
    subu $t1, $t1, $t0
    sw $t1, step_ms
    jr $ra
    nop

# Cars stay in separate lanes. For equal lanes, use projected vertical bounds.
# Player occupies rows 49..60; traffic top comes from the same sprite geometry.
check_collision:
    move $v0, $zero
    lw $t0, player_lane
    lw $t1, obstacle_lane
    bne $t0, $t1, collision_done
    nop
    lw $t0, obstacle_y
    blt $t0, 49, collision_done
    nop
    # At these depths the traffic sprite is at most twelve cells high.
    # Compute its actual height to match the scaled drawing.
    addiu $t1, $t0, -20
    li $t2, 12
    mul $t1, $t1, $t2
    li $t2, 40
    div $t1, $t2
    mflo $t1
    addiu $t1, $t1, 4
    ble $t1, 16, collision_width
    nop
    li $t1, 16
collision_width:
    li $t2, 12
    mul $t1, $t1, $t2
    srl $t1, $t1, 4
    subu $t0, $t0, $t1
    addiu $t0, $t0, 1
    bgt $t0, PLAYER_BOTTOM, collision_done
    nop
    li $v0, 1
collision_done:
    jr $ra
    nop

# a0=lane, a1=bottom. Return a0=left,a1=top,a2=width,a3=height.
# Perspective: road half-width grows with depth; sprite width grows 4..16.
project_car:
    move $t7, $a1
    addiu $t0, $a1, -20
    li $t1, 12
    mul $t0, $t0, $t1
    li $t1, 40
    div $t0, $t1
    mflo $t0
    addiu $a2, $t0, 4
    ble $a2, 16, projection_size
    nop
    li $a2, 16
projection_size:
    li $t0, 12
    mul $a3, $a2, $t0
    srl $a3, $a3, 4
    ble $t7, 60, projection_depth
    nop
    li $t7, 60
projection_depth:
    addiu $t0, $t7, -19
    li $t1, 27
    mul $t0, $t0, $t1
    li $t1, 44
    div $t0, $t1
    mflo $t0
    addiu $t0, $t0, 5
    sll $t0, $t0, 1
    li $t1, 3
    div $t0, $t1
    mflo $t0
    addiu $t1, $a0, -1
    mul $t0, $t0, $t1
    addiu $t0, $t0, 32
    srl $t1, $a2, 1
    subu $a0, $t0, $t1
    subu $a1, $a1, $a3
    addiu $a1, $a1, 1
    jr $ra
    nop

# Build a static scene once in backbuffer, then keep a pristine copy.
build_background:
    addiu $sp, $sp, -16
    sw $ra, 12($sp)
    sw $s0, 8($sp)
    sw $s1, 4($sp)
    li $a0, 0
    li $a1, 0
    li $a2, 64
    li $a3, 64
    li $t9, 0x254D43
    jal draw_rect
    nop
    li $a0, 0
    li $a1, 0
    li $a2, 64
    li $a3, 19
    li $t9, 0x172B46
    jal draw_rect
    nop
    # Small sunset disk and distant land bands.
    li $a0, 48
    li $a1, 10
    li $a2, 5
    li $a3, 5
    li $t9, 0xF5C48C
    jal draw_rect
    nop
    li $a0, 0
    li $a1, 17
    li $a2, 64
    li $a3, 2
    li $t9, 0x42666B
    jal draw_rect
    nop
    li $a0, 0
    li $a1, 15
    li $a2, 13
    li $a3, 3
    li $t9, 0x304F62
    jal draw_rect
    nop
    li $a0, 55
    li $a1, 14
    li $a2, 9
    li $a3, 4
    li $t9, 0x304F62
    jal draw_rect
    nop
    li $s0, 19
background_road_row:
    addiu $t0, $s0, -19
    li $t1, 27
    mul $t0, $t0, $t1
    li $t1, 44
    div $t0, $t1
    mflo $s1
    addiu $s1, $s1, 5
    li $a0, 32
    subu $a0, $a0, $s1
    move $a1, $s0
    sll $a2, $s1, 1
    li $a3, 1
    li $t9, 0x303947
    jal draw_rect
    nop
    # Light road edges, one cell wide.
    li $a0, 32
    subu $a0, $a0, $s1
    move $a1, $s0
    li $a2, 1
    li $a3, 1
    li $t9, 0xCAD5CE
    jal draw_rect
    nop
    addiu $a0, $s1, 31
    move $a1, $s0
    li $a2, 1
    li $a3, 1
    li $t9, 0xCAD5CE
    jal draw_rect
    nop
    addiu $s0, $s0, 1
    blt $s0, 64, background_road_row
    nop
    la $t0, backbuffer
    la $t1, background
    li $t2, 4096
save_background:
    lw $t3, 0($t0)
    sw $t3, 0($t1)
    addiu $t0, $t0, 4
    addiu $t1, $t1, 4
    addiu $t2, $t2, -1
    bnez $t2, save_background
    nop
    lw $s1, 4($sp)
    lw $s0, 8($sp)
    lw $ra, 12($sp)
    addiu $sp, $sp, 16
    jr $ra
    nop

render_scene:
    addiu $sp, $sp, -16
    sw $ra, 12($sp)
    sw $s0, 8($sp)
    la $t0, background
    la $t1, backbuffer
    li $t2, 4096
restore_background:
    lw $t3, 0($t0)
    sw $t3, 0($t1)
    addiu $t0, $t0, 4
    addiu $t1, $t1, 4
    addiu $t2, $t2, -1
    bnez $t2, restore_background
    nop
    jal draw_markings
    nop
    lw $a0, obstacle_lane
    lw $a1, obstacle_y
    jal project_car
    nop
    la $t9, traffic_palette
    jal draw_sprite
    nop
    lw $a0, player_lane
    li $a1, PLAYER_BOTTOM
    jal project_car
    nop
    la $t9, player_palette
    jal draw_sprite
    nop
    # Small top HUD: passed vehicles, capped display 99, and speed bars.
    li $a0, 2
    li $a1, 2
    la $a2, hud_pass
    li $a3, 0xD9E5EF
    jal draw_text
    nop
    lw $a0, score
    la $a1, hud_number
    jal format_two_digits
    nop
    li $a0, 21
    li $a1, 2
    la $a2, hud_number
    li $a3, 0x64E6CD
    jal draw_text
    nop
    li $a0, 37
    li $a1, 2
    la $a2, hud_speed
    li $a3, 0xD9E5EF
    jal draw_text
    nop
    li $s0, 0
speed_bar_loop:
    sll $a0, $s0, 2
    addiu $a0, $a0, 43
    li $a1, 3
    li $a2, 3
    li $a3, 3
    li $t9, 0x34516A
    lw $t0, speed_level
    bge $s0, $t0, speed_bar_draw
    nop
    li $t9, 0xF5C48C
speed_bar_draw:
    jal draw_rect
    nop
    addiu $s0, $s0, 1
    blt $s0, 5, speed_bar_loop
    nop
    # Session best below PASS, capped at 99 on screen like the score.
    li $a0, 2
    li $a1, 10
    la $a2, hud_hi
    li $a3, 0xD9E5EF
    jal draw_text
    nop
    lw $a0, best_score
    la $a1, hud_best
    jal format_two_digits
    nop
    li $a0, 12
    li $a1, 10
    la $a2, hud_best
    li $a3, 0xF5C48C
    jal draw_text
    nop
    # Status text remains visible even when the console is behind a tool.
    lw $t0, game_state
    la $a2, hud_ready
    li $a3, 0xEAF4EF
    beq $t0, STATE_READY, status_draw
    nop
    la $a2, hud_drive
    li $a3, 0x64E6CD
    beq $t0, STATE_RUNNING, status_draw
    nop
    la $a2, hud_pause
    li $a3, 0xF5C48C
    beq $t0, STATE_PAUSED, status_draw
    nop
    la $a2, hud_crash
    li $a3, 0xFF7289
status_draw:
    li $a0, 22
    li $a1, 10
    jal draw_text
    nop
    # Only changed words are sent to Bitmap Display's memory observer.
    la $t0, backbuffer
    la $t1, framebuffer
    li $t2, 4096
flush_frame:
    lw $t3, 0($t0)
    lw $t4, 0($t1)
    beq $t3, $t4, flush_next
    nop
    sw $t3, 0($t1)
flush_next:
    addiu $t0, $t0, 4
    addiu $t1, $t1, 4
    addiu $t2, $t2, -1
    bnez $t2, flush_frame
    nop
    sw $zero, scene_dirty
    lw $s0, 8($sp)
    lw $ra, 12($sp)
    addiu $sp, $sp, 16
    jr $ra
    nop

# a0 = value, a1 = address of a 2-character buffer. Writes "00".."99";
# negative values show 00 and values above 99 show 99.
format_two_digits:
    bgez $a0, digits_not_negative
    nop
    move $a0, $zero
digits_not_negative:
    ble $a0, 99, digits_capped
    nop
    li $a0, 99
digits_capped:
    li $t1, 10
    div $a0, $t1
    mflo $t0
    mfhi $t1
    addiu $t0, $t0, 48
    addiu $t1, $t1, 48
    sb $t0, 0($a1)
    sb $t1, 1($a1)
    jr $ra
    nop

# Reciprocal depth creates shorter dashes near the horizon.
draw_markings:
    li $t0, 20
marking_row:
    addiu $t1, $t0, -13
    li $t2, 512
    div $t2, $t1
    mflo $t2
    lw $t3, scroll_phase
    addu $t2, $t2, $t3
    li $t3, 12
    div $t2, $t3
    mfhi $t2
    bge $t2, 6, marking_next
    nop
    addiu $t1, $t0, -19
    li $t2, 27
    mul $t1, $t1, $t2
    li $t2, 44
    div $t1, $t2
    mflo $t1
    addiu $t1, $t1, 5
    li $t2, 3
    div $t1, $t2
    mflo $t1
    sll $t2, $t0, 6
    addiu $t2, $t2, 32
    subu $t3, $t2, $t1
    addu $t4, $t2, $t1
    sll $t3, $t3, 2
    sll $t4, $t4, 2
    la $t5, backbuffer
    addu $t3, $t3, $t5
    addu $t4, $t4, $t5
    li $t6, 0xABBBC2
    sw $t6, 0($t3)
    sw $t6, 0($t4)
marking_next:
    addiu $t0, $t0, 1
    blt $t0, 64, marking_row
    nop
    jr $ra
    nop

# Draw the indexed 16x12 rear-view sprite at any projected size.
# a0=left,a1=top,a2=width,a3=height,t9=palette; nearest-neighbor scaling.
# Every destination coordinate is clipped before writing to backbuffer.
draw_sprite:
    li $t0, 0
sprite_row:
    bge $t0, $a3, sprite_done
    nop
    addu $t7, $a1, $t0
    bltz $t7, sprite_next_row
    nop
    bge $t7, 64, sprite_done
    nop
    li $t2, 12
    mul $t2, $t0, $t2
    div $t2, $a3
    mflo $t2
    sll $t2, $t2, 4
    li $t1, 0
sprite_column:
    bge $t1, $a2, sprite_next_row
    nop
    addu $t6, $a0, $t1
    bltz $t6, sprite_next_column
    nop
    bge $t6, 64, sprite_next_column
    nop
    sll $t3, $t1, 4
    div $t3, $a2
    mflo $t3
    addu $t3, $t3, $t2
    la $t4, car_sprite
    addu $t3, $t3, $t4
    lbu $t4, 0($t3)
    beqz $t4, sprite_next_column
    nop
    sll $t4, $t4, 2
    addu $t4, $t4, $t9
    lw $t5, 0($t4)
    sll $t8, $t7, 6
    addu $t8, $t8, $t6
    sll $t8, $t8, 2
    la $t3, backbuffer
    addu $t8, $t8, $t3
    sw $t5, 0($t8)
sprite_next_column:
    addiu $t1, $t1, 1
    j sprite_column
    nop
sprite_next_row:
    addiu $t0, $t0, 1
    j sprite_row
    nop
sprite_done:
    jr $ra
    nop

# 3x5 text. a0=x, a1=y, a2=null-terminated uppercase/digit string, a3=color.
draw_text:
    lbu $t0, 0($a2)
    beqz $t0, text_done
    nop
    blt $t0, 48, text_next
    nop
    bgt $t0, 57, text_letter
    nop
    addiu $t0, $t0, -22        # '0' -> glyph 26.
    j text_glyph
    nop
text_letter:
    blt $t0, 65, text_next
    nop
    bgt $t0, 90, text_next
    nop
    addiu $t0, $t0, -65
text_glyph:
    li $t1, 5
    mul $t0, $t0, $t1
    la $t1, font_rows
    addu $t1, $t1, $t0
    li $t2, 0
text_row:
    addu $t8, $t1, $t2
    lbu $t3, 0($t8)
    li $t4, 0
text_column:
    li $t5, 4
    srlv $t5, $t5, $t4
    and $t5, $t5, $t3
    beqz $t5, text_next_column
    nop
    addu $t6, $a1, $t2
    addu $t7, $a0, $t4
    bltz $t6, text_next_column
    nop
    bge $t6, 64, text_next_column
    nop
    bltz $t7, text_next_column
    nop
    bge $t7, 64, text_next_column
    nop
    sll $t6, $t6, 6
    addu $t6, $t6, $t7
    sll $t6, $t6, 2
    la $t8, backbuffer
    addu $t6, $t6, $t8
    sw $a3, 0($t6)
text_next_column:
    addiu $t4, $t4, 1
    blt $t4, 3, text_column
    nop
    addiu $t2, $t2, 1
    blt $t2, 5, text_row
    nop
text_next:
    addiu $a0, $a0, 4
    addiu $a2, $a2, 1
    j draw_text
    nop
text_done:
    jr $ra
    nop

# Solid rectangle in backbuffer. a0=x,a1=y,a2=w,a3=h,t9=RGB.
# Clip all edges; only temporary registers t0..t6 are clobbered.
draw_rect:
    move $t0, $a1
    addu $t1, $a1, $a3
rect_row:
    bge $t0, $t1, rect_done
    nop
    bge $t0, 64, rect_done
    nop
    bltz $t0, rect_next_row
    nop
    move $t4, $a0
    addu $t5, $a0, $a2
rect_column:
    bge $t4, $t5, rect_next_row
    nop
    bge $t4, 64, rect_next_row
    nop
    bltz $t4, rect_next_column
    nop
    sll $t2, $t0, 6
    addu $t2, $t2, $t4
    sll $t2, $t2, 2
    la $t3, backbuffer
    addu $t2, $t2, $t3
    sw $t9, 0($t2)
rect_next_column:
    addiu $t4, $t4, 1
    j rect_column
    nop
rect_next_row:
    addiu $t0, $t0, 1
    j rect_row
    nop
rect_done:
    jr $ra
    nop
