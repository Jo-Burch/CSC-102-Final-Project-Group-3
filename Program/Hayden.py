#################################
# CSC 102 Defuse the Bomb Project
# Quadrant Engine (QuadrantManager)
# Author: Hayden — Quadrant Engine
#################################


class QuadrantManager:
    """Manages quadrants 1-4, puzzle lifecycles, completion state, and bomb integration."""

    def __init__(self, puzzles_by_quadrant=None, bomb_controller=None):
        self.bomb_controller = bomb_controller
        self.puzzles = {}
        self.completed = {1: False, 2: False, 3: False, 4: False}
        self.current_quadrant = 1
        self.active = False

        if puzzles_by_quadrant:
            for q_id, puzzle in puzzles_by_quadrant.items():
                self.register_puzzle(q_id, puzzle)

    def register_puzzle(self, quadrant_id, puzzle):
        """Attach a puzzle object to quadrant 1..4."""
        if quadrant_id not in self.completed:
            raise ValueError(f"Invalid quadrant_id: {quadrant_id}")
        self.puzzles[quadrant_id] = puzzle

    def _puzzle_solved(self, puzzle, result=None):
        """Normalize puzzle completion checks across varying puzzle return conventions."""
        if isinstance(result, bool) and result:
            return True
        if callable(getattr(puzzle, "is_complete", None)) and puzzle.is_complete():
            return True
        if getattr(puzzle, "completed", False):
            return True
        state = getattr(puzzle, "state", None)
        if isinstance(state, dict) and (state.get("solved") is True or state.get("Solved") is True):
            return True
        return False

    def enter_quadrant(self, quadrant_id, round_id=None):
        """Enter a quadrant (1..4), start its puzzle, and sync with BombController if present."""
        if quadrant_id not in self.completed:
            raise ValueError(f"Invalid quadrant_id: {quadrant_id}")

        if self.bomb_controller is not None and hasattr(self.bomb_controller, "enter_quadrant"):
            status = self.bomb_controller.get_status() if hasattr(self.bomb_controller, "get_status") else {}
            if status.get("phase") == "awaiting_entry":
                self.bomb_controller.enter_quadrant(quadrant_id, round_id=round_id)

        self.current_quadrant = quadrant_id
        self.active = True

        puzzle = self.puzzles.get(quadrant_id)
        if puzzle is not None and not self.completed[quadrant_id]:
            if hasattr(puzzle, "start"):
                puzzle.start()
        return self.current_quadrant

    def start(self, quadrant_id=1, round_id=None):
        """Start the quadrant engine at the specified starting quadrant."""
        self.active = True
        return self.enter_quadrant(quadrant_id, round_id=round_id)

    def update(self, *args, round_id=None, **kwargs):
        """Forward input/state updates to the current quadrant's puzzle and check completion."""
        if not self.active:
            return {"solved": False, "quadrant": self.current_quadrant, "bomb_result": None}

        q_id = self.current_quadrant
        puzzle = self.puzzles.get(q_id)
        result = None
        bomb_result = None

        if puzzle is not None and not self.completed[q_id]:
            if hasattr(puzzle, "update"):
                result = puzzle.update(*args, **kwargs)
            elif hasattr(puzzle, "move") and len(args) >= 2:
                result = puzzle.move(args[0], args[1])

            if self._puzzle_solved(puzzle, result):
                self.completed[q_id] = True
                bomb_result = self._notify_solved(q_id, round_id=round_id)

        return {
            "solved": self.completed[q_id],
            "quadrant": q_id,
            "all_complete": self.all_complete(),
            "bomb_result": bomb_result,
        }

    def _notify_solved(self, quadrant_id, round_id=None):
        """Notify BombController when quadrants 1-3 are solved."""
        if self.bomb_controller is None:
            return None
        if 1 <= quadrant_id <= 3 and hasattr(self.bomb_controller, "unlock_next_wire"):
            rid = round_id
            if rid is None and hasattr(self.bomb_controller, "get_status"):
                rid = self.bomb_controller.get_status().get("round_id")
            return self.bomb_controller.unlock_next_wire(quadrant_id, round_id=rid)
        return None

    def is_quadrant_complete(self, quadrant_id):
        return bool(self.completed.get(quadrant_id, False))

    def all_complete(self):
        return all(self.completed.values())

    def reset(self):
        """Reset all quadrant completion states and active puzzles."""
        self.current_quadrant = 1
        self.active = False
        for q_id in self.completed:
            self.completed[q_id] = False
            puzzle = self.puzzles.get(q_id)
            if puzzle is not None and hasattr(puzzle, "reset"):
                puzzle.reset()
