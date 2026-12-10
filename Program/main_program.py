# CSC 102 — Defuse the Bomb (Party Game Edition) — Group 3
# Team: Max Daniell, Hayden, Josephine Burch, Sean Gilbert
# Integration: Sean Gilbert; December 9, 2026.
# Maze pacing: Sean Gilbert, 09-DEC-2026. I added the two countdown checkpoints.
# Description: Readable standalone distribution; Pi default with built-in wire mapping; optional desktop simulation.
# References: contributor and professor credits appear in the module headers below.
# Generated transparently by build_single_file.py; no embedded code or exec.


# ===== Original module: bomb_logic.py =====
# Course: CSC 102 — Group 3
# Project: Defuse the Bomb (Party Game Edition)
# Date last modified: 08-DEC-2026
# Description: Owns the five wires, progression, final hint, outcomes and reset.
# Puzzle completions, quadrant entries and disconnects arrive from the coordinator.
# Hardware, displays and countdown timing stay outside this module.

from random import Random


# This order is for public display and results, not for choosing safe wires.
COLORS = ("black", "white", "gray", "purple", "blue")


class Wire:
    # Store one wire's identity and state; BombController changes its fields.
    #
    # The underscore marks internal fields. In particular, the safe role must
    # never be included in the status shown to a player.

    def __init__(self, color, is_safe):
        self._color = color
        self._is_safe = is_safe
        self._unlocked = False
        self._cut = False


class BombController:
    # Keep five wires and handle one input at a time.
    # Tests can supply random generators to repeat the same game.
    # The wire generator needs shuffle(list) and choice(sequence);
    # the separate hint generator only needs choice(sequence).
    # Keep hint draws separate so they never change later wire choices.
    # Read get_status() and get_final_choice() instead of internal fields.

    def __init__(self, rng=None, hint_rng=None):
        self._rng = Random() if rng is None else rng
        self._hint_rng = Random() if hint_rng is None else hint_rng
        self._round_id = 1
        self._prepare_round()

    def _prepare_round(self):
        # Clear a round before allocating; only construction/reset calls this.
        self._outcome = "unarmed"
        self._phase = "unarmed"
        self._quadrant = 1
        self._pending_quadrant = None
        self._solved_quadrants = []
        self._entered_quadrants = []
        self._wires = {}
        self._progression = []
        self._hint_color = None
        self._allocated = False
        self.generate_safe_wires()

    def generate_safe_wires(self):
        # Assign three progression wires and one safe final option once.
        #
        # Keeping this guard prevents a caller from rerolling a game, even
        # while it is still unarmed. Reset is the way to start another round.
        if self._allocated:
            raise RuntimeError("Wire roles are already allocated; use reset().")

        order = list(COLORS)
        self._rng.shuffle(order)
        self._progression = order[:3]
        final_safe = self._rng.choice(order[3:])

        for color in COLORS:
            is_safe = color in self._progression or color == final_safe
            self._wires[color] = Wire(color, is_safe)
        self._allocated = True

    def _result(self, event, reason=None, cut_colors=None,
                unlocked_colors=None, advance_to=None):
        # Build the same fresh result shape for every action.
        #
        # Lists are copied so a caller cannot change an earlier result to
        # affect another result or the controller's internal state.
        return {
            "event": event,
            "reason": reason,
            "round_id": self._round_id,
            "outcome": self._outcome,
            "cut_colors": [] if cut_colors is None else list(cut_colors),
            "unlocked_colors": ([] if unlocked_colors is None
                                else list(unlocked_colors)),
            "advance_to": advance_to,
        }

    def _event_error(self, round_id, arming=False):
        # Check the game number and current state before reading input values.
        #
        # A round number belongs to the event when it is created. Checking it
        # first stops delayed events from an old game changing a new one.
        # Exact int checks reject booleans, since Python treats bool as int.
        if type(round_id) is not int or round_id < 1:
            return self._result("invalid", "invalid_input")
        if round_id != self._round_id:
            return self._result("ignored", "stale_round")
        if self._outcome in ("won", "lost"):
            return self._result("ignored", "game_over")
        if arming:
            if self._outcome == "active":
                return self._result("ignored", "already_armed")
        elif self._outcome == "unarmed":
            return self._result("ignored", "not_armed")
        return None

    def arm(self, connected_by_color, round_id=None):
        # Start Q1 only after a complete, all-connected input baseline.
        error = self._event_error(round_id, arming=True)
        if error is not None:
            return error

        # Missing keys mean an adapter error, not simply an unplugged wire.
        if not isinstance(connected_by_color, dict):
            return self._result("invalid", "invalid_input")
        if set(connected_by_color) != set(COLORS):
            return self._result("invalid", "invalid_input")
        if any(type(value) is not bool for value in connected_by_color.values()):
            return self._result("invalid", "invalid_input")
        if not all(connected_by_color.values()):
            return self._result("not_ready", "reconnect_required")

        self._outcome = "active"
        self._phase = "awaiting_puzzle"
        self._entered_quadrants.append(1)
        return self._result("ready")

    def unlock_next_wire(self, quadrant_id, round_id=None):
        # Accept a Q1–Q3 solve and unlock its one progression wire.
        error = self._event_error(round_id)
        if error is not None:
            return error
        if type(quadrant_id) is not int or not 1 <= quadrant_id <= 3:
            return self._result("invalid", "invalid_input")
        if quadrant_id in self._solved_quadrants:
            return self._result("ignored", "duplicate_solve")
        if quadrant_id != self._quadrant or self._phase != "awaiting_puzzle":
            return self._result("invalid", "out_of_order")

        color = self._progression[quadrant_id - 1]
        self._wires[color]._unlocked = True
        self._solved_quadrants.append(quadrant_id)
        self._phase = "awaiting_cut"
        return self._result("unlocked", unlocked_colors=[color])

    def enter_quadrant(self, quadrant_id, round_id=None):
        # Confirm actual entry after a cut has granted movement permission.
        error = self._event_error(round_id)
        if error is not None:
            return error
        if type(quadrant_id) is not int or not 1 <= quadrant_id <= 4:
            return self._result("invalid", "invalid_input")
        if quadrant_id in self._entered_quadrants:
            return self._result("ignored", "duplicate_entry")
        if (self._phase != "awaiting_entry"
                or quadrant_id != self._pending_quadrant):
            return self._result("invalid", "out_of_order")

        self._quadrant = quadrant_id
        self._entered_quadrants.append(quadrant_id)
        self._pending_quadrant = None
        unlocked = []
        if quadrant_id == 4:
            # The final choice IS puzzle four: both options unlock together.
            # Display colors in the usual order so their order does not reveal safety.
            for color in COLORS:
                if not self._wires[color]._cut:
                    self._wires[color]._unlocked = True
                    unlocked.append(color)
            # Three equally likely slots favor the safe wire; one misleads.
            # Draw only here, after every entry gate, and keep the color.
            correct_hint = self._hint_rng.choice((True, True, True, False))
            for color in unlocked:
                if self._wires[color]._is_safe == correct_hint:
                    self._hint_color = color
            self._phase = "final_choice"
        else:
            self._phase = "awaiting_puzzle"
        return self._result("entered", unlocked_colors=unlocked)

    def cut_wire(self, color, round_id=None):
        # Report one physical disconnect using the same rules as a batch.
        return self.cut_wires([color], round_id)

    def cut_wires(self, colors, round_id=None):
        # Process all new disconnects from ONE accepted input sample.
        #
        # Validate the entire batch before changing any wire. Repeated IDs and
        # already-recorded cuts cannot create additional actions. Two new cuts
        # lose together, so processing a safe one first cannot produce a win.
        error = self._event_error(round_id)
        if error is not None:
            return error
        if not isinstance(colors, list):
            return self._result("invalid", "invalid_input")
        for color in colors:
            if not isinstance(color, str) or color not in self._wires:
                return self._result("invalid", "invalid_input")
        if not colors:
            return self._result("ignored", "no_new_cut")

        # Five colors make this short scan simple; it also removes repeats.
        new_colors = [color for color in COLORS
                      if color in colors and not self._wires[color]._cut]
        if not new_colors:
            return self._result("ignored", "duplicate_cut")
        if len(new_colors) > 1:
            for color in new_colors:
                self._wires[color]._cut = True
                self._wires[color]._unlocked = False
            self._finish("lost")
            return self._result("lost", "multiple_cuts", cut_colors=new_colors)

        wire = self._wires[new_colors[0]]
        was_unlocked = wire._unlocked
        wire._cut = True
        wire._unlocked = False
        if not was_unlocked:
            self._finish("lost")
            return self._result("lost", "early_cut", cut_colors=new_colors)
        if not wire._is_safe:
            self._finish("lost")
            return self._result("lost", "deadly_cut", cut_colors=new_colors)
        if self._phase == "final_choice":
            self._finish("won")
            return self._result("won", cut_colors=new_colors)

        # Permission is not proof of movement. Wait for enter_quadrant().
        self._pending_quadrant = self._quadrant + 1
        self._phase = "awaiting_entry"
        return self._result("advance_allowed", cut_colors=new_colors,
                            advance_to=self._pending_quadrant)

    def _finish(self, outcome):
        # Keep the win/loss result fixed, cancel entry permission and lock all wires.
        self._outcome = outcome
        self._phase = "finished"
        self._pending_quadrant = None
        for wire in self._wires.values():
            wire._unlocked = False

    def fail(self, reason, round_id=None):
        # Accept an external timeout/strike limit without owning its counter.
        error = self._event_error(round_id)
        if error is not None:
            return error
        if reason not in ("timeout", "strike_limit"):
            return self._result("invalid", "invalid_input")
        self._finish("lost")
        return self._result("lost", reason)

    def reset(self):
        # Start a new unarmed round; hardware reconnection happens outside.
        self._round_id += 1
        self._prepare_round()
        return self._result("reset")

    def get_status(self):
        # Return fresh nested public records without exposing the final answer.
        wires = []
        for color in COLORS:
            wire = self._wires[color]
            wires.append({"color": wire._color,
                          "unlocked": wire._unlocked, "cut": wire._cut})
        return {
            "round_id": self._round_id,
            "outcome": self._outcome,
            "phase": self._phase,
            "quadrant": self._quadrant,
            "pending_quadrant": self._pending_quadrant,
            "wires": wires,
        }

    def get_final_choice(self):
        # Show the actual pair and fallible hint only during active Q4.
        #
        # A hint is advice, not a second win rule. Cutting still uses each
        # wire's original safe role. New containers protect this public view.
        if self._outcome != "active" or self._phase != "final_choice":
            return None
        return {
            "colors": [color for color in COLORS if not self._wires[color]._cut],
            "hint_color": self._hint_color,
        }


# ===== Original module: movement.py =====
################################################################################
# Project: Defuse the Bomb (Party Game Edition) — CSC 102, Group 3
# Date last modified: 08-DEC-2026
# Description: Pure direction, position and boundary helpers for the real maze.
# Original movement: Max Daniell, Program/Max.py.
# Integration: Sean Gilbert.
# Style references: Program4.py, Room Adventure and professor examples.
# Screen coordinates use north=-y; there is no separate world/quadrant position.
################################################################################


class Position:
    # Keep the maze's one current location together.

    def __init__(self, x=0, y=0):
        self.x = x
        self.y = y


def direction_to_delta(direction):
    # Translate a normalized cardinal direction into screen-coordinate steps.
    if direction == "W":
        return -1, 0
    if direction == "N":
        return 0, -1
    if direction == "S":
        return 0, 1
    if direction == "E":
        return 1, 0
    raise ValueError("Direction must be W, N, S or E.")


def calculate_new_position(position, direction, distance):
    # Calculate an endpoint without changing the current position.
    if type(distance) is not int or distance < 1:
        raise ValueError("Distance must be a positive integer.")
    dx, dy = direction_to_delta(direction)
    return Position(position.x + dx * distance, position.y + dy * distance)


def in_bounds(position, width, height):
    # A grid's valid indexes start at zero and stop before its size.
    return 0 <= position.x < width and 0 <= position.y < height


