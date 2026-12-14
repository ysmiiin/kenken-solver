# # Algorithm 1: Backtracking (report Section 3.2)
#
# Backtracking on a KenKen grid:
#
# | Step | KenKen |
# |---|---|
# | a state | a grid where `index` cells are filled |
# | choose | write a digit into the empty cell with the fewest digits that still fit |
# | explore | fill the next cell |
# | un-choose | write 0 back into the cell |
# | skip a bad choice | skip a digit that breaks a row, column or cage rule |
# | dead end | no digit fits this cell |
#
# **Which cell next.** The search does not fill the cells row by row. Each time, it picks the empty cell with
# the fewest digits that still fit, and tries only those digits. A cell with no digit left is a dead end at once.
# Row by row, some 8x8 and 9x9 puzzles were not solved in 60 s; with this choice every test puzzle up to 9x9
# is solved in a few seconds.
#
# Two small additions:
#
# 1. **Counting with a limit.** `solve` stops at the first solution (`limit = 1`); `unique` keeps going
#    until it finds a second one (`limit = 2`) to tell a puzzle with one solution from one with many.
# 2. **A time limit.** A run that reaches it returns `"unknown"`, never `"unique"`: it means
#    "the search did not finish", not "there is no solution".
#
# Uses the puzzle model from `kenken_puzzle.py`.

import time
from kenken_puzzle import check, cage_ok, is_solution, show_grid, PUZZLE_4

# ## The rule check after each choice
#
# A digit may stay in cell `(r, c)` only if
#
# - it is not already in row `r` or column `c`, and
# - its cage can still be right: a full cage must give its target (`cage_ok`). A partly filled cage must
#   still be able to reach it: for `+` the target must be between "the sum so far + 1 per empty cell" and
#   "the sum so far + n per empty cell", for `*` the product so far must divide the target and be able to
#   grow to it, and for `-` and `/` the first digit must have a partner between 1 and n.

def partial_ok(values, op, target, size, n):
    """Can a partly filled cage (size cells, digits 1..n) still reach its target?"""
    empty = size - len(values)
    if op == "+":
        return sum(values) + empty <= target <= sum(values) + empty * n
    if op == "*":
        product = 1
        for v in values:
            product = product * v
        return target % product == 0 and product * n ** empty >= target
    if op == "-":                                 # a partner d - target or d + target must exist
        d = values[0]
        return d - target >= 1 or d + target <= n
    if op == "/":                                 # a partner d / target or d * target must exist
        d = values[0]
        return d % target == 0 or d * target <= n
    return True


def cage_index(puzzle):
    """dict: cell -> number of the cage that contains it."""
    cage_of = {}
    cages = puzzle[1]
    for k in range(len(cages)):
        for cell in cages[k][0]:
            cage_of[cell] = k
    return cage_of


def fits(puzzle, cage_of, grid, r, c):
    """True if the digit just written in (r, c) breaks no row, column or cage rule."""
    n, cages = puzzle
    d = grid[r][c]
    for i in range(n):
        if i != c and grid[r][i] == d:            # same row
            return False
        if i != r and grid[i][c] == d:            # same column
            return False
    cells, op, target = cages[cage_of[(r, c)]]
    values = [grid[rr][cc] for rr, cc in cells if grid[rr][cc] != 0]
    if len(values) == len(cells):
        return cage_ok(values, op, target)
    return partial_ok(values, op, target, len(cells), n)


def digits_that_fit(puzzle, cage_of, grid, r, c):
    """The digits that can go into the empty cell (r, c) right now."""
    n = puzzle[0]
    result = []
    for d in range(1, n + 1):
        grid[r][c] = d
        if fits(puzzle, cage_of, grid, r, c):
            result.append(d)
    grid[r][c] = 0
    return result


def choose_cell(puzzle, cage_of, grid):
    """The empty cell with the fewest digits that fit, and those digits.
    Stops early at a cell with no digit: that state is a dead end."""
    n = puzzle[0]
    best = None
    for r in range(n):
        for c in range(n):
            if grid[r][c] == 0:
                digits = digits_that_fit(puzzle, cage_of, grid, r, c)
                if best is None or len(digits) < len(best[2]):
                    best = (r, c, digits)
                    if len(digits) == 0:
                        return best
    return best

