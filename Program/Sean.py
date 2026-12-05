"""Sean's CSC102 bomb rules: contract v3 plus the accepted DTB-005H hint.

This module handles game state only. A separate coordinator supplies puzzle
completions, actual quadrant entries, and observed physical disconnects.
It contains no hardware access, display code, timers, or background threads.
"""

from random import Random


# This order is for public display and results, not for choosing safe wires.
COLORS = ("black", "white", "gray", "purple", "blue")


class Wire:
    """Store one wire's identity and state; BombController changes its fields.

    The underscore marks internal fields. In particular, the safe role must
    never be included in the status shown to a player.
    """

    def __init__(self, color, is_safe):
        self._color = color
        self._is_safe = is_safe
        self._unlocked = False
        self._cut = False


class BombController:
    """Own five wires and apply one serialized event at a time.

    Supply an object with shuffle(list) and choice(sequence) to make local
    checks predictable. A separate hint_rng needs choice(sequence), so hint
    draws do not change the allocation source's established call sequence.
    Read get_status() and get_final_choice(), not internal fields.
    """

    def __init__(self, rng=None, hint_rng=None):
        self._rng = Random() if rng is None else rng
        self._hint_rng = Random() if hint_rng is None else hint_rng
        self._round_id = 1
        self._prepare_round()

    def _prepare_round(self):
        """Clear a round before allocating; only construction/reset calls this."""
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
        """Assign three progression wires and one safe final option once.

        Keeping this guard prevents a caller from rerolling a game, even
        while it is still unarmed. Reset is the way to start another round.
        """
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
        """Build the same fresh result shape for every action.

        Lists are copied so a caller cannot change an earlier result to
        affect another result or the controller's internal state.
        """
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
        """Apply round and state gates before examining an event's payload.

        A round number belongs to the event when it is created. Checking it
        first stops delayed events from an old game changing a new one.
        Exact int checks reject booleans, since Python treats bool as int.
        """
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
        """Start Q1 only after a complete, all-connected input baseline."""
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
        """Accept a Q1–Q3 solve and unlock its one progression wire."""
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
        """Confirm actual entry after a cut has granted movement permission."""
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
            # Canonical order must not reveal which of the pair is safe.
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
        """Report one physical disconnect using the same rules as a batch."""
        return self.cut_wires([color], round_id)

    def cut_wires(self, colors, round_id=None):
        """Process all new disconnects from ONE accepted input sample.

        Validate the entire batch before changing any wire. Repeated IDs and
        already-recorded cuts cannot create additional actions. Two new cuts
        lose together, so processing a safe one first cannot produce a win.
        """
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
        """Latch a terminal outcome, cancel permission, and lock all wires."""
        self._outcome = outcome
        self._phase = "finished"
        self._pending_quadrant = None
        for wire in self._wires.values():
            wire._unlocked = False

    def fail(self, reason, round_id=None):
        """Accept an external timeout/strike limit without owning its counter."""
        error = self._event_error(round_id)
        if error is not None:
            return error
        if reason not in ("timeout", "strike_limit"):
            return self._result("invalid", "invalid_input")
        self._finish("lost")
        return self._result("lost", reason)

    def reset(self):
        """Start a new unarmed round; hardware reconnection happens outside."""
        self._round_id += 1
        self._prepare_round()
        return self._result("reset")

    def get_status(self):
        """Return fresh nested public records without exposing the final answer."""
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
        """Show the actual pair and fallible hint only during active Q4.

        A hint is advice, not a second win rule. Cutting still uses each
        wire's original safe role. New containers protect this public view.
        """
        if self._outcome != "active" or self._phase != "final_choice":
            return None
        return {
            "colors": [color for color in COLORS if not self._wires[color]._cut],
            "hint_color": self._hint_color,
        }