# ===== Original module: controls.py =====
################################################################################
# Course: CSC 102 — Defuse the Bomb (Party Game Edition) — Group 3
# Contributors: Max Daniell, Hayden, Josephine Burch, Sean Gilbert
# Date last modified: 08-DEC-2026
# Description: Shared stable input samples and fresh gestures for desktop/Pi.
# Original direction-selection work: Max Daniell, Program/Max.py.
# Integration: Sean Gilbert.
# Reference: Professor Jean Gourd's component-input starter.
################################################################################

from math import isfinite



CONTROL_KEYS = tuple("0123456789*#")
CONTROL_DIRECTIONS = ("W", "N", "S", "E")


def _control_finite_number(value):
    # Very large Python integers can overflow math.isfinite's float conversion.
    if type(value) not in (int, float):
        return False
    try:
        return isfinite(value)
    except OverflowError:
        return False


def validate_raw_sample(raw):
    # Check the whole sample before updating any saved readings.
    if not isinstance(raw, dict) or set(raw) != {"connections", "switches", "keys", "button"}:
        raise ValueError("Device sample needs connections, switches, keys and button.")
    wires = raw["connections"]
    if (not isinstance(wires, dict) or set(wires) != set(COLORS)
            or any(type(value) is not bool for value in wires.values())):
        raise ValueError("Connections need the five canonical colors and boolean readings.")
    switches = raw["switches"]
    if (not isinstance(switches, list) or len(switches) != 4
            or any(type(value) is not bool for value in switches)):
        raise ValueError("Switches need four boolean readings in W/N/S/E order.")
    keys = raw["keys"]
    if (not isinstance(keys, list) or any(type(key) is not str or key not in CONTROL_KEYS for key in keys)
            or len(set(keys)) != len(keys)):
        raise ValueError("Keys must be a list of distinct keypad labels.")
    if type(raw["button"]) is not bool:
        raise ValueError("Button needs a boolean reading.")


class InputNormalizer:
    # Use the same input rules on the desktop and Pi.
    # Wait for all five wires together so simultaneous cuts stay in one batch.
    # Settle the button, switches and keypad separately without pausing the loop.
    # Check the debounce interval on the actual classroom hardware.

    def __init__(self, debounce_seconds=0.03):
        if not _control_finite_number(debounce_seconds) or debounce_seconds < 0:
            raise ValueError("Debounce seconds must be finite and nonnegative.")
        self._debounce = float(debounce_seconds)
        self.reset()

    def reset(self):
        # Clear old presses and require released controls before a new press.
        self._channels = {}
        self._last_time = None
        self._key_ready = False
        self._direction_ready = False
        self._button_ready = False

    def require_neutral(self):
        # Ignore held keys and directions until neutral; keep button handling.
        self._key_ready = False
        self._direction_ready = False

    def require_button_release(self):
        # Ignore a button held before entry permission, even while it settles.
        self._button_ready = False

    def _settle(self, name, value, now):
        channel = self._channels.get(name)
        if channel is None:
            channel = {"candidate": value, "since": now, "stable": None}
            self._channels[name] = channel
        elif channel["candidate"] != value:
            channel["candidate"] = value
            channel["since"] = now
        if now - channel["since"] >= self._debounce:
            channel["stable"] = channel["candidate"]
        return channel["stable"]

    def _is_settled(self, name, now):
        return now - self._channels[name]["since"] >= self._debounce

    def update(self, raw, now, round_id):
        # Keep the supplied game number on accepted readings and new presses.
        validate_raw_sample(raw)
        if type(round_id) is not int or round_id < 1:
            raise ValueError("A captured positive integer round ID is required.")
        if (not _control_finite_number(now)
                or (self._last_time is not None and now < self._last_time)):
            raise ValueError("Input time must be finite and nondecreasing.")
        self._last_time = now

        wire_values = tuple(raw["connections"][color] for color in COLORS)
        switches = tuple(raw["switches"])
        keys = tuple(sorted(raw["keys"]))
        old_button = self._channels.get("button", {}).get("stable")
        stable_wires = self._settle("wires", wire_values, now)
        stable_switches = self._settle("switches", switches, now)
        stable_keys = self._settle("keys", keys, now)
        button = self._settle("button", raw["button"], now)

        # Releasing one of several held controls must not count as a new press.
        # Wait until all keys or switches are released before accepting another.
        if len(keys) > 1:
            self._key_ready = False
        if sum(switches) > 1:
            self._direction_ready = False

        key_pressed = None
        if self._is_settled("keys", now) and stable_keys == () and keys == ():
            self._key_ready = True
        elif (self._is_settled("keys", now) and stable_keys == keys
              and len(keys) == 1 and self._key_ready):
            key_pressed = keys[0]
            self._key_ready = False

        direction = None
        neutral = (False, False, False, False)
        if (self._is_settled("switches", now)
                and stable_switches == neutral and switches == neutral):
            self._direction_ready = True
        elif (self._is_settled("switches", now) and stable_switches == switches
              and sum(switches) == 1 and self._direction_ready):
            direction = CONTROL_DIRECTIONS[switches.index(True)]
            self._direction_ready = False

        pressed = False
        released = old_button is True and button is False
        if (self._is_settled("button", now)
                and button is False and raw["button"] is False):
            self._button_ready = True
        elif (self._is_settled("button", now) and button is True
              and raw["button"] is True and self._button_ready):
            pressed = True
            self._button_ready = False

        return {
            "round_id": round_id,
            # Do not arm with an old all-connected sample during a new bounce.
            "connections": (dict(zip(COLORS, stable_wires))
                            if self._is_settled("wires", now) else None),
            # A keypad commit must not use bits/direction from before a change.
            "switches": (list(stable_switches)
                         if self._is_settled("switches", now) else None),
            "key_pressed": key_pressed,
            "button_pressed": pressed,
            "button_released": released,
            "button_down": button is True,
            "direction": direction,
        }


# ===== Original module: puzzles.py =====
################################################################################
# Project: Defuse the Bomb (Party Game Edition) — CSC 102, Group 3
# Date last modified: 09-DEC-2026
# Description: Real maze, binary and timed memory puzzles.
# Also includes simple text puzzles for automated checks.
# Original real puzzle algorithms: Josephine Burch, Program/Jo.py.
# Movement helpers: Max Daniell, adapted in movement.py.
# Integration: Sean Gilbert.
# Sean Gilbert, 09-DEC-2026: I added two route checkpoints to slow the maze countdown.
# Style references: Program4.py, Room Adventure and professor examples.
# The coordinator owns lifecycle; BombController alone owns wires and outcomes.
################################################################################
# Import-safe game models. Drawing and hardware belong to separate modules.

from random import Random
from time import monotonic



class TestPuzzle:
    # A replaceable puzzle with a simple text answer and copied progress.

    input_kind = "text"

    def __init__(self, quadrant, prompt, answer):
        self.quadrant = quadrant
        self._quadrant = quadrant
        self._prompt = prompt
        self._answer = answer.strip().lower()
        self.reset()

    def start(self):
        # Begin only after the coordinator accepts arm or actual entry.
        self.reset()
        self._started = True

    def submit(self, answer):
        # Return completion; repeats cannot increase a completed puzzle's count.
        if not self._started or self._completed:
            return self._completed
        self._attempts += 1
        self._completed = answer.strip().lower() == self._answer
        return self._completed

    def reset(self):
        # Remove all progress for a new round.
        self._started = False
        self._completed = False
        self._attempts = 0

    def tick(self):
        # Text test puzzles do not change as time passes.
        return self._completed

    def get_status(self):
        # Expose progress and the prompt, never an internal answer field.
        return {
            "quadrant": self._quadrant,
            "label": "TEST puzzle Q" + str(self._quadrant),
            "prompt": self._prompt,
            "started": self._started,
            "completed": self._completed,
            "attempts": self._attempts,
        }


def make_test_puzzles():
    # No Q4 object: the final wire choice already is puzzle four.
    return {
        1: TestPuzzle(1, "What is 2 + 3?", "5"),
        2: TestPuzzle(2, "Type READY.", "ready"),
        3: TestPuzzle(3, "What is 6 - 2?", "4"),
    }


