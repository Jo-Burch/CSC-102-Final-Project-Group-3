# Josephine Burch
# 12/4/26 - Done
#------------------------------------------------------------------------------#
#--------------------------------# Setting Up #--------------------------------#
#------------------------------------------------------------------------------#
import pygame
import random
#-----------------------------# Intilize PyGame #------------------------------#
pygame.init()
#---------------------------------# Settings #---------------------------------#
Tile_Size, Maze_Width, Maze_Height = 32, 21, 21
Screen_Width, Screen_Height = Maze_Width * Tile_Size, Maze_Height * Tile_Size
White, Black = (240, 240, 240), (30, 30, 30)
Blue, Green, Red = (50, 100, 255), (50, 255, 50), (255, 50, 50)
Colors = ["White", "Black", "Purple", "Gray", "Blue"]
Color_RGB = {"White": White, "Black": Red, "Purple": (180, 80, 200),
    "Gray": (150, 150, 150), "Blue": Blue}
Directions = {1: "W", 2: "N", 3: "S", 4: "E"}
screen = pygame.display.set_mode((Screen_Width, Screen_Height))
pygame.display.set_caption("Bomb Puzzle Test")
clock = pygame.time.Clock()
#------------------------------------------------------------------------------#
#-------------------------------# Puzzle Class #-------------------------------#
#------------------------------------------------------------------------------#
class Puzzle:
    def __init__(self, puzzle_id):
        self.puzzle_id = puzzle_id
        self.state = {}
        self.start()
#------------------# Regular Commands ##------------------#
    def start(self):
        self.completed = False
        self.state = {"Progress": 0, "Solved": False, "WireClue": None, "Failed": False}
    def update(self, *args, **kwargs):
        return self.completed
    def is_complete(self):
        return self.completed
    def reset(self):
        self.start()
#------------------------------------------------------------------------------#
#-------------------------------# Maze Puzzle #--------------------------------#
#------------------------------------------------------------------------------#
class MazePuzzle(Puzzle):
    WALL, OPEN = 1, 0
    def __init__(self):
        super().__init__(1)
        self.start_x = self.start_y = 1
        self.exit_x, self.exit_y = Maze_Width - 2, Maze_Height - 2
        self.safe_wire = random.choice(Colors)
        self.start()
    def start(self):
        super().start()
        if hasattr(self, "exit_x"):
            self.maze = self.generate_maze()
            self.player_x, self.player_y = self.start_x, self.start_y
