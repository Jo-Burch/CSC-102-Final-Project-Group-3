# Jo — Puzzle Developer (Quadrants 1–4)
#	Core Responsibilities
#		Build all four quadrant puzzles
#		Ensure each puzzle follows the same interface
#		Implement puzzle logic and state tracking
#    Specific Tasks
#		Write Puzzle class
#		Implement start(), update(), reset()
#	Create logic for:
#		Quadrant 1 puzzle
#		Quadrant 2 puzzle
#		Quadrant 3 puzzle
#		Quadrant 4 puzzle
#		Maintain puzzle state dictionaries
#		Ensure each puzzle returns True when solved
#		Balance difficulty across puzzles

#---# Will need to Change to fit our Bomb (from bomb_phases from prof)#---#
from bomb_configs import *
from tkinter import *
import tkinter
from threading import Thread
from time import sleep
import os
import sys

class Puzzle:
    def __init__(self, puzzle_id):
        self.puzzle_id = puzzle_id
        self.completed = False
        self.progress = 0
        self.state = {"Progress": 0. "Solved": False}
        
    def start(self):
        self.completed = False
        self.progress = 0
        self.state["Progress"] = 0
        self.state["Solved"] = False
    def update(self, value):
        self.state["Progress"] += value
        self.check_solution() 
        
    def check_solution(self):
        pass
    def is_complete(self):
        return self.completed
    def reset(self):
        self.start()

#------------------------------------------------------------#
class Q1_Puzzle(Puzzle):

    def __init__(self):
        super().__init__(1)

        self.start_pos = (0, 0)
        self.end_pos = (7, 7)

        self.player_pos = self.start_pos

        self.correct_wire = "Green"

        self.walls = {
            (1, 0),
            (1, 1),
            (1, 2),
            (3, 4),
            (4, 4)
        }

    def move(self, direction, distance):

        x, y = self.player_pos

        if direction == "N":
            y -= distance

        elif direction == "S":
            y += distance

        elif direction == "E":
            x += distance

        elif direction == "W":
            x -= distance

        new_pos = (x, y)

        if new_pos in self.walls:
            self.player_pos = self.start_pos
            print("Hit wall. Reset.")

        else:
            self.player_pos = new_pos

        self.check_solution()

    def check_solution(self):

        if self.player_pos == self.end_pos:
            self.completed = True

            return self.correct_wire

        return None