class MazePuzzle:
    # Keep one maze position and check the destination before moving.

    WIDTH = HEIGHT = 21
    WALL, OPEN = 1, 0

    def __init__(self, rng=None):
        self._rng = Random() if rng is None else rng
        self.reset()

    def reset(self):
        self._started = False
        self._completed = False
        self._grid = []
        self._position = Position(1, 1)
        self._checkpoints = {}
        self.pacing_stage = 0
        self._message = ""

    def start(self):
        self.reset()
        self._grid = self._generate_maze()
        self._started = True
        self._message = "Select one direction, enter 1-9, then press #."

    def _generate_maze(self):
        # Use a stack to carve between unvisited odd-numbered cells.
        grid = [[self.WALL] * self.WIDTH for _ in range(self.HEIGHT)]
        grid[1][1] = self.OPEN
        stack = [(1, 1)]
        steps = ((2, 0), (-2, 0), (0, 2), (0, -2))
        while stack:
            x, y = stack[-1]
            options = [(x + dx, y + dy) for dx, dy in steps
                       if 1 <= x + dx < self.WIDTH - 1
                       and 1 <= y + dy < self.HEIGHT - 1
                       and grid[y + dy][x + dx] == self.WALL]
            if not options:
                stack.pop()
                continue
            nx, ny = self._rng.choice(options)
            grid[(y + ny) // 2][(x + nx) // 2] = self.OPEN
            grid[ny][nx] = self.OPEN
            stack.append((nx, ny))
            if (nx, ny) == (self.WIDTH - 2, self.HEIGHT - 2):
                self._mark_checkpoints(stack)
        return grid

    def _mark_checkpoints(self, cells):
        # At the exit, the carving stack is the route from the start.
        # Include the open tile between each pair of cells so every step counts.
        route = [cells[0]]
        for x, y in cells[1:]:
            last_x, last_y = route[-1]
            route.append(((last_x + x) // 2, (last_y + y) // 2))
            route.append((x, y))
        steps = len(route) - 1
        # Round each third up to the first tile that reaches it.
        first = (steps + 2) // 3
        second = (2 * steps + 2) // 3
        self._checkpoints = {route[first]: 1, route[second]: 2}

    def update(self, direction=None, distance=1):
        if not self._started or self._completed:
            return self._completed
        if (type(direction) is not str or direction not in ("N", "S", "E", "W")
                or type(distance) is not int or not 1 <= distance <= 9):
            self._message = "Choose one cardinal direction and a distance from 1 to 9."
            return False

        # Reject an outside destination before checking any walls along the path.
        endpoint = calculate_new_position(self._position, direction, distance)
        if not in_bounds(endpoint, self.WIDTH, self.HEIGHT):
            self._message = "Outside grid: move rejected; position and maze unchanged."
            return False
        dx, dy = direction_to_delta(direction)
        x, y = self._position.x, self._position.y
        stage_after_move = self.pacing_stage
        for _ in range(distance):
            x, y = x + dx, y + dy
            if self._grid[y][x] == self.WALL:
                self.start()
                self._message = "Wall hit: maze regenerated; returned to start."
                return False
            stage_after_move = max(stage_after_move, self._checkpoints.get((x, y), 0))
        # Only a successful move earns the checkpoints it crossed.
        self.pacing_stage = stage_after_move
        self._position = endpoint
        self._completed = (x, y) == (self.WIDTH - 2, self.HEIGHT - 2)
        self._message = "Maze complete." if self._completed else "Move accepted."
        return self._completed

    def is_complete(self):
        return self._completed

    def get_view(self):
        return {"kind": "maze", "grid": [list(row) for row in self._grid],
                "position": [self._position.x, self._position.y],
                "goal": [self.WIDTH - 2, self.HEIGHT - 2], "message": self._message}


class BinaryPuzzle:
    # Convert a random hex value into four bits; leave wire clues to the controller.

    def __init__(self, rng=None):
        self._rng = Random() if rng is None else rng
        self.reset()

    def reset(self):
        self._started = False
        self._completed = False
        self._hex = None
        self._answer = None
        self._switches = [False] * 4
        self._message = ""
        # Share only the displayed hex challenge with BinaryAdapter.
        self.state = {"CurrentHex": None}

    def _new_problem(self):
        value = self._rng.randrange(16)
        self._hex, self._answer = format(value, "X"), format(value, "04b")
        self.state["CurrentHex"] = self._hex

    def start(self):
        self.reset()
        self._new_problem()
        self._started = True
        self._message = "Set the four bits (8, 4, 2, 1), then press #."

    def update(self, switch_states=None):
        if not self._started or self._completed or switch_states is None:
            return self._completed
        if (not isinstance(switch_states, list) or len(switch_states) != 4
                or any(type(bit) is not bool for bit in switch_states)):
            self._message = "Use exactly four boolean switches."
            return False
        self._switches = list(switch_states)
        attempt = "".join("1" if bit else "0" for bit in self._switches)
        if attempt == self._answer:
            self._completed = True
            self._message = "Binary complete."
        else:
            self._new_problem()
            self._message = "Wrong answer. A new hex challenge is ready."
        return self._completed

    def is_complete(self):
        return self._completed

    def get_view(self):
        return {"kind": "binary", "hex": self._hex,
                "switches": list(self._switches), "message": self._message}


class MemoryPuzzle:
    # Run three timed direction rounds using the supplied millisecond clock.

    LENGTHS = (5, 4, 3)
    INTERVALS_MS = (1000, 600, 300)
    FEEDBACK_MS = 2000

    def __init__(self, rng=None, clock_ms=None):
        self._rng = Random() if rng is None else rng
        self._clock_ms = (lambda: int(monotonic() * 1000)) if clock_ms is None else clock_ms
        if not callable(self._clock_ms):
            raise ValueError("clock_ms must be callable.")
        self.reset()

    def reset(self):
        self._started = False
        self._completed = False
        self._round = 0
        self._sequence = []
        self._entered = []
        self._index = 0
        self._flash_on = False
        self._phase = "unstarted"
        self._next_flash = 0
        self._feedback_until = 0
        self._advance_round = False
        self._message = ""

    def start(self):
        self.reset()
        self._started = True
        self._begin_sequence(self._clock_ms())

    def _begin_sequence(self, now):
        self._sequence = [self._rng.choice("NSWE")
                          for _ in range(self.LENGTHS[self._round])]
        self._entered = []
        self._index = 0
        self._flash_on = True
        self._phase = "showing"
        self._next_flash = now + self.INTERVALS_MS[self._round]
        self._message = ""

    def _advance_display(self, now):
        # Advance every elapsed interval, including blanks, without needing input.
        interval = self.INTERVALS_MS[self._round]
        while self._phase == "showing" and now >= self._next_flash:
            self._next_flash += interval
            self._flash_on = not self._flash_on
            if self._flash_on:
                self._index += 1
                if self._index == len(self._sequence):
                    self._phase = "recall"
                    self._flash_on = False

    def update(self, value=None):
        # Stop completed rounds before reading another sequence index.
        if not self._started or self._completed:
            return self._completed
        now = self._clock_ms()
        if self._phase == "feedback":
            if now >= self._feedback_until:
                if self._advance_round:
                    self._round += 1
                self._advance_round = False
                # Start the first full flash after the feedback message ends.
                self._begin_sequence(now)
            return False
        if self._phase == "showing":
            self._advance_display(now)
            return False  # Discard input that arrived during presentation.
        if type(value) is not str or value not in ("N", "S", "E", "W"):
            return False

        self._entered.append(value)
        if value != self._sequence[len(self._entered) - 1]:
            self._message = "WRONG! Try this round again."
            self._advance_round = False
        elif len(self._entered) == len(self._sequence):
            if self._round == 2:
                self._completed = True
                self._phase = "complete"
                self._message = "MODULE COMPLETE"
                return True
            self._message = "CORRECT! Next round faster."
            self._advance_round = True
        else:
            return False
        self._phase = "feedback"
        self._feedback_until = now + self.FEEDBACK_MS
        return False

    def is_complete(self):
        return self._completed

    def get_view(self):
        shown = None
        if self._phase == "showing" and self._flash_on:
            shown = self._sequence[self._index]
        return {"kind": "memory", "round": self._round + 1,
                "shown_direction": shown, "entered": list(self._entered),
                "message": self._message, "accepting": self._phase == "recall"}


# ===== Original module: puzzle_adapters.py =====
# CSC 102 — Defuse the Bomb (Party Game Edition) — Group 3
# Contributors: Max Daniell, Hayden, Josephine Burch, Sean Gilbert
# Integration: Sean Gilbert. Date last modified: 09-DEC-2026.
# Description: Guard puzzle lifecycle/results and cache public rendering data.
# References: Josephine Burch, Program/Jo.py puzzle interfaces.
# Check puzzle calls and copy their public data before displaying it.
#
# Use the local models from puzzles.py. Keep the original Jo.py separate
# because it opens its own window and starts a loop when imported.

from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from inspect import getattr_static
from io import StringIO



class PuzzleAdapterError(Exception):
    # Report a puzzle failure without treating it as a completed puzzle.
    pass


def parse_answer(kind, answer):
    # Check and convert the answer without calling a puzzle or changing its state.
    if not isinstance(answer, str):
        raise ValueError("Puzzle answers must be text.")
    if kind == "text":
        return answer
    text = answer.strip().upper()
    if kind == "maze":
        parts = text.split()
        if not 1 <= len(parts) <= 2 or parts[0] not in ("N", "S", "E", "W"):
            raise ValueError("Maze input: N, S, E or W, optionally a positive distance.")
        try:
            distance = 1 if len(parts) == 1 else int(parts[1])
        except ValueError:
            raise ValueError("Maze distance must be a positive integer.") from None
        if distance < 1:
            raise ValueError("Maze distance must be a positive integer.")
        return parts[0], distance
    if kind == "binary":
        if len(text) != 4 or any(bit not in "01" for bit in text):
            raise ValueError("Binary input must contain exactly four bits, such as 1010.")
        return [bit == "1" for bit in text]
    if kind == "memory":
        if text not in ("N", "S", "E", "W"):
            raise ValueError("Memory input must be one cardinal direction: N, S, E or W.")
        return text
    raise ValueError("Unsupported local puzzle input kind.")


class _PuzzleAdapter:
    # Start, reset and call puzzles through the same checks.

    def __init__(self, puzzle):
        methods = ("start", "reset", "is_complete", self.action_method)
        if any(not callable(getattr(puzzle, name, None)) for name in methods):
            raise ValueError(self.input_kind + " puzzle needs callable " + ", ".join(methods))
        self._puzzle = puzzle
        self._clear()

    def _clear(self):
        self._started = False
        self._completed = False
        self._attempts = 0
        self._error = None
        self._prompt = self.prompt
        self._view = None

    def _fail(self, method, error_type):
        self._started = False
        self._completed = False
        self._view = None
        # Error text or printed output could reveal a wire clue or an answer.
        self._error = "{} adapter {} failed ({}); reset required.".format(
            self.input_kind, method, error_type)
        raise PuzzleAdapterError(self._error)

    def _call(self, method, *args):
        try:
            # Keep printed clues out of the display; only the controller
            # chooses the wires. This also applies to older puzzle objects.
            with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
                return getattr(self._puzzle, method)(*args)
        except Exception as error:
            self._fail(method, type(error).__name__)

    def _check_error(self):
        if self._error is not None:
            raise PuzzleAdapterError(self._error)

    def _refresh_prompt(self):
        # Leave the prompt unchanged unless BinaryAdapter supplies the hex value.
        pass

    def _refresh_view(self):
        # Save only the allowed display fields while checking for errors.
        # Older puzzle objects may have no view. If a view exists but fails
        # when read, report the failure instead of treating it as missing.
        try:
            with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
                try:
                    method = self._puzzle.get_view
                except AttributeError:
                    missing = object()
                    if getattr_static(self._puzzle, "get_view", missing) is not missing:
                        raise
                    self._view = None
                    return
                if not callable(method):
                    raise TypeError("Public view must be callable")
                view = method()
                fields = {
                    "maze": {"kind", "grid", "position", "goal", "message"},
                    "binary": {"kind", "hex", "switches", "message"},
                    "memory": {"kind", "round", "shown_direction", "entered",
                               "message", "accepting"},
                }
                if (type(view) is not dict or set(view) != fields[self.input_kind]
                        or view["kind"] != self.input_kind
                        or not all(self._plain_view_value(value) for value in view.values())):
                    raise ValueError("Unexpected public view shape")
                self._view = deepcopy(view)
        except Exception as error:
            self._fail("public_view", type(error).__name__)

    def _plain_view_value(self, value):
        # Allow plain values and lists so reading status cannot run object methods.
        if value is None or type(value) in (str, int, bool):
            return True
        if type(value) is list:
            return all(self._plain_view_value(item) for item in value)
        return False

    def get_view(self):
        # Read the cached view; never execute a puzzle during rendering.
        return deepcopy(self._view)

    def start(self):
        # Reset position as well as generic progress before accepted entry.
        self._check_error()
        self._clear()
        self._call("reset")
        self._call("start")
        self._refresh_prompt()
        self._refresh_view()
        self._started = True

    def reset(self):
        # Clear local flags even if the underlying reset fails; retry explicitly.
        self._clear()
        self._call("reset")
        self._refresh_prompt()
        self._refresh_view()

    def _act(self, *args):
        self._check_error()
        if not self._started or self._completed:
            return self._completed
        result = self._call(self.action_method, *args)
        if type(result) is not bool:
            self._fail(self.action_method, "non_boolean_result")
        completed = self._call("is_complete")
        if type(completed) is not bool:
            self._fail("is_complete", "non_boolean_result")
        self._completed = result or completed
        self._refresh_prompt()
        self._refresh_view()
        return self._completed

    def submit(self, answer):
        # Convert one text event; completed puzzles never receive more input.
        self._check_error()
        if not self._started or self._completed:
            return self._completed
        converted = parse_answer(self.input_kind, answer)
        self._attempts += 1
        if self.input_kind == "maze":
            return self._act(*converted)
        return self._act(converted)

    def tick(self):
        # Maze/binary have no time update; completion remains latched locally.
        self._check_error()
        return self._completed

    def get_status(self):
        # Return saved status without calling the puzzle or exposing its other fields.
        return {"quadrant": self.quadrant, "label": self.label,
                "prompt": self._prompt, "started": self._started,
                "completed": self._completed, "attempts": self._attempts,
                "error": self._error}


class MazeAdapter(_PuzzleAdapter):
    quadrant = 1
    input_kind = "maze"
    action_method = "move_player"
    label = "Maze adapter Q1"
    prompt = "Use N, S, E or W, optionally a positive distance (for example E 2)."

    def __init__(self, puzzle):
        # Older mazes inherit a generic update but move through move_player.
        # Prefer that explicit legacy method; current mazes use update only.
        # Select once, before gameplay, and never retry another method on error.
        self.action_method = ("move_player"
                              if callable(getattr(puzzle, "move_player", None))
                              else "update")
        super().__init__(puzzle)

    def get_pacing_stage(self):
        # Earlier maze modules play at normal speed.
        if isinstance(self._puzzle, MazePuzzle):
            return self._puzzle.pacing_stage
        return 0


class BinaryAdapter(_PuzzleAdapter):
    quadrant = 2
    input_kind = "binary"
    action_method = "update"
    label = "Binary adapter Q2"
    prompt = "Enter four bits in left-to-right order (for example 1010)."

    def _refresh_prompt(self):
        # The challenge may be public, but correct_binary/WireClue are not.
        try:
            with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
                try:
                    state = self._puzzle.state
                except AttributeError:
                    # A missing optional field is fine. A broken declared
                    # getter is a failure; check without running it a second time.
                    missing = object()
                    if getattr_static(self._puzzle, "state", missing) is not missing:
                        raise
                    state = None
                value = state.get("CurrentHex") if isinstance(state, dict) else None
        except Exception as error:
            self._fail("public_challenge", type(error).__name__)
        self._prompt = self.prompt
        if type(value) is str and len(value) == 1 and value.upper() in "0123456789ABCDEF":
            self._prompt = "Hex {}: enter four bits in left-to-right order.".format(value.upper())


class MemoryAdapter(_PuzzleAdapter):
    quadrant = 3
    input_kind = "memory"
    action_method = "update"
    label = "Memory adapter Q3"
    prompt = "Submit N, S, E or W. Empty coordinator updates supply time ticks."

    def tick(self):
        # Advance timed presentation before any direction in this update.
        return self._act(None)


# ===== Original module: coordinator.py =====
# Course: CSC 102 — Defuse the Bomb (Party Game Edition) — Group 3
# Team: Max Daniell, Hayden, Josephine Burch, Sean Gilbert
# Integration: Sean Gilbert
# Date last modified: 09-DEC-2026
# Maze timer: Sean Gilbert, 09-DEC-2026.
# Description: Processes puzzle, wire and timer events in a fixed order.
# References: Hayden — quadrant lifecycle; Sean Gilbert — bomb controller.
# Each update carries the round number captured with its input sample.
# BombController owns permissions and outcomes; this module owns sequencing.

from copy import deepcopy
from math import isfinite
from time import monotonic



# Game seconds used per real second before and after the two maze checkpoints.
MAZE_TIMER_RATES = (1.0, 0.90, 0.85)


class GameCoordinator:
    # Connect local puzzles, connection snapshots and time to one bomb instance.

    def __init__(self, duration=300, clock=None, rng=None, puzzles=None,
                 hint_rng=None):
        if type(duration) not in (int, float):
            raise ValueError("Duration must be a positive finite number of seconds.")
        try:
            seconds = float(duration)
        except OverflowError:
            raise ValueError("Duration is too large to represent in seconds.") from None
        if not isfinite(seconds) or seconds <= 0:
            raise ValueError("Duration must be a positive finite number of seconds.")
        if clock is not None and not callable(clock):
            raise ValueError("Clock must be a callable monotonic time source.")
        self._duration = seconds
        self._clock = monotonic if clock is None else clock
        self._puzzles = self._configure_puzzles(puzzles)
        self._bomb = BombController(rng, hint_rng)
        self._connections = None
        self._reset_timer()

    def _configure_puzzles(self, puzzles):
        # Use the three supported adapters, or text puzzles for tests.
        if puzzles is None:
            return make_test_puzzles()
        if (not isinstance(puzzles, dict) or set(puzzles) != {1, 2, 3}
                or any(type(key) is not int for key in puzzles)):
            raise ValueError("Puzzles must be a dictionary with exactly integer keys 1, 2, 3.")
        supported = (TestPuzzle, MazeAdapter, BinaryAdapter, MemoryAdapter)
        methods = ("start", "submit", "tick", "reset", "get_status")
        for quadrant, puzzle in puzzles.items():
            if (type(puzzle) not in supported or type(puzzle.quadrant) is not int
                    or puzzle.quadrant != quadrant
                    or any(not callable(getattr(puzzle, name, None)) for name in methods)):
                raise ValueError("Supply the supported local puzzle matching Q" + str(quadrant))
        return dict(puzzles)

    def capture(self, connections=None, entry=None, puzzle=None, failure=None):
        # Capture a NEW event now; old events must keep their original token.
        #
        # Copying inputs prevents a caller's later map edit from changing
        # what this particular input sample originally reported.
        return {
            "round_id": self._bomb.get_status()["round_id"],
            "connections": deepcopy(connections),
            "entry": entry,
            "puzzle": deepcopy(puzzle),
            "failure": failure,
        }

    def _read_clock(self):
        # Injected clocks, like time.monotonic, must return finite numbers.
        now = self._clock()
        if type(now) not in (int, float) or not isfinite(now):
            raise ValueError("Clock must return finite monotonic numeric times.")
        return now

    def _reset_timer(self):
        self._rate_started_at = None
        self._seconds_at_rate_start = self._duration
        self._timer_rate = MAZE_TIMER_RATES[0]
        self._stopped_remaining = None

    def _remaining(self, now=None):
        if self._rate_started_at is None:
            return self._duration
        if self._stopped_remaining is not None:
            return self._stopped_remaining
        if now is None:
            now = self._read_clock()
        # At the deadline, floating-point rounding must not leave one second lit.
        deadline = self._rate_started_at + self._seconds_at_rate_start / self._timer_rate
        if now >= deadline:
            return 0.0
        elapsed = now - self._rate_started_at
        seconds_left = self._seconds_at_rate_start - elapsed * self._timer_rate
        if seconds_left > 0:
            return seconds_left
        # Just before the deadline, subtraction can round to zero.
        # Use the small interval still left on the clock for that last reading.
        return (deadline - now) * self._timer_rate

    def _set_timer_rate(self, rate, now):
        if rate != self._timer_rate:
            # Save the time left at the old speed. Only future seconds use the new one.
            self._seconds_at_rate_start = self._remaining(now)
            self._rate_started_at = now
            self._timer_rate = rate

    def get_status(self):
        # Read a fresh public snapshot; time reading alone cannot declare loss.
        #
        # A valid update checks for timeout; reading the clock alone does not end play.
        bomb = self._bomb.get_status()
        active = bomb["outcome"] == "active"
        quadrant = bomb["quadrant"]
        return {
            "bomb": bomb,
            "final_choice": self._bomb.get_final_choice(),
            "connections": (None if self._connections is None
                            else dict(self._connections)),
            "timer": {
                "duration": self._duration,
                "started": self._rate_started_at is not None,
                "running": active and self._rate_started_at is not None,
                "remaining": self._remaining(),
            },
            "active_puzzle": quadrant if active and quadrant <= 3 else None,
            "puzzles": [self._puzzles[q].get_status() for q in (1, 2, 3)],
        }

    def _reply(self, event="updated", reason=None, bomb_events=None, messages=None):
        # No result is cached or replayed as a new permission/conclusion.
        return {
            "event": event,
            "reason": reason,
            "bomb_events": [] if bomb_events is None else bomb_events,
            "messages": [] if messages is None else messages,
            "status": self.get_status(),
        }

    def get_puzzle_view(self):
        # Expose only the current active puzzle's cached rendering data.
        state = self._bomb.get_status()
        if state["outcome"] != "active" or state["quadrant"] > 3:
            return None
        puzzle = self._puzzles[state["quadrant"]]
        if type(puzzle) is TestPuzzle:
            return None
        return puzzle.get_view()

    def _validate(self, event):
        # Check every input field before updating the saved wire readings.
        #
        # An input with valid fields can still arrive at the wrong stage.
        # Handle that later; invalid fields reject this entire update.
        allowed = {"round_id", "connections", "entry", "puzzle", "failure", "reset"}
        if set(event) - allowed:
            return "Unknown event field; use the documented event keys."
        if "reset" in event and type(event["reset"]) is not bool:
            return "Reset must be True or False."
        token = event.get("round_id")
        if type(token) is not int or token < 1:
            return "Supply the positive integer round_id captured with this event."
        connections = event.get("connections")
        if connections is not None:
            if (not isinstance(connections, dict)
                    or set(connections) != set(COLORS)
                    or any(type(value) is not bool for value in connections.values())):
                return "Connections must contain exactly five color keys with boolean readings."
        entry = event.get("entry")
        if entry is not None and (type(entry) is not int or not 1 <= entry <= 4):
            return "Entry must be a quadrant integer from 1 to 4."
        puzzle = event.get("puzzle")
        if puzzle is not None:
            if not isinstance(puzzle, dict) or set(puzzle) != {"quadrant", "answer"}:
                return "Puzzle input must contain exactly quadrant and answer."
            q = puzzle["quadrant"]
            if type(q) is not int or not 1 <= q <= 3 or not isinstance(puzzle["answer"], str):
                return "Puzzle input needs quadrant 1–3 and a text answer."
            try:
                # Parse the answer without reading puzzle state or invoking callbacks.
                parse_answer(self._puzzles[q].input_kind, puzzle["answer"])
            except ValueError as error:
                return str(error)
        failure = event.get("failure")
        if failure is not None and failure not in ("timeout", "strike_limit"):
            return "Explicit failure must be timeout or strike_limit."
        return None

    def _record(self, result, results, now):
        # Use the bomb's outcome and freeze the timer when it ends play.
        results.append(result)
        terminal = result["outcome"] in ("won", "lost")
        if terminal:
            self._stopped_remaining = self._remaining(now)
        return terminal

    def _reset(self):
        # Reset the bomb, every puzzle and the connection baseline, then stop this update.
        result = self._bomb.reset()
        errors = []
        for puzzle in self._puzzles.values():
            try:
                puzzle.reset()
            except PuzzleAdapterError as error:
                # Attempt every reset even if one owned object needs repair.
                errors.append(str(error))
        self._connections = None
        self._reset_timer()
        if errors:
            return self._reply("adapter_fault", "puzzle_failure", [result], errors)
        return self._reply("reset", bomb_events=[result], messages=[
            "New unarmed round. Supply a fresh all-connected snapshot to begin."])

    def update(self, event):
        # Apply reset, loss, complete wire batch, entry, then puzzle input.
        #
        # The reset command is trusted and deliberately wins over other contents.
        # Check every other update before changing the game state.
        if not isinstance(event, dict):
            return self._reply("adapter_fault", "invalid_input",
                               messages=["An event must be a dictionary."])
        if event.get("reset") is True:
            return self._reset()
        problem = self._validate(event)
        if problem is not None:
            return self._reply("adapter_fault", "invalid_input", messages=[problem])

        token = event["round_id"]
        state = self._bomb.get_status()
        if token != state["round_id"]:
            return self._reply("ignored", "stale_round", messages=[
                "Discard the stale event; never replace its captured round number."])
        if state["outcome"] in ("won", "lost"):
            return self._reply("ignored", "game_over", messages=[
                "The game has ended. Reset before starting another round."])

        now = self._read_clock()
        results = []
        messages = []
        # An expired timer wins a race with a final cut from this update.
        if state["outcome"] == "active" and self._remaining(now) <= 0:
            self._record(self._bomb.fail("timeout", token), results, now)
            return self._reply(bomb_events=results, messages=["Countdown expired."])
        failure = event.get("failure")
        if failure is not None:
            if self._record(self._bomb.fail(failure, token), results, now):
                return self._reply(bomb_events=results, messages=["External failure ended play."])

        snapshot = event.get("connections")
        if snapshot is not None:
            if self._bomb.get_status()["outcome"] == "unarmed":
                errors = [p.get_status().get("error") for p in self._puzzles.values()]
                errors = [error for error in errors if error is not None]
                if errors:
                    return self._reply("adapter_fault", "puzzle_failure", results, errors)
                result = self._bomb.arm(snapshot, token)
                self._connections = dict(snapshot)
                self._record(result, results, now)
                if result["event"] == "ready":
                    self._rate_started_at = now
                    try:
                        self._puzzles[1].start()
                    except PuzzleAdapterError as error:
                        return self._reply("adapter_fault", "puzzle_failure", results, [str(error)])
                    messages.append("Armed. " + self._puzzles[1].get_status()["label"] + " started.")
                else:
                    messages.append("Connect all five wires before arming.")
            else:
                # One accepted snapshot becomes ONE disconnect batch.
                # Reconnects update readings, never the bomb's recorded cuts.
                disconnected = [color for color in COLORS
                                if self._connections[color] and not snapshot[color]]
                self._connections = dict(snapshot)
                if disconnected:
                    result = self._bomb.cut_wires(disconnected, token)
                    if self._record(result, results, now):
                        return self._reply(bomb_events=results, messages=["Wire choice ended play."])
                    if result["event"] == "advance_allowed":
                        messages.append("Permission granted; acknowledge actual entry separately.")

        if self._bomb.get_status()["outcome"] == "unarmed":
            messages.append("Unarmed: entry and puzzle input have no effect.")
            return self._reply(bomb_events=results, messages=messages)

        entry = event.get("entry")
        if entry is not None:
            result = self._bomb.enter_quadrant(entry, token)
            self._record(result, results, now)
            if result["event"] == "entered":
                if entry <= 3:
                    try:
                        self._puzzles[entry].start()
                    except PuzzleAdapterError as error:
                        return self._reply("adapter_fault", "puzzle_failure", results, [str(error)])
                    messages.append(self._puzzles[entry].get_status()["label"] + " started.")
                else:
                    messages.append("Q4: choose one remaining wire. There is no extra puzzle.")
            elif result["event"] == "invalid":
                messages.append("Entry rejected: there is no matching movement permission.")
                return self._reply(bomb_events=results, messages=messages)

        # Tick only after higher-priority actions, including accepted entry.
        # If the tick solves the puzzle, do not deliver this update's answer.
        state = self._bomb.get_status()
        q = state["quadrant"]
        if q <= 3:
            progress = self._puzzles[q].get_status()
            if progress.get("error") is not None:
                return self._reply("adapter_fault", "puzzle_failure", results, [progress["error"]])
            if progress["started"] and not progress["completed"] and state["phase"] == "awaiting_puzzle":
                try:
                    solved = self._puzzles[q].tick()
                except PuzzleAdapterError as error:
                    return self._reply("adapter_fault", "puzzle_failure", results, [str(error)])
                if solved:
                    self._record(self._bomb.unlock_next_wire(q, token), results, now)
                    messages.append("Puzzle completed on its tick; progression wire unlocked.")
                    return self._reply(bomb_events=results, messages=messages)

        puzzle_input = event.get("puzzle")
        if puzzle_input is not None:
            state = self._bomb.get_status()
            q = puzzle_input["quadrant"]
            progress = self._puzzles[q].get_status()
            if q != state["quadrant"] or not progress["started"]:
                messages.append("Puzzle input ignored: this is not the current started puzzle.")
            elif progress["completed"]:
                # A completed puzzle stays complete and does not count input twice.
                self._record(self._bomb.unlock_next_wire(q, token), results, now)
                messages.append("Puzzle was already completed.")
            elif state["phase"] != "awaiting_puzzle":
                messages.append("Puzzle input ignored in this phase.")
            else:
                try:
                    solved = self._puzzles[q].submit(puzzle_input["answer"])
                except PuzzleAdapterError as error:
                    return self._reply("adapter_fault", "puzzle_failure", results, [str(error)])
                if q == 1 and isinstance(self._puzzles[1], MazeAdapter):
                    stage = 0 if solved else self._puzzles[1].get_pacing_stage()
                    self._set_timer_rate(MAZE_TIMER_RATES[stage], now)
                if solved:
                    self._record(self._bomb.unlock_next_wire(q, token), results, now)
                    messages.append("Puzzle solved; its progression wire is unlocked.")
                else:
                    messages.append("Puzzle remains incomplete. No strike is added.")
        return self._reply(bomb_events=results, messages=messages)


class QuadrantManager:
    # Show quadrant progress from accepted game state.
    #
    # The coordinator starts and resets puzzles. This view cannot start another
    # puzzle, accept a rejected entry, replace a game number or declare a win.

    def requested_entry(self, bomb_status):
        if (bomb_status["outcome"] == "active"
                and bomb_status["phase"] == "awaiting_entry"):
            return bomb_status["pending_quadrant"]
        return None

    def get_view(self, coordinator_status):
        bomb = coordinator_status["bomb"]
        return {"current": bomb["quadrant"],
                "pending": bomb["pending_quadrant"],
                "completed": [p["quadrant"] for p in coordinator_status["puzzles"]
                              if p["completed"]]}


# ===== Original module: devices.py =====
################################################################################
# Course: CSC 102 — Defuse the Bomb (Party Game Edition) — Group 3
# Contributors: Max Daniell, Hayden, Josephine Burch, Sean Gilbert
# Date last modified: 08-DEC-2026
# Description: Read controls and update outputs in desktop and Pi modes.
# References: Jean Gourd's bomb_configs.py component setup; Max Daniell's input
# selection in Program/Max.py.
# Integration: Sean Gilbert.
# Check the physical wire mapping, polarity and debounce on the classroom Pi.
################################################################################

from copy import deepcopy
from math import ceil



DEVICE_RGB_COLORS = {
    "off": (False, False, False), "red": (True, False, False),
    "green": (False, True, False), "blue": (False, False, True),
    "yellow": (True, True, False), "cyan": (False, True, True),
    "magenta": (True, False, True), "white": (True, True, True),
}
PI_KEYPAD_ROWS = (5, 6, 13, 19)
PI_KEYPAD_COLS = (10, 9, 11)
PI_KEYPAD_LABELS = ((1, 2, 3), (4, 5, 6), (7, 8, 9), ("*", 0, "#"))
PI_TOGGLE_PINS = (12, 16, 20, 21)
PI_BUTTON_PIN = 4
PI_RGB_PINS = (17, 27, 22)
PI_RESERVED_PINS = set(PI_KEYPAD_ROWS + PI_KEYPAD_COLS + PI_TOGGLE_PINS + PI_RGB_PINS + (PI_BUTTON_PIN, 2, 3))


class DeviceError(Exception):
    # Report device failures so the game stops and asks for a clean restart.
    pass


def _device_validate_outputs(values):
    if not isinstance(values, dict) or set(values) != {"rgb", "remaining", "outcome"}:
        raise ValueError("Outputs need rgb, remaining and outcome.")
    if type(values["rgb"]) is not str or values["rgb"] not in DEVICE_RGB_COLORS:
        raise ValueError("Unknown RGB output color.")
    remaining = values["remaining"]
    if (not _control_finite_number(remaining)
            or remaining < 0 or remaining > 5999):
        raise ValueError("Remaining seconds must be finite and fit a 99:59 display.")
    if values["outcome"] not in ("unarmed", "active", "won", "lost", "fault", "closed"):
        raise ValueError("Unknown device outcome.")


class DesktopDevice:
    # Store held controls from the window; InputNormalizer detects new presses.

    def __init__(self):
        self._connections = {color: True for color in COLORS}
        self._switches = [False] * 4
        self._keys = []
        self._button = False
        self._outputs = {"rgb": "off", "remaining": 300, "outcome": "unarmed"}
        self._closed = False

    def _check_open(self):
        if self._closed:
            raise DeviceError("Simulation is closed; launch a new session.")

    def set_switch(self, index, active):
        self._check_open()
        if type(index) is not int or not 0 <= index < 4 or type(active) is not bool:
            raise ValueError("Supply a switch index 0–3 and a boolean level.")
        self._switches[index] = active

    def set_wire(self, color, connected):
        self._check_open()
        if type(color) is not str or color not in COLORS or type(connected) is not bool:
            raise ValueError("Supply a canonical wire color and a boolean level.")
        self._connections[color] = connected

    def press_key(self, key):
        self._check_open()
        if type(key) is not str or key not in CONTROL_KEYS:
            raise ValueError("Unknown keypad key.")
        if key not in self._keys:
            self._keys.append(key)

    def release_key(self, key):
        self._check_open()
        if type(key) is not str or key not in CONTROL_KEYS:
            raise ValueError("Unknown keypad key.")
        if key in self._keys:
            self._keys.remove(key)

    def set_button(self, pressed):
        self._check_open()
        if type(pressed) is not bool:
            raise ValueError("Button level must be boolean.")
        self._button = pressed

    def read(self):
        self._check_open()
        return {"connections": dict(self._connections), "switches": list(self._switches),
                "keys": sorted(self._keys), "button": self._button}

    def write_outputs(self, values):
        self._check_open()
        _device_validate_outputs(values)
        self._outputs = dict(values)

    def get_outputs(self):
        return dict(self._outputs)

    def close(self):
        # Clear held keys/button and turn outputs off. Repeated closes are safe.
        self._closed = True
        self._keys = []
        self._button = False
        self._outputs = {"rgb": "off", "remaining": 0, "outcome": "closed"}


def validate_pi_config(config):
    # Check the pin mapping and polarity before opening any GPIO pins.
    required = {"wire_pins", "wire_connected_high", "switch_active_high",
                "button_active_high", "rgb_active_low"}
    if not isinstance(config, dict) or set(config) != required:
        raise ValueError("Pi config needs wire_pins and all four polarity settings.")
    wires = config["wire_pins"]
    if not isinstance(wires, dict) or set(wires) != set(COLORS):
        raise ValueError("Configure a physical GPIO pin for each of the five colors.")
    numbers = list(wires.values())
    if (any(type(number) is not int or not 0 <= number <= 27 for number in numbers)
            or len(set(numbers)) != 5 or any(number in PI_RESERVED_PINS for number in numbers)):
        raise ValueError("Wire GPIO pins must be distinct and not used by the fixed controls/I2C.")
    if any(type(config[name]) is not bool for name in required - {"wire_pins"}):
        raise ValueError("All Pi polarity settings must be literal booleans.")
    return deepcopy(config)


class _PiHardware:
    # Load Pi libraries only when opening a Pi device.

    def __init__(self):
        import board
        from digitalio import DigitalInOut, Direction, Pull
        from adafruit_matrixkeypad import Matrix_Keypad
        from adafruit_ht16k33.segments import Seg7x4
        self._board = board
        self._pin_class = DigitalInOut
        self._keypad_class = Matrix_Keypad
        self._display_class = Seg7x4
        self.INPUT, self.OUTPUT = Direction.INPUT, Direction.OUTPUT
        self.PULL_UP, self.PULL_DOWN = Pull.UP, Pull.DOWN

    def make_pin(self, number):
        return self._pin_class(getattr(self._board, "D" + str(number)))

    def make_i2c(self):
        return self._board.I2C()

    def make_keypad(self, rows, columns, labels):
        return self._keypad_class(rows, columns, labels)

    def make_display(self, i2c):
        return self._display_class(i2c)


class PiDevice:
    # Close all opened devices if setup, a read or an output update fails.
    # A test factory can supply the four make_* methods and mode/pull constants.
    # This checks cleanup calls without claiming the real wiring works.

    def __init__(self, config, hardware=None):
        self._config = validate_pi_config(config)
        self._resources = []
        self._wires = {}
        self._switches = []
        self._rgb = []
        self._button = None
        self._display = None
        self._closed = False
        self._fault = None
        try:
            self._hardware = _PiHardware() if hardware is None else hardware
            for color in COLORS:
                self._wires[color] = self._input_pin(self._config["wire_pins"][color],
                                                     self._config["wire_connected_high"])
            self._switches = [self._input_pin(number, self._config["switch_active_high"])
                              for number in PI_TOGGLE_PINS]
            self._button = self._input_pin(PI_BUTTON_PIN, self._config["button_active_high"])
            for number in PI_RGB_PINS:
                pin = self._own(self._hardware.make_pin(number))
                self._rgb.append(pin)
                pin.direction = self._hardware.OUTPUT
                pin.value = self._config["rgb_active_low"]  # True is off with active-low RGB.
            rows = [self._own(self._hardware.make_pin(number)) for number in PI_KEYPAD_ROWS]
            columns = [self._own(self._hardware.make_pin(number)) for number in PI_KEYPAD_COLS]
            self._keypad = self._own(self._hardware.make_keypad(rows, columns, PI_KEYPAD_LABELS))
            i2c = self._own(self._hardware.make_i2c())
            self._display = self._own(self._hardware.make_display(i2c))
            self._display.brightness = 0.5
            self._display.fill(0)
        except Exception:
            self._fail("Pi setup failed; check dependencies/configuration and reconnect before relaunch.")

    def _own(self, resource):
        # Track each opened device so later setup failures still close it.
        self._resources.append(resource)
        return resource

    def _input_pin(self, number, active_high):
        pin = self._own(self._hardware.make_pin(number))
        pin.direction = self._hardware.INPUT
        pin.pull = self._hardware.PULL_DOWN if active_high else self._hardware.PULL_UP
        return pin

    def _check_open(self):
        if self._closed:
            raise DeviceError(self._fault or "Pi device is closed; relaunch after reconnecting.")

    def _fail(self, message):
        self._fault = message
        self._cleanup()
        raise DeviceError(message) from None

    @staticmethod
    def _level(pin):
        level = pin.value
        if type(level) is not bool:
            raise ValueError("Invalid GPIO level.")
        return level

    def _read_levels(self):
        return ({color: self._level(pin) for color, pin in self._wires.items()},
                [self._level(pin) for pin in self._switches], self._level(self._button))

    def read(self):
        self._check_open()
        try:
            wires, switches, button = self._read_levels()
            keys = self._keypad.pressed_keys
            if not isinstance(keys, (list, tuple)):
                raise ValueError("Invalid keypad read.")
            converted = []
            for key in keys:
                if type(key) is int and 0 <= key <= 9:
                    key = str(key)
                if type(key) is not str or key not in CONTROL_KEYS or key in converted:
                    raise ValueError("Invalid keypad value.")
                converted.append(key)
            return {
                "connections": {color: level == self._config["wire_connected_high"]
                                for color, level in wires.items()},
                "switches": [level == self._config["switch_active_high"] for level in switches],
                "keys": sorted(converted),
                "button": button == self._config["button_active_high"],
            }
        except Exception:
            self._fail("Pi input read failed; gameplay stopped. Close, check connections and relaunch.")

    def read_diagnostics(self):
        # Return raw pin levels for checking the mapping without starting a game.
        self._check_open()
        try:
            wires, switches, button = self._read_levels()
            return {"wire_levels": {str(self._config["wire_pins"][color]): value
                                    for color, value in wires.items()},
                    "toggle_levels": dict(zip(map(str, PI_TOGGLE_PINS), switches)),
                    "button_level": button, "mapping_verified": False}
        except Exception:
            self._fail("Pi diagnostic read failed; close, check connections and relaunch.")

    def write_outputs(self, values):
        self._check_open()
        try:
            _device_validate_outputs(values)
            for pin, on in zip(self._rgb, DEVICE_RGB_COLORS[values["rgb"]]):
                pin.value = not on if self._config["rgb_active_low"] else on
            seconds = int(ceil(values["remaining"]))
            self._display.print("{:02d}{:02d}".format(seconds // 60, seconds % 60))
            self._display.colon = True
        except Exception:
            self._fail("Pi output failed; gameplay stopped. Close, check the display/LED and relaunch.")

    def _cleanup(self):
        # Try every cleanup step, even if one device fails.
        if self._closed:
            return []
        self._closed = True
        failures = []
        if self._display is not None:
            try:
                self._display.blink_rate = 0
            except Exception:
                failures.append("display")
            try:
                self._display.fill(0)
                self._display.colon = False
            except Exception:
                failures.append("display")
        for pin in self._rgb:
            try:
                pin.value = self._config["rgb_active_low"]
            except Exception:
                failures.append("LED")
        for resource in reversed(self._resources):
            try:
                close = getattr(resource, "deinit", None)
                if callable(close):
                    close()
            except Exception:
                failures.append("resource")
        self._resources = []
        return failures

    def close(self):
        failures = self._cleanup()
        if failures:
            self._fault = "Pi cleanup had errors; disconnect power and check hardware before relaunch."
            raise DeviceError(self._fault)


# ===== Original module: app_runtime.py =====
# CSC 102 — Defuse the Bomb (Party Game Edition) — Group 3
# Contributors: Max Daniell, Hayden, Josephine Burch, Sean Gilbert
# Date last modified: 08-DEC-2026
# Integration: Sean Gilbert.
# Description: Connect stable device inputs, button gates and one game update.
# References: Sean Gilbert — coordinator; Max Daniell — inputs; Hayden — lifecycle.

from copy import deepcopy
from math import isfinite
from time import monotonic



class GameRuntime:
    # Use one update path for both desktop and Pi inputs.

    def __init__(self, clock=monotonic, rng=None, hint_rng=None, puzzle_rng=None,
                 normalizer=None, mode="desktop", calibration=False):
        self._clock = clock
        initial = clock()
        if type(initial) not in (int, float) or not isfinite(initial):
            raise ValueError("Clock must be finite.")
        self._now = float(initial)
        self._normalizer = InputNormalizer() if normalizer is None else normalizer
        self._quadrants = QuadrantManager()
        self._game = GameCoordinator(duration=300, clock=lambda: self._now,
                                     rng=rng, hint_rng=hint_rng, puzzles={
            1: MazeAdapter(MazePuzzle(rng=puzzle_rng)),
            2: BinaryAdapter(BinaryPuzzle(rng=puzzle_rng)),
            3: MemoryAdapter(MemoryPuzzle(rng=puzzle_rng,
                                         clock_ms=lambda: int(self._now * 1000))),
        })
        self.mode = mode
        self.calibration = calibration
        self._closed = False
        self._fault = None
        self._message = ""
        self._keypad = ""
        self._stable_connections = None
        self._terminal_released = False
        self._hold_started = None
        self._controls = {"connections": None, "switches": [False] * 4,
                          "keys": [], "button": False}

    def capture_round_id(self):
        # Save the game number before reading a device; never relabel old input.
        return self._game.get_status()["bomb"]["round_id"]

    def fail_device(self, error):
        # Stop accepting inputs after a device fault instead of continuing play.
        self._fault = "Device/input fault ({}). Check connections/configuration; close and relaunch.".format(
            type(error).__name__)
        self._message = self._fault
        self._keypad = ""
        self._hold_started = None
        return self.get_status()

    def _accept_reply(self, reply):
        if reply["event"] == "adapter_fault":
            self._fault = "Puzzle fault. Close and relaunch after correcting the reported puzzle problem."
            self._message = self._fault
        elif reply["messages"]:
            self._message = reply["messages"][-1]
        for result in reply["bomb_events"]:
            if result["event"] == "lost":
                self._message = "Game ended: " + result["reason"].replace("_", " ") + "."
            elif result["event"] == "won":
                self._message = "Bomb defused by the final safe wire."
        return reply["status"]["bomb"]

    def _puzzle_input(self, frame, state, view):
        # Build one action for the current puzzle; do not queue memory inputs.
        q = state["quadrant"]
        key = frame["key_pressed"]
        if q == 1:
            if key == "*":
                self._keypad = ""
                self._message = "Distance cleared. Select direction, enter 1–9, then #."
            elif key is not None and key.isdigit():
                if key == "0" or self._keypad:
                    self._keypad = ""
                    self._message = "Use one distance digit 1–9. Entry cleared; no move."
                else:
                    self._keypad = key
                    self._message = "Direction is selected at # commit."
            elif key == "#":
                distance = self._keypad
                self._keypad = ""
                switches = frame["switches"]
                if not distance or switches is None or sum(switches) != 1:
                    self._message = "Select exactly one direction and one digit 1–9. No move."
                else:
                    direction = ("W", "N", "S", "E")[switches.index(True)]
                    return {"quadrant": 1, "answer": direction + " " + distance}
        elif q == 2 and key == "#":
            switches = frame["switches"]
            if switches is not None:
                return {"quadrant": 2,
                        "answer": "".join("1" if value else "0" for value in switches)}
            self._message = "Let all four switches settle, release #, then submit again."
        elif q == 3:
            if not view or not view["accepting"]:
                # Ignore presses during flashes or feedback; require neutral again.
                self._normalizer.require_neutral()
            elif frame["direction"] is not None:
                return {"quadrant": 3, "answer": frame["direction"]}
        return None

    def step(self, now, raw, captured_round_id):
        # Validate a complete sample; the coordinator checks timeout before cuts.
        if self._closed or self._fault:
            return self.get_status()
        token = self.capture_round_id()
        if type(captured_round_id) is not int or captured_round_id != token:
            self._message = "Discarded old/invalid sample; its game number was not changed."
            return self.get_status()
        try:
            if type(now) not in (int, float) or not isfinite(now) or now < self._now:
                raise ValueError("Invalid monotonic sample time")
            frame = self._normalizer.update(raw, now, captured_round_id)
        except Exception as error:
            return self.fail_device(error)
        self._now = float(now)
        self._controls = deepcopy(raw)
        self._stable_connections = frame["connections"]
        if self.calibration:
            self._message = "CALIBRATION ONLY — configured mappings are UNVERIFIED. Game cannot arm."
            return self.get_status()

        before = self._game.get_status()["bomb"]
        if before["outcome"] in ("won", "lost"):
            # Cancel the reset hold on any release, even before it settles.
            if not raw["button"] or not frame["button_down"]:
                if not raw["button"] and not frame["button_down"]:
                    self._terminal_released = True
                self._hold_started = None
            elif frame["button_pressed"] and self._terminal_released:
                self._hold_started = self._now
            if (self._hold_started is not None and frame["button_down"]
                    and self._now >= self._hold_started + 2):
                self._accept_reply(self._game.update({"reset": True}))
                self._normalizer.reset()
                self._stable_connections = None
                self._keypad = ""
                self._hold_started = None
                self._terminal_released = False
                if not self._fault:
                    self._message = "Reset. Release controls, reconnect wires, then press to start."
            return self.get_status()

        if before["outcome"] == "unarmed":
            if frame["button_pressed"]:
                if (frame["connections"] is not None
                        and frame["connections"] == raw["connections"]
                        and all(frame["connections"].values())):
                    after = self._accept_reply(self._game.update({
                        "round_id": captured_round_id, "connections": frame["connections"]}))
                    self._normalizer.require_neutral()
                    if after["outcome"] == "active":
                        self._message = "Started: five minutes, no pause. Solve the visible maze."
                else:
                    self._message = "Connect all five wires stably; release, then press to start."
            return self.get_status()

        event = {"round_id": captured_round_id, "connections": frame["connections"]}
        destination = self._quadrants.requested_entry(before)
        if frame["button_pressed"] and destination is not None:
            event["entry"] = destination
        elif before["phase"] == "awaiting_puzzle":
            answer = self._puzzle_input(frame, before, self._game.get_puzzle_view())
            if answer is not None:
                event["puzzle"] = answer
        after = self._accept_reply(self._game.update(event))
        if (before["phase"] != "awaiting_entry" and after["phase"] == "awaiting_entry"
                and raw["button"]):
            # Ignore a press begun before permission, even if its debounce
            # interval would finish during the next update.
            self._normalizer.require_button_release()
        if after["quadrant"] != before["quadrant"]:
            self._keypad = ""
            self._normalizer.require_neutral()
        if after["outcome"] in ("won", "lost"):
            self._keypad = ""
            self._hold_started = None
            self._terminal_released = False
            self._normalizer.require_neutral()
            if raw["button"]:
                self._normalizer.require_button_release()
        return self.get_status()

    def get_status(self):
        game = self._game.get_status()
        bomb = game["bomb"]
        outcome = bomb["outcome"]
        if self._closed:
            session, rgb, cue = "closed", "off", "Session closed."
        elif self._fault:
            session, rgb, cue = "fault", "off", self._fault
        elif self.calibration:
            session, rgb, cue = "calibration", "off", "Calibration: no arming or gameplay."
        elif outcome == "unarmed":
            ready = (self._stable_connections is not None
                     and self._stable_connections == self._controls["connections"]
                     and all(self._stable_connections.values()))
            session = "ready" if ready else "reconnect"
            rgb = "blue" if ready else "magenta"
            cue = ("All wires stable. Release, then press RGB to start." if ready else
                   "Reconnect all five wires and let readings settle.")
        elif outcome in ("won", "lost"):
            session, rgb = outcome, "green" if outcome == "won" else "red"
            cue = "Release RGB, then hold it for two seconds to reset."
        elif bomb["phase"] == "awaiting_entry":
            session, rgb = "advance", "yellow"
            cue = "Permission for Q{}. Release, then press RGB to enter.".format(bomb["pending_quadrant"])
        else:
            session, rgb = "active", "white"
            cue = ("Choose one remaining wire using the 75%-reliable hint." if bomb["quadrant"] == 4
                   else "Solve the current puzzle, then unplug only its unlocked wire.")
        controls = deepcopy(self._controls)
        controls["keypad"] = self._keypad
        hold = None if self._hold_started is None else max(0.0, 2 - (self._now - self._hold_started))
        return {"game": game, "puzzle_view": self._game.get_puzzle_view(),
                "controls": controls, "mode": self.mode, "calibration": self.calibration,
                "session": session, "message": cue + (" " + self._message if self._message else ""),
                "rgb": rgb, "hold_remaining": hold, "fault": self._fault}

    def close(self):
        # Stop updates here; the window closes its devices separately.
        self._closed = True
        self._hold_started = None


# ===== Original module: gui.py =====
# Course: CSC 102 — Defuse the Bomb (Party Game Edition) — Group 3
# Team: Max Daniell, Hayden, Josephine Burch, Sean Gilbert
# Integration: Sean Gilbert
# Date last modified: 08-DEC-2026
# Description: Displays public game state and simulated controls in one Tk loop.
# References: Program4.py and room_adventure.py — Tk structure and comments;
# Dr. Jean Gourd — supplied bomb GUI and component presentation.

import sys
try:
    import tkinter as tk
except ImportError:
    tk = None  # Pure logic/export imports still work without a graphical Tk installation.
from math import ceil
from time import monotonic


GUI_GAME_TITLE = "Defuse the Bomb (Party Game Edition)"
GUI_WIRE_COLORS = ("black", "white", "gray", "purple", "blue")
GUI_WIRE_PALETTE = {"black": "#252a34", "white": "#f8fafc", "gray": "#9299a6",
                    "purple": "#a16be0", "blue": "#448cec"}
GUI_RGB_COLORS = {"off": "#343b48", "red": "#e65c63", "green": "#53c68c",
                  "blue": "#6ca9ff", "yellow": "#f6ce60", "cyan": "#67d9e4",
                  "magenta": "#d28ae2", "white": "#eef2f8"}


class GameWindow:
    # Render public snapshots; the runtime, not the widgets, decides the game.

    POLL_MS = 20

    def __init__(self, root, runtime, device, clock=monotonic):
        if tk is None:
            raise RuntimeError("Tkinter is required to open the game window.")
        self.root = root
        self.runtime = runtime
        self.device = device
        self.clock = clock
        self._closed = False
        self._faulted = False
        self._after_id = None
        self._focus_id = None
        self._keys_down = set()
        self._button_down = False
        self._can_control = False
        self._wire_values = {color: True for color in GUI_WIRE_COLORS}
        self._last_status = None
        self._last_scene = None
        self._controls = []
        self._build_widgets()
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.bind_all("<ButtonRelease-1>", self._release_pointer, add="+")
        self.root.bind("<FocusOut>", self._check_focus_later, add="+")
        self.root.bind("<Leave>", self._pointer_left, add="+")
        try:
            self.render(self.runtime.get_status())
            self._schedule()
        except Exception as error:
            self._show_fault(error)

    def _build_widgets(self):
        self.root.title(GUI_GAME_TITLE)
        # Start within a small Pi display instead of opening beyond its edges.
        width = min(960, self.root.winfo_screenwidth())
        height = min(600, self.root.winfo_screenheight())
        self.root.geometry("{}x{}".format(width, height))
        self.root.minsize(800, 480)
        self.root.configure(bg="#101722")
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(1, weight=1)

        header = tk.Frame(self.root, bg="#101722")
        header.grid(row=0, column=0, sticky="ew", padx=12, pady=(8, 4))
        header.columnconfigure(0, weight=1)
        self.title = tk.Label(header, text=GUI_GAME_TITLE, font=("TkDefaultFont", 17, "bold"),
                              bg="#101722", fg="#f3f6fc", anchor="w")
        self.title.grid(row=0, column=0, sticky="w")
        self.timer = tk.Label(header, text="05:00", font=("TkFixedFont", 24, "bold"),
                              bg="#101722", fg="#f6ce60")
        self.timer.grid(row=0, column=1, rowspan=2, padx=(12, 0))
        self.mode = tk.Label(header, text="", font=("TkDefaultFont", 10), anchor="w",
                             bg="#101722", fg="#b9c6d9")
        self.mode.grid(row=1, column=0, sticky="w")
        tk.Button(header, text="Close", command=self.close, pady=0).grid(
            row=0, column=2, rowspan=2, padx=(12, 0))

        body = tk.Frame(self.root, bg="#101722")
        body.grid(row=1, column=0, sticky="nsew", padx=12)
        body.columnconfigure(0, weight=1)
        body.rowconfigure(0, weight=1)
        self.canvas = tk.Canvas(body, bg="#172131", highlightthickness=0)
        self.canvas.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        self.canvas.bind("<Configure>", self._resize)
        panel = tk.Frame(body, bg="#e8edf5", padx=8, pady=4)
        panel.grid(row=0, column=1, sticky="ns")
        panel.columnconfigure(0, weight=1)

        tk.Label(panel, text="Switches: W / N / S / E   •   bits: 8 / 4 / 2 / 1",
                 bg="#e8edf5", font=("TkDefaultFont", 9)).grid(row=0, column=0)
        switches = tk.Frame(panel, bg="#e8edf5")
        switches.grid(row=1, column=0, sticky="ew")
        self.switch_vars = []
        for index, label in enumerate(("W / 8", "N / 4", "S / 2", "E / 1")):
            value = tk.BooleanVar(value=False)
            self.switch_vars.append(value)
            button = tk.Checkbutton(switches, text=label, variable=value,
                                    command=lambda i=index: self._set_switch(i),
                                    bg="#e8edf5", font=("TkDefaultFont", 9), padx=0)
            button.grid(row=0, column=index)
            self._controls.append(button)

        self.keypad_label = tk.Label(panel, text="Keypad: —", bg="#e8edf5",
                                     font=("TkDefaultFont", 10, "bold"), anchor="w")
        self.keypad_label.grid(row=2, column=0, sticky="ew", pady=(2, 2))
        keypad = tk.Frame(panel, bg="#e8edf5")
        keypad.grid(row=3, column=0, sticky="ew")
        self.key_buttons = {}
        for index, key in enumerate("123456789*0#"):
            button = tk.Button(keypad, text=key, width=7, takefocus=True,
                               font=("TkDefaultFont", 9), pady=0, borderwidth=1)
            button.grid(row=index // 3, column=index % 3, padx=2, pady=1, sticky="ew")
            # Press and release are different samples, so holding is not repeated input.
            button.bind("<ButtonPress-1>", lambda event, k=key: self._press_key(k))
            button.bind("<ButtonRelease-1>", self._release_pointer)
            self.key_buttons[key] = button
            self._controls.append(button)
        for column in range(3):
            keypad.columnconfigure(column, weight=1)

        tk.Label(panel, text="Wires — click to unplug / reconnect", bg="#e8edf5",
                 font=("TkDefaultFont", 9)).grid(row=4, column=0, pady=(6, 2))
        wires = tk.Frame(panel, bg="#e8edf5")
        wires.grid(row=5, column=0, sticky="ew")
        self.wire_buttons = {}
        for index, color in enumerate(GUI_WIRE_COLORS):
            button = tk.Button(wires, text=color + " IN\nlocked", width=5, padx=0,
                               font=("TkDefaultFont", 9), bg=GUI_WIRE_PALETTE[color],
                               fg="#ffffff" if color == "black" else "#101722",
                               command=lambda c=color: self._toggle_wire(c))
            button.grid(row=0, column=index, sticky="ew", padx=1)
            wires.columnconfigure(index, weight=1)
            self.wire_buttons[color] = button
            self._controls.append(button)

        self.rgb_button = tk.Button(panel, text="RGB BUTTON", height=2,
                                    font=("TkDefaultFont", 11, "bold"), bg="#6ca9ff")
        self.rgb_button.grid(row=6, column=0, sticky="ew", pady=(7, 3))
        self.rgb_button.bind("<ButtonPress-1>", self._press_button)
        self.rgb_button.bind("<ButtonRelease-1>", self._release_pointer)
        self._controls.append(self.rgb_button)
        tk.Label(panel, text="Blue: ready   Yellow: advance   White: active\n"
                            "Green: won   Red: lost   Magenta: reconnect",
                 bg="#e8edf5", font=("TkDefaultFont", 8), justify="left").grid(row=7, column=0)
        self.message = tk.Label(self.root, text="", bg="#101722", fg="#edf2fa",
                                font=("TkDefaultFont", 10), anchor="w", justify="left", height=2)
        self.message.grid(row=2, column=0, sticky="ew", padx=12, pady=(5, 8))

    def _schedule(self):
        if not self._closed and not self._faulted and self._after_id is None:
            self._after_id = self.root.after(self.POLL_MS, self._poll)

    def _poll(self):
        self._after_id = None
        if self._closed or self._faulted:
            return
        try:
            # Capture before reading: a delayed sample must keep its original game number.
            token = self.runtime.capture_round_id()
            raw = self.device.read()
            status = self.runtime.step(self.clock(), raw, token)
            self.device.write_outputs({"rgb": status["rgb"],
                                       "remaining": status["game"]["timer"]["remaining"],
                                       "outcome": ("fault" if status["session"] == "fault"
                                                   else status["game"]["bomb"]["outcome"])})
            self.render(status)
            if status["session"] == "fault":
                self._faulted = True
                try:
                    self.device.close()
                except Exception:
                    pass
            self._schedule()
        except Exception as error:
            self._show_fault(error)

    def _device_action(self, action, *args):
        if self._closed or self._faulted or not self._can_control:
            return
        try:
            action(*args)
        except Exception as error:
            self._show_fault(error)

    def _set_switch(self, index):
        if self._can_control:
            self._device_action(self.device.set_switch, index, bool(self.switch_vars[index].get()))

    def _toggle_wire(self, color):
        if self._can_control:
            value = not self._wire_values[color]
            self._device_action(self.device.set_wire, color, value)
            self._wire_values[color] = value

    def _press_key(self, key):
        if self._can_control and key not in self._keys_down:
            self._keys_down.add(key)
            self._device_action(self.device.press_key, key)

    def _press_button(self, event=None):
        if self._can_control and not self._button_down:
            self._button_down = True
            self._device_action(self.device.set_button, True)

    def _release_pointer(self, event=None):
        self._release_momentary()

    def _release_momentary(self):
        keys = list(self._keys_down)
        self._keys_down.clear()
        button_was_down = self._button_down
        self._button_down = False
        if self._closed or self._faulted:
            return
        for key in keys:
            self._device_action(self.device.release_key, key)
        if button_was_down:
            self._device_action(self.device.set_button, False)

    def _check_focus_later(self, event=None):
        if self._closed:
            return
        if self._focus_id is not None:
            self.root.after_cancel(self._focus_id)
        # Child-to-child focus changes are harmless; only leaving the app releases inputs.
        self._focus_id = self.root.after_idle(self._release_if_unfocused)

    def _release_if_unfocused(self):
        self._focus_id = None
        if not self._closed and self.root.focus_displayof() is None:
            self._release_momentary()

    def _pointer_left(self, event=None):
        if self._closed or not (self._keys_down or self._button_down):
            return
        x, y = self.root.winfo_pointerxy()
        left, top = self.root.winfo_rootx(), self.root.winfo_rooty()
        if not (left <= x < left + self.root.winfo_width()
                and top <= y < top + self.root.winfo_height()):
            self._release_momentary()

    def render(self, status):
        # Read only the documented public snapshot; no puzzle callbacks here.
        self._last_status = status
        game, controls = status["game"], status["controls"]
        bomb = game["bomb"]
        seconds = max(0, int(ceil(game["timer"]["remaining"])))
        self.timer.configure(text="{:02d}:{:02d}".format(seconds // 60, seconds % 60))
        mode = "DESKTOP SIMULATION (no physical device)" if status["mode"] == "desktop" else "PI DEVICE MODE"
        if status["calibration"]:
            mode = "PI CALIBRATION — UNVERIFIED / NOT ARMED"
        self.mode.configure(text="{}  |  Q{}  |  round {}".format(mode, bomb["quadrant"], bomb["round_id"]))
        self.message.configure(text=status["message"], wraplength=max(500, self.root.winfo_width() - 28))
        allowed = status["mode"] == "desktop" and not status["calibration"] and status["session"] != "fault"
        self._can_control = allowed
        for widget in self._controls:
            widget.configure(state=tk.NORMAL if allowed else tk.DISABLED)
        for variable, value in zip(self.switch_vars, controls["switches"]):
            variable.set(value)
        self.keypad_label.configure(text="Keypad: {}    held: {}".format(
            controls["keypad"] or "—", ", ".join(controls["keys"]) or "—"))
        for key, widget in self.key_buttons.items():
            widget.configure(relief=tk.SUNKEN if key in controls["keys"] else tk.RAISED)
        wire_state = {wire["color"]: wire for wire in bomb["wires"]}
        for color, widget in self.wire_buttons.items():
            connected = None if controls["connections"] is None else controls["connections"][color]
            if connected is not None:
                self._wire_values[color] = connected
            wire = wire_state[color]
            permission = "cut" if wire["cut"] else "OPEN" if wire["unlocked"] else "locked"
            widget.configure(text="{} {}\n{}".format(color, "?" if connected is None else "IN" if connected else "OUT", permission))
        rgb = status["rgb"]
        remaining = status["hold_remaining"]
        label = "RGB BUTTON — " + status["session"].upper()
        if remaining is not None:
            label += "\nHold {:.1f}s more to reset".format(max(0, remaining))
        elif status["session"] in ("won", "lost"):
            label += "\nRelease, then hold 2s to reset"
        self.rgb_button.configure(text=label, bg=GUI_RGB_COLORS.get(rgb, GUI_RGB_COLORS["off"]),
                                  activebackground=GUI_RGB_COLORS.get(rgb, GUI_RGB_COLORS["off"]),
                                  fg="#ffffff" if rgb == "off" else "#101722",
                                  relief=tk.SUNKEN if controls["button"] else tk.RAISED)
        unlocked = [w["color"] for w in bomb["wires"] if w["unlocked"] and not w["cut"]]
        scene = (status["session"], status["puzzle_view"], game["final_choice"],
                 bomb["quadrant"], bomb["phase"], unlocked, status["message"],
                 controls["switches"])
        if scene != self._last_scene:
            self._last_scene = scene
            self._draw_scene(status)

    def _resize(self, event=None):
        if self._last_status is not None and not self._closed:
            self._draw_scene(self._last_status)

    def _text(self, x, y, text, size=13, color="#edf2fa", width=None, anchor="center"):
        self.canvas.create_text(x, y, text=text, font=("TkDefaultFont", size), fill=color,
                                width=width, anchor=anchor, justify="center")

    def _draw_scene(self, status):
        self.canvas.delete("all")
        width, height = max(300, self.canvas.winfo_width()), max(220, self.canvas.winfo_height())
        center = width / 2
        session = status["session"]
        bomb = status["game"]["bomb"]
        if session in ("won", "lost", "fault"):
            title = {"won": "BOMB DEFUSED", "lost": "ROUND ENDED", "fault": "DEVICE / GAME FAULT"}[session]
            self._text(center, height * .24, title, 23,
                       "#53c68c" if session == "won" else "#e98a8f")
            self._text(center, height * .46, status["message"], 13, width=width - 36)
            instruction = ("Close and relaunch after correcting the device problem."
                           if session == "fault" else "Release the RGB button, then hold it for 2 seconds.\nReconnect all wires before the next start.")
            self._text(center, height * .73, instruction, 12, width=width - 36)
            return
        if session in ("ready", "reconnect"):
            self._text(center, height * .22, GUI_GAME_TITLE, 17, width=width - 30)
            self._text(center, height * .48,
                       "for proper wire configuration and gameplay reference Bomb Defusal Manual",
                       12, width=width - 38)
            self._text(center, height * .74, "Press Blue Button to Start",
                       16, width=width - 30)
            return
        if session == "calibration":
            self._text(center, 40, "CALIBRATION — NOT ARMED", 17, width=width - 30)
            instructions = "Observe the configured input readings.\nWire mapping, polarity and timing remain UNVERIFIED.\nNo puzzle or countdown starts in calibration."
            self._text(center, height * .52, instructions, 12, width=width - 38)
            note = ("Desktop controls simulate inputs; they do not test physical wiring."
                    if status["mode"] == "desktop" else
                    "Use physical controls. Verify this device's map and polarity in class.")
            self._text(center, height - 26, note, 10, width=width - 30)
            return
        if bomb["phase"] == "awaiting_entry":
            self._text(center, height * .3, "SAFE PROGRESSION CUT RECORDED", 19, width=width - 30)
            self._text(center, height * .56, "Release, then press the yellow RGB button\nto enter Q{}.".format(bomb["pending_quadrant"]), 16, width=width - 30)
            return
        if bomb["phase"] == "awaiting_cut":
            unlocked = [w["color"] for w in bomb["wires"] if w["unlocked"] and not w["cut"]]
            self._text(center, height * .3, "PUZZLE COMPLETE", 23)
            self._text(center, height * .54, "Unlocked wire: " + ", ".join(unlocked), 20, width=width - 30)
            self._text(center, height * .75, "Unplug only that wire to earn entry to the next quadrant.", 12, width=width - 35)
            return
        choice = status["game"]["final_choice"]
        if bomb["outcome"] == "active" and bomb["phase"] == "final_choice" and choice is not None:
            self._text(center, 32, "Q4 — THE FINAL WIRE CHOICE", 18, width=width - 24)
            for index, color in enumerate(choice["colors"]):
                x = width * (.29 if index == 0 else .71)
                self.canvas.create_rectangle(x - 65, height * .28, x + 65, height * .48,
                                              fill=GUI_WIRE_PALETTE[color], outline="#cbd5e1", width=2)
                self._text(x, height * .38, color.upper(), 15, "#ffffff" if color == "black" else "#101722")
            self._text(center, height * .61, "Hint favors {} — 75% reliable".format(choice["hint_color"]), 16, "#f6ce60", width=width - 30)
            self._text(center, height * .83, "Exactly one remaining wire is safe. The hint can be wrong.\nChoose by unplugging one of the two remaining wires.", 12, width=width - 32)
            return
        view = status["puzzle_view"]
        if view is None:
            self._text(center, height / 2, "Waiting for the current puzzle state.", width=width - 30)
        elif view["kind"] == "maze":
            self._draw_maze(view, width, height)
        elif view["kind"] == "binary":
            self._text(center, 30, "Q2 — HEX TO FOUR BITS", 18, width=width - 24)
            self._text(center, height * .38, view["hex"] or "—", 64, "#f6ce60")
            bits = "   ".join("1" if bit else "0" for bit in status["controls"]["switches"])
            self._text(center, height * .65, "8    4    2    1\n" + bits, 20)
            self._text(center, height - 32, "Set the four switches, then press #. Wrong answers give a new hex.", 11, width=width - 30)
        elif view["kind"] == "memory":
            self._text(center, 30, "Q3 — DIRECTION MEMORY  |  round {} / 3".format(view["round"]), 17, width=width - 24)
            self._text(center, height * .37, view["shown_direction"] or "—", 65, "#f6ce60")
            self._text(center, height * .64, "Entered: " + (" ".join(view["entered"]) or "—"), 16, width=width - 28)
            instruction = ("Your turn: one direction, then all switches OFF."
                           if view["accepting"] else "Watch the flashes. Keep switches OFF until recall.")
            self._text(center, height - 38, view["message"] or instruction, 11, width=width - 30)

    def _draw_maze(self, view, width, height):
        self._text(width / 2, 20, "Q1 — VISIBLE MAZE", 17)
        self._text(width / 2, 42, "Select one direction; enter 1–9; press #. North moves up.", 10, width=width - 24)
        grid = view["grid"]
        rows, columns = len(grid), len(grid[0])
        cell = min((width - 24) / columns, (height - 108) / rows)
        left, top = (width - columns * cell) / 2, 56
        for y, row in enumerate(grid):
            for x, tile in enumerate(row):
                self.canvas.create_rectangle(left + x * cell, top + y * cell,
                                              left + (x + 1) * cell, top + (y + 1) * cell,
                                              fill="#69778c" if tile == 1 else "#0a1220", outline="")
        for label, point, color in (("G", view["goal"], "#53c68c"),
                                     ("P", view["position"], "#6ca9ff")):
            x, y = point
            self.canvas.create_rectangle(left + x * cell, top + y * cell,
                                          left + (x + 1) * cell, top + (y + 1) * cell,
                                          fill=color, outline="")
            self._text(left + (x + .5) * cell, top + (y + .5) * cell, label,
                       max(7, int(cell * .7)), "#0a1220")
        self._text(width / 2, height - 34, view["message"], 10, width=width - 20)
        self._text(width / 2, height - 13, "P = player    G = exit    Gray = wall    Position: {}".format(tuple(view["position"])), 9, width=width - 20)

    def _show_fault(self, error):
        self._faulted = True
        self._can_control = False
        if self._after_id is not None:
            self.root.after_cancel(self._after_id)
            self._after_id = None
        try:
            self.runtime.fail_device(error)
            self.render(self.runtime.get_status())
        except Exception:
            # Do not reveal raw exception text, which may contain paths or private data.
            self.canvas.delete("all")
            self._text(210, 100, "Game unavailable. Close and relaunch after correcting the device problem.",
                       16, width=370)
            for widget in self._controls:
                widget.configure(state=tk.DISABLED)
        try:
            self.device.write_outputs({"rgb": "off", "remaining": 0, "outcome": "fault"})
        except Exception:
            pass
        try:
            self.device.close()
        except Exception:
            pass

    def close(self):
        # Stop callbacks and attempt every cleanup even if one resource fails.
        if self._closed:
            return
        self._release_momentary()
        self._closed = True
        for callback in (self._after_id, self._focus_id):
            if callback is not None:
                try:
                    self.root.after_cancel(callback)
                except tk.TclError:
                    pass
        self._after_id = self._focus_id = None
        self.root.unbind_all("<ButtonRelease-1>")
        for name, resource in (("device", self.device), ("runtime", self.runtime)):
            try:
                resource.close()
            except Exception as error:
                print("Cleanup incomplete for {} ({}).".format(name, type(error).__name__), file=sys.stderr)
        try:
            self.root.destroy()
        except tk.TclError:
            pass


# ===== Original module: main.py =====
# Course: CSC 102 — Defuse the Bomb (Party Game Edition) — Group 3
# Team: Max Daniell, Hayden, Josephine Burch, Sean Gilbert
# Integration: Sean Gilbert
# Date last modified: 08-DEC-2026
# Description: Starts Pi play with built-in mapping, or optional desktop simulation.
# References: Dr. Jean Gourd — hardware setup; course Tk main guards.

import argparse
import sys
from time import monotonic



# Facing the device with its text upright: black, white, gray, purple, blue.
# This left-to-right mapping still needs a physical device check.
# Change the numbers here if the actual device test shows a different order.
PI_CONFIG = {
    "wire_pins": {"black": 14, "white": 15, "gray": 18, "purple": 23, "blue": 24},
    "wire_connected_high": True,
    "switch_active_high": True,
    "button_active_high": True,
    "rgb_active_low": True,
}
# Polarity defaults match the professor's pull-down inputs and active-low RGB.


def main(argv=None):
    parser = argparse.ArgumentParser(description="Defuse the Bomb (Party Game Edition) — runs on the Pi by default")
    parser.add_argument("--desktop", action="store_true", help="Use simulated controls instead of Pi hardware")
    parser.add_argument("--calibrate", action="store_true", help="Show input readings without starting a game")
    args = parser.parse_args(argv)
    device = None
    root = None
    runtime = None
    try:
        device = DesktopDevice() if args.desktop else PiDevice(PI_CONFIG)
        runtime = GameRuntime(mode="desktop" if args.desktop else "pi",
                              calibration=args.calibrate)
        # Importing modules never initializes a display or opens GPIO.
        import tkinter as tk
        root = tk.Tk()
        GameWindow(root, runtime, device, clock=monotonic)
        root.mainloop()
        return 0
    except Exception as error:
        print("Unable to start/run Defuse the Bomb (Party Game Edition) ({}). Check Tk, hardware libraries, device connections and the PI_CONFIG values in this file.".format(
            type(error).__name__), file=sys.stderr)
        return 1
    finally:
        if runtime is not None:
            runtime.close()
        if device is not None:
            try:
                device.close()
            except Exception:
                pass  # Startup errors still require every other resource to close.
        if root is not None:
            try:
                root.destroy()
            except Exception:
                pass


if __name__ == "__main__":
    raise SystemExit(main())