#------------------# Random Generate Maze ##------------------#
    def generate_maze(self):
        maze = [[self.WALL] * Maze_Width for _ in range(Maze_Height)]
        maze[1][1] = self.OPEN
        stack = [(1, 1)]
        steps = [(2, 0), (-2, 0), (0, 2), (0, -2)]
        while stack:
            x, y = stack[-1]
            options = [(x + dx, y + dy) for dx, dy in steps
                       if 1 <= x + dx < Maze_Width - 1 and 1 <= y + dy < Maze_Height - 1
                       and maze[y + dy][x + dx] == self.WALL]
            if not options:
                stack.pop()
                continue
            nx, ny = random.choice(options)
            maze[(y + ny) // 2][(x + nx) // 2] = self.OPEN
            maze[ny][nx] = self.OPEN
            stack.append((nx, ny))
        maze[self.exit_y][self.exit_x] = self.OPEN
        return maze
#------------------# Moving Character Cube ##------------------#
    def update(self, direction=None, distance=1):
        if self.completed:
            return True
        if isinstance(direction, int):
            direction = Directions.get(direction)
        if direction not in ("N", "S", "E", "W") or not isinstance(distance, int) or distance < 1:
            return False
        dx = ("E" in direction) - ("W" in direction)
        dy = ("S" in direction) - ("N" in direction)
        x, y = self.player_x, self.player_y
        for _ in range(distance):
            x, y = x + dx, y + dy
            if not (0 <= x < Maze_Width and 0 <= y < Maze_Height) or self.maze[y][x] == self.WALL:
                self.maze = self.generate_maze()
                self.player_x, self.player_y = self.start_x, self.start_y
                return False
        self.player_x, self.player_y = x, y
        if (x, y) == (self.exit_x, self.exit_y):
            self.completed = self.state["Solved"] = True
            self.state["WireClue"] = self.safe_wire
        return self.completed
#------------------# PyGame Draw ##------------------#
    def draw(self):
        screen.fill(Black)
        for y, row in enumerate(self.maze):
            for x, tile in enumerate(row):
                if tile == self.OPEN:
                    pygame.draw.rect(screen, White, (x * Tile_Size, y * Tile_Size, Tile_Size, Tile_Size))
        pygame.draw.rect(screen, Green, (self.exit_x * Tile_Size, self.exit_y * Tile_Size, Tile_Size, Tile_Size))
        pygame.draw.rect(screen, Blue, (self.player_x * Tile_Size, self.player_y * Tile_Size, Tile_Size, Tile_Size))
        if self.completed:
            font = pygame.font.SysFont(None, 48)
            text = font.render(f"MAZE SOLVED! Safe wire: {self.safe_wire}", True, Green)
            screen.blit(text, (20, 20))
#------------------------------------------------------------------------------#
#------------------------------# Binary Puzzle #-------------------------------#
#------------------------------------------------------------------------------#
class BinaryPuzzle(Puzzle):
    def __init__(self):
        super().__init__(2)
        self.font = pygame.font.SysFont(None, 48)
        self.start()
    def start(self):
        super().start()
        value = random.randint(0, 15)
        self.hex_value, self.correct_binary = f"{value:X}", f"{value:04b}"
        self.switches = [False] * 4
        self.state["CurrentHex"] = self.hex_value
#------------------# Win/Lose Commands ##------------------#
    def update(self, switch_states=None):
        if switch_states is None:
            return self.completed
        self.switches = list(switch_states)
        attempt = "".join("1" if bit else "0" for bit in self.switches)

        if attempt == self.correct_binary:
            self.completed = self.state["Solved"] = True
            self.state["WireClue"] = random.choice(Colors)
        else:
            value = random.randint(0, 15)
            self.hex_value, self.correct_binary = f"{value:X}", f"{value:04b}"
            self.state["CurrentHex"] = self.hex_value
        return self.completed
#------------------# Make PyGame Commands ##------------------#
    def draw(self):
        screen.fill(Black)
        lines = [f"Convert HEX {self.hex_value} to 4-bit binary", "Toggle 1-4, Enter to submit",
                 "Switches: " + "".join("1" if bit else "0" for bit in self.switches)]
        if self.completed:
            lines.append(f"Solved! Wire clue: {self.state['WireClue']}")
        for i, line in enumerate(lines):
            screen.blit(self.font.render(line, True, Green if self.completed else White), (35, 180 + i * 65))
#------------------------------------------------------------------------------#
#------------------------------# Memory Puzzle #-------------------------------#
#------------------------------------------------------------------------------#
class MemoryPuzzle(Puzzle):
    LENGTHS, SPEEDS = [5, 4, 3], [1000, 600, 300]
    def __init__(self):
        super().__init__(3)
        self.fonts = [pygame.font.SysFont(None, size) for size in (150, 60, 40)]
        self.start()
    def start(self):
        super().start()
        self.round = 0
        self.safe_wire = random.choice(Colors)
        self.message = ""
        self.round_won = False
        self.new_sequence()
#------------------# Random Sequence ##------------------#
    def new_sequence(self):
        self.sequence = [random.choice("NSWE") for _ in range(self.LENGTHS[self.round])]
        self.player_input = []
        self.index = 0
        self.flash_on = self.showing = True
        self.timer = pygame.time.get_ticks()
#------------------# Progress  ##------------------#
    def update(self, value=None):
        now = pygame.time.get_ticks()
        if self.message:
            if now >= self.message_until:
                self.message = ""
                if self.round_won:
                    self.round += 1
                    self.round_won = False
                    self.new_sequence()
            return self.completed
            
        if self.showing:
            if now - self.timer >= self.SPEEDS[self.round]:
                self.flash_on = not self.flash_on
                self.timer = now
                if self.flash_on:
                    self.index += 1
                    if self.index >= len(self.sequence):
                        self.showing = False
            return self.completed
            
        if isinstance(value, int):
            value = Directions.get(value)
        if value not in ("N", "S", "E", "W"):
            return self.completed
            
        self.player_input.append(value)
        if value != self.sequence[len(self.player_input) - 1]:
            self.message, self.message_until = "WRONG!", now + 2000
            self.new_sequence()
        elif len(self.player_input) == len(self.sequence):
            if self.round == 2:
                self.completed = self.state["Solved"] = True
                self.state["WireClue"] = self.safe_wire
                self.message = "MODULE COMPLETE"
            else:
                self.round_won = True
                self.message = "CORRECT! NEXT ROUND FASTER"
            self.message_until = now + 2000
        return self.completed
#------------------# Make PyGame Screen Commands ##------------------#
    def draw(self):
        screen.fill(Black)
        screen.blit(self.fonts[2].render(f"Round {self.round + 1}", True, White), (20, 20))
        if self.message:
            color = Red if self.message == "WRONG!" else Green
            screen.blit(self.fonts[1].render(self.message, True, color), (100, 250))
        elif self.completed:
            screen.blit(self.fonts[1].render(f"Safe Wire: {self.safe_wire}", True, Green), (150, 280))
        elif self.showing:
            if self.flash_on and self.index < len(self.sequence):
                screen.blit(self.fonts[0].render(self.sequence[self.index], True, Green), (300, 240))
        else:
            screen.blit(self.fonts[2].render("Repeat with W A S D", True, White), (200, 120))
            screen.blit(self.fonts[1].render(" ".join(self.player_input), True, (255, 255, 0)), (250, 250))

#------------------------------------------------------------------------------#
#------------------------------# Final Puzzle #--------------------------------#
#------------------------------------------------------------------------------#
class WireCutPuzzle(Puzzle):
    def __init__(self):
        super().__init__(4)
        self.font = pygame.font.SysFont(None, 48)
        self.start()
    def start(self):
        super().start()
        self.candidates = random.sample(Colors, 2)
        self.safe_wire = random.choice(self.candidates)
        other = next(wire for wire in self.candidates if wire != self.safe_wire)
        self.hint_wire = self.safe_wire if random.random() < 0.75 else other
#------------------# Win/Lose Commands ##------------------#
    def update(self, wire_color=None):
        if self.completed or self.state["Failed"]:
            return self.completed
        if wire_color not in self.candidates:
            return False
        if wire_color == self.safe_wire:
            self.completed = self.state["Solved"] = True
            self.state["WireClue"] = self.safe_wire
        else:
            self.state["Failed"] = True
        return self.completed
#------------------# Make PyGame Screen ##------------------#
    def draw(self):
        screen.fill(Black)
        lines = ["Choose a wire: press 1 or 2", f"1: {self.candidates[0]}",
                 f"2: {self.candidates[1]}", f"Hint favors: {self.hint_wire}"]
        if self.completed:
            lines.append("Safe wire! Bomb defused.")
        elif self.state["Failed"]:
            lines.append("Wrong wire! Bomb failed.")
        for i, line in enumerate(lines):
            color = Color_RGB.get(self.candidates[i - 1], White) if i in (1, 2) else White
            screen.blit(self.font.render(line, True, color), (60, 160 + i * 65))


#------------------------------------------------------------------------------#
#----------------------------# Will Need Changing #----------------------------#
#------------------------------------------------------------------------------#
#------------------# PROTOTYPE ONLY: F1-F4 select puzzles for keyboard testing
#------------------# Later, QuadrantManager should choose the active puzzle
puzzles = {1: MazePuzzle(), 2: BinaryPuzzle(), 3: MemoryPuzzle(), 4: WireCutPuzzle()}
active_id = 1
running = True

while running:
    puzzle = puzzles[active_id]

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
        elif event.type == pygame.KEYDOWN:
#------------------#PROTOTYPE ONLY: replace F1-F4 with the active quadrant
            if event.key in (pygame.K_F1, pygame.K_F2, pygame.K_F3, pygame.K_F4):
                active_id = event.key - pygame.K_F1 + 1
                puzzles[active_id].start()
#------------------# PROTOTYPE ONLY: replace WASD with a physical direction-switch, press and the confirmed keypad distance. Call update(direction, distance)
            elif active_id == 1:
                moves = {pygame.K_w: "N", pygame.K_s: "S", pygame.K_a: "W", pygame.K_d: "E"}
                if event.key in moves:
                    puzzle.update(moves[event.key], 1)
#------------------# PROTOTYPE ONLY: replace keys 1-4 and Enter with the physical switch states. Send the four 0/1 values to update(switch_states)
            elif active_id == 2:
                if pygame.K_1 <= event.key <= pygame.K_4:
                    puzzle.switches[event.key - pygame.K_1] = not puzzle.switches[event.key - pygame.K_1]
                elif event.key == pygame.K_RETURN:
                    puzzle.update(puzzle.switches)
#------------------# PROTOTYPE ONLY: replace WASD with one physical direction-switch press per answer. Send its direction to update(direction).
            elif active_id == 3:
                moves = {pygame.K_w: "N", pygame.K_s: "S", pygame.K_a: "W", pygame.K_d: "E"}
                if event.key in moves:
                    puzzle.update(moves[event.key])
#------------------# PROTOTYPE ONLY: replace keys 1-2 with the physical wire selection. Send the selected color to update(wire_color)
            elif active_id == 4:
                if event.key in (pygame.K_1, pygame.K_2):
                    puzzle.update(puzzle.candidates[event.key - pygame.K_1])
#------------------# Memory uses this each frame for its sequence flash timing #------------------#
    if active_id == 3:
        puzzle.update()

    puzzle.draw()
    pygame.display.flip()
    clock.tick(60)

pygame.quit()
