!!!!!!!!!!!!NOT FINISHED!!!!!!!!! Taking a break!
#------------------------------------------------------------------------------#
#---------------------------------# Imports #----------------------------------#
#------------------------------------------------------------------------------#
import pygame
import random

pygame.init()

TILE_SIZE, MAZE_WIDTH, MAZE_HEIGHT = 32, 21, 21
SCREEN_WIDTH, SCREEN_HEIGHT = MAZE_WIDTH * TILE_SIZE, MAZE_HEIGHT * TILE_SIZE
WHITE, BLACK = (240, 240, 240), (30, 30, 30)
BLUE, GREEN, RED = (50, 100, 255), (50, 255, 50), (255, 50, 50)
COLORS = ["Red", "Blue", "Green", "Yellow", "White"]

screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
pygame.display.set_caption("Bomb Maze Puzzle")
clock = pygame.time.Clock()


class Puzzle:
    def __init__(self, puzzle_id):
        self.puzzle_id = puzzle_id
        self.state = {"Progress": 0, "Solved": False, "WireClue": None}
        self.start()

    def start(self):
        self.completed = False
        self.progress = 0
        self.state.update(Progress=0, Solved=False, WireClue=None)

    def update(self, value=None):
        return self.completed

    def check_solution(self):
        return self.completed

    def is_complete(self):
        return self.completed

    def reset(self):
        self.start()


