# CSC 102 Defuse the Bomb Project
# Movement Engine
# Max Daniell

#Imports

import time

# Direction constants

DIR_NONE = 0
DIR_INVALID = -1

DIR_WEST = 1
DIR_NORTH = 2
DIR_SOUTH = 3
DIR_EAST = 4

"""
Direction codex

1 = W
2 = N
3 = S
4 = E
"""

# Player POS

class Position:

    def __init__(self, x=0, y=0):
        self.x = x
        self.y = y


player_pos = Position(0, 0)

# Keypad state

keypad_buffer = ""

# Directions

def direction_to_delta(direction):

    if direction == DIR_WEST:
        return (-1, 0)

    if direction == DIR_NORTH:
        return (0, 1)

    if direction == DIR_SOUTH:
        return (0, -1)

    if direction == DIR_EAST:
        return (1, 0)

    return (0, 0)

# Calculate position

def calculate_new_position(position, direction, distance):

    dx, dy = direction_to_delta(direction)

    return Position(
        position.x + (dx * distance),
        position.y + (dy * distance)
    )

# Map/quadrant validation

def validate_movement(new_position):

    """
    PLACEHOLDER

    The quadrant-layout system should eventually
    replace this function.

    Expected return format:

    {
        "valid": True,
        "quadrant": 2
    }
    """

    return {
        "valid": True,
        "quadrant": None
    }

# Error handling

def out_of_bounds():

    print("OUT OF BOUNDS")


def invalid_direction():

    print("SELECT EXACTLY ONE DIRECTION")

# Input layer

def get_selected_direction():

    """
    Reads physical toggle switch states.

    Only one switch may be active at a time.

    Returns:
        DIR_NONE     -> no switches active
        DIR_INVALID  -> multiple switches active
        Direction    -> exactly one switch active
    """

    active = []

    if component_toggles[0].value:
        active.append(DIR_WEST)

    if component_toggles[1].value:
        active.append(DIR_NORTH)

    if component_toggles[2].value:
        active.append(DIR_SOUTH)

    if component_toggles[3].value:
        active.append(DIR_EAST)

    if len(active) == 0:
        return DIR_NONE

    if len(active) > 1:
        return DIR_INVALID

    return active[0]

# Movement layer

def move_player(distance, quadrant_manager=None):

    global player_pos

    direction = get_selected_direction()

    if direction == DIR_NONE:
        print("NO DIRECTION SELECTED")
        return False

    if direction == DIR_INVALID:
        invalid_direction()
        return False

    if distance <= 0:
        return False

    # calculate destination

    new_position = calculate_new_position(
        player_pos,
        direction,
        distance
    )

    # validate destination

    result = validate_movement(new_position)

    if not result["valid"]:
        out_of_bounds()
        return False

    # move

    player_pos = new_position

    print(
        f"Moved to ({player_pos.x}, {player_pos.y})"
    )

    # check movement validity

    quadrant_id = result.get("quadrant")

    if quadrant_manager is not None and quadrant_id is not None:

        quadrant_manager.enter_quadrant(
            quadrant_id
        )

    return True

# Return position

def current_position():

    return (
        player_pos.x,
        player_pos.y
    )
