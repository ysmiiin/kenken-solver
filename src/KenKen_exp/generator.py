# # Puzzle generator (report Section 4.1)
#
# Uses `unique` from `backtracking.py`.
#
# 1. Make a random Latin square: the cyclic square `(r + c) % n + 1`, then shuffle its rows, its columns and its digits.
# 2. Cut it into random connected cages of at most 4 cells.
# 3. Give each cage an operation: 1 cell `=`; 2 cells `+`, `-`, `*` or `/` (only if it divides); 3 or 4 cells `+` or `*`.
# 4. Keep the puzzle only if `unique(puzzle)` says `"unique"`.

import os
import random
import sys

# The solver files are one folder up, in src: add it so this file can also be run directly.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kenken_puzzle import check, is_solution, show_grid
from backtracking import unique

def random_latin_square(n, rng):
    """A random Latin square: shuffle the rows, columns and digits of the cyclic square."""
    square = [[(r + c) % n + 1 for c in range(n)] for r in range(n)]
    rng.shuffle(square)                                   # rows
    cols = list(range(n))
    rng.shuffle(cols)
    digits = list(range(1, n + 1))
    rng.shuffle(digits)
    return [[digits[row[c] - 1] for c in cols] for row in square]


def random_cages(n, rng, max_size=4):
    """Cut the grid into connected groups of 1..max_size cells."""
    free = set((r, c) for r in range(n) for c in range(n))
    groups = []
    for r in range(n):
        for c in range(n):
            if (r, c) not in free:
                continue
            size = rng.randint(1, max_size)
            cells = [(r, c)]
            free.remove((r, c))
            while len(cells) < size:
                options = []
                for cr, cc in cells:
                    for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
                        nxt = (cr + dr, cc + dc)
                        if nxt in free and nxt not in options:
                            options.append(nxt)
                if len(options) == 0:
                    break
                nxt = rng.choice(options)
                cells.append(nxt)
                free.remove(nxt)
            groups.append(cells)
    return groups


def choose_operation(values, rng):
    """Pick an operation for a cage holding `values`, and compute its target."""
    if len(values) == 1:
        return "=", values[0]
    if len(values) == 2:
        big, small = max(values), min(values)
        options = ["+", "-", "*"]
        if big % small == 0:
            options.append("/")
        op = rng.choice(options)
        if op == "-":
            return "-", big - small
        if op == "/":
            return "/", big // small
    else:
        op = rng.choice(["+", "*"])
    if op == "+":
        return "+", sum(values)
    product = 1
    for v in values:
        product = product * v
    return "*", product


def generate_puzzle(n, rng, max_size=4, time_limit=60, max_tries=1000, on_step=None):
    """A random puzzle with exactly one solution. Returns (puzzle, solution).
    on_step is optional and passed on to unique(): the GUI uses it to stop the generator."""
    for _ in range(max_tries):
        solution = random_latin_square(n, rng)
        cages = []
        for cells in random_cages(n, rng, max_size):
            values = [solution[r][c] for r, c in cells]
            op, target = choose_operation(values, rng)
            cages.append((cells, op, target))
        puzzle = (n, cages)
        if unique(puzzle, time_limit, on_step) == "unique":
            return puzzle, solution
    return None, None

if __name__ == "__main__":
    rng = random.Random(0)
    square = random_latin_square(6, rng)
    check("random Latin square: rows are permutations",
          all(sorted(row) == list(range(1, 7)) for row in square), True)
    check("random Latin square: columns are permutations",
          all(sorted(square[r][c] for r in range(6)) == list(range(1, 7)) for c in range(6)), True)

    PUZZLE_6, SOLUTION_6 = generate_puzzle(6, random.Random(1))
    check("the generated 6x6 has its own solution", is_solution(PUZZLE_6, SOLUTION_6), True)
    check("the generated 6x6 is unique", unique(PUZZLE_6), "unique")
    check("no cage is larger than 4 cells", max(len(cells) for cells, op, target in PUZZLE_6[1]) <= 4, True)
    print(len(PUZZLE_6[1]), "cages")
    show_grid(SOLUTION_6)