class MazePuzzle(Puzzle):
    WALL, OPEN = 1, 0

    def __init__(self):
        super().__init__(1)
        self.start_x = self.start_y = 1
        self.exit_x, self.exit_y = MAZE_WIDTH - 2, MAZE_HEIGHT - 2
        self.safe_wire = random.choice(COLORS)
        self.maze = self.generate_maze()
        self.reset_player()

    def generate_maze(self):
        maze = [[self.WALL] * MAZE_WIDTH for _ in range(MAZE_HEIGHT)]
        maze[1][1] = self.OPEN
        stack = [(1, 1)]
        directions = [(2, 0), (-2, 0), (0, 2), (0, -2)]

        while stack:
            x, y = stack[-1]
            neighbors = [(x + dx, y + dy) for dx, dy in directions
                         if 1 <= x + dx < MAZE_WIDTH - 1 and 1 <= y + dy < MAZE_HEIGHT - 1
                         and maze[y + dy][x + dx] == self.WALL]
            if not neighbors:
                stack.pop()
                continue

            nx, ny = random.choice(neighbors)
            maze[(y + ny) // 2][(x + nx) // 2] = self.OPEN
            maze[ny][nx] = self.OPEN
            stack.append((nx, ny))

        maze[self.exit_y][self.exit_x] = self.OPEN
        return maze

    def move_player(self, direction, distance=1):
        dx = ("E" in direction) - ("W" in direction)
        dy = ("S" in direction) - ("N" in direction)
        x, y = self.player_x, self.player_y

        for _ in range(distance):
            x, y = x + dx, y + dy
            if not (0 <= x < MAZE_WIDTH and 0 <= y < MAZE_HEIGHT) or self.maze[y][x] == self.WALL:
                self.reset_player()
                return False

        self.player_x, self.player_y = x, y
        return self.check_solution()

    def reset_player(self):
        self.player_x, self.player_y = self.start_x, self.start_y

    def check_solution(self):
        if (self.player_x, self.player_y) == (self.exit_x, self.exit_y):
            self.completed = self.state["Solved"] = True
            self.state["WireClue"] = self.safe_wire
            print(f"PUZZLE COMPLETE — Wire clue: {self.safe_wire}")
            return True
        return False

    def reset(self):
        super().reset()
        self.reset_player()

    def draw(self):
        screen.fill(BLACK)
        for y, row in enumerate(self.maze):
            for x, tile in enumerate(row):
                if tile == self.OPEN:
                    pygame.draw.rect(screen, WHITE, (x * TILE_SIZE, y * TILE_SIZE, TILE_SIZE, TILE_SIZE))
        pygame.draw.rect(screen, GREEN, (self.exit_x * TILE_SIZE, self.exit_y * TILE_SIZE, TILE_SIZE, TILE_SIZE))
        pygame.draw.rect(screen, BLUE, (self.player_x * TILE_SIZE, self.player_y * TILE_SIZE, TILE_SIZE, TILE_SIZE))


class BinaryPuzzle(Puzzle):
    def __init__(self):
        super().__init__(2)
        self.generate_problem()

    def start(self):
        super().start()
        self.generate_problem()

    def generate_problem(self):
        value = random.randint(0, 15)
        self.hex_value = f"{value:X}"
        self.correct_binary = f"{value:04b}"
        self.state["CurrentHex"] = self.hex_value

    def update(self, switch_states):
        attempt = "".join("1" if switch else "0" for switch in switch_states)
        return self.check_solution(attempt)

    def check_solution(self, attempt):
        if attempt == self.correct_binary:
            self.completed = self.state["Solved"] = True
            self.state["WireClue"] = random.choice(COLORS)
            print(f"CORRECT! Wire clue: {self.state['WireClue']}")
            return True

        print("WRONG!")
        self.generate_problem()
        return False

    def reset(self):
        super().reset()
        self.generate_problem()

    @staticmethod
    def test():
        puzzle = BinaryPuzzle()
        print(f"HEX: {puzzle.hex_value}")
        while not puzzle.completed:
            entry = input("Enter 4 bits: ")
            if len(entry) == 4 and set(entry) <= {"0", "1"}:
                puzzle.update([bit == "1" for bit in entry])


class MemoryPuzzle(Puzzle):
    KEYS = {pygame.K_w: "N", pygame.K_s: "S", pygame.K_a: "W", pygame.K_d: "E"}
    LENGTHS, SPEEDS = [5, 4, 3], [1000, 600, 300]

    def __init__(self):
        super().__init__(3)
        self.fonts = [pygame.font.SysFont(None, size) for size in (150, 60, 40)]
        self.start()

    def start(self):
        super().start()
        self.round = 0
        self.safe_wire = random.choice(COLORS)
        self.message = ""
        self.round_won = False
        self.new_sequence()

    def new_sequence(self):
        self.sequence = [random.choice("NSWE") for _ in range(self.LENGTHS[self.round])]
        self.player_input = []
        self.index = 0
        self.flash_on = self.showing = True
        self.timer = pygame.time.get_ticks()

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

        if value not in self.KEYS.values():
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
                self.message = "CORRECT! NOW FASTER"
            self.message_until = now + 2000

        return self.completed

    def handle_key(self, key):
        return self.update(self.KEYS.get(key))

    def reset(self):
        self.start()

    def draw(self):
        screen.fill(BLACK)
        screen.blit(self.fonts[2].render(f"Round {self.round + 1}", True, WHITE), (20, 20))

        if self.message:
            color = RED if self.message == "WRONG!" else GREEN
            screen.blit(self.fonts[1].render(self.message, True, color), (100, 250))
        elif self.completed:
            screen.blit(self.fonts[1].render(f"Safe Wire: {self.safe_wire}", True, GREEN), (150, 280))
        elif self.showing:
            if self.flash_on and self.index < len(self.sequence):
                screen.blit(self.fonts[0].render(self.sequence[self.index], True, GREEN), (300, 240))
        else:
            screen.blit(self.fonts[2].render("Repeat with W A S D", True, WHITE), (200, 120))
            screen.blit(self.fonts[1].render(" ".join(self.player_input), True, (255, 255, 0)), (250, 250))


maze = MazePuzzle()
running = True

while running:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
        elif event.type == pygame.KEYDOWN:
            moves = {
                pygame.K_w: "N", pygame.K_s: "S", pygame.K_a: "W", pygame.K_d: "E",
                pygame.K_q: "NW", pygame.K_e: "NE", pygame.K_z: "SW", pygame.K_c: "SE"
            }
            if event.key in moves:
                maze.move_player(moves[event.key])

    maze.draw()
    pygame.display.flip()
    clock.tick(60)

pygame.quit()