if __name__ == "__main__":
    cage_of = cage_index(PUZZLE_4)
    g = [[1, 2, 3, 0], [0, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]]
    check("1 2 3 in row 1: the 3 fits (2 x 3 = 6)", fits(PUZZLE_4, cage_of, g, 0, 2), True)
    g[0][3] = 3
    check("a second 3 in row 1 does not fit", fits(PUZZLE_4, cage_of, g, 0, 3), False)
    check("partial + cage: 2 + 3 and one more cell can make 6", partial_ok([2, 3], "+", 6, 3, 4), True)
    check("partial + cage: 1 + 1 and one more cell cannot make 9", partial_ok([1, 1], "+", 9, 3, 4), False)
    check("partial * cage: 5 does not divide 24", partial_ok([5], "*", 24, 2, 6), False)
    check("partial - cage: 2 has no partner 3 away in 1..4", partial_ok([2], "-", 3, 2, 4), False)
    check("partial / cage: 3 has partner 6 in 1..6", partial_ok([3], "/", 2, 2, 6), True)
    g[0][3] = 0
    check("after 1 2 3 only 4 fits in cell (0, 3)", digits_that_fit(PUZZLE_4, cage_of, g, 0, 3), [4])
    check("the cell with the fewest digits is (0, 3)", choose_cell(PUZZLE_4, cage_of, g), (0, 3, [4]))

# ## Backtracking (report Algorithm 1)

def backtrack(puzzle, cage_of, grid, index, limit, info):
    """Backtracking: choose, explore, un-choose, one cell at a time.

    index: the number of cells already filled. The next cell is the one choose_cell picks.
    info:  dict that keeps the first solution, the number of nodes and the deadline.
    Returns the number of solutions found below this node (at most `limit`).
    """
    n = puzzle[0]
    if info["clock"]() > info["deadline"]:
        info["timed_out"] = True
        return 0
    info["nodes"] = info["nodes"] + 1
    if info["on_step"] is not None:                       # optional: lets the GUI animate
        info["on_step"](grid, info["nodes"])

    if index == n * n:                                    # every cell is filled: a solution
        if info["solution"] is None:
            info["solution"] = [row[:] for row in grid]
        return 1

    r, c, digits = choose_cell(puzzle, cage_of, grid)
    found = 0
    for d in digits:                                  # only digits that fit (none: dead end)
        grid[r][c] = d                                                    # choose
        found = found + backtrack(puzzle, cage_of, grid, index + 1,
                                  limit - found, info)                    # explore
        grid[r][c] = 0                                                    # un-choose
        if found >= limit or info["timed_out"]:
            return found                                                  # early stop
    return found                                                          # dead end if 0


def backtracking_search(puzzle, limit=1, time_limit=60, on_step=None, clock=time.time):
    """Run backtrack on an empty grid. Returns a dict with the result and the numbers we report.
    clock tells the time (the GUI passes one that stops while it animates)."""
    n = puzzle[0]
    grid = [[0] * n for _ in range(n)]
    start = clock()
    info = {"solution": None, "nodes": 0, "deadline": start + time_limit,
            "timed_out": False, "on_step": on_step, "clock": clock}
    found = backtrack(puzzle, cage_index(puzzle), grid, 0, limit, info)
    return {"found": found, "solution": info["solution"], "nodes": info["nodes"],
            "seconds": clock() - start, "timed_out": info["timed_out"]}


def solve(puzzle, time_limit=60, on_step=None, clock=time.time):
    """SOLVE(puzzle): stop at the first solution. on_step(grid, nodes) is optional (used by the GUI)."""
    return backtracking_search(puzzle, 1, time_limit, on_step, clock)


def unique(puzzle, time_limit=60, on_step=None):
    """UNIQUE(puzzle): 'unique', 'not unique', 'no solution' or 'unknown' (time limit reached).
    on_step(grid, nodes) is optional: the GUI uses it to stop the search."""
    result = backtracking_search(puzzle, 2, time_limit, on_step)
    if result["timed_out"]:
        return "unknown"
    if result["found"] == 1:
        return "unique"
    if result["found"] == 2:
        return "not unique"
    return "no solution"

if __name__ == "__main__":
    result = solve(PUZZLE_4)
    print("nodes:", result["nodes"], "| seconds:", round(result["seconds"], 4))
    show_grid(result["solution"])
    check("backtracking finds a solution of the 4x4", is_solution(PUZZLE_4, result["solution"]), True)
    check("PUZZLE_4 has exactly one solution", unique(PUZZLE_4), "unique")

    IMPOSSIBLE = (2, [([(0, 0), (0, 1)], "+", 3), ([(1, 0)], "=", 1), ([(1, 1)], "=", 1)])
    check("a puzzle with no solution", unique(IMPOSSIBLE), "no solution")
    OPEN_2 = (2, [([(0, 0), (0, 1), (1, 0), (1, 1)], "+", 6)])
    check("a puzzle with two solutions", unique(OPEN_2), "not unique")
