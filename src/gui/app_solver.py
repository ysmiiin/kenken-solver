"""Connects app.py to our three solver files.

app.py calls   solve(p, seed=..., time_limit=..., on_step=...)   with a Puzzle object
from puzzle.py and gets back a dict with:
    grid, solved, time, steps, evals, cost, history, stop_reason

clock is optional: the function the solver reads the time from. The GUI passes one that stops
while it pauses to animate, so the pauses never use up the time limit.

on_step(grid, step, cost) is optional. The GUI uses it to animate the board:
    Backtracking -> called at every node  (step = nodes so far, cost = None)
    GA / MA      -> called every generation (step = generation, cost = best cost)

Our solvers take a puzzle as a tuple (n, cages) and return their own dicts,
so each function below converts the puzzle in, runs the solver, and converts the result out.
"""

import time
from backtracking import solve as backtracking_solve
from genetic_algorithm import solve_ga as ga_with_restarts
from memetic_algorithm import solve_ma as ma_with_restarts
from kenken_puzzle import cost


def to_tuple(p):
    """Puzzle object (puzzle.py) -> (n, cages) tuple (kenken_puzzle.py)."""
    cages = []
    for cage in p.cages:
        cages.append((list(cage.cells), cage.op, cage.target))
    return (p.n, cages)


def solve_backtracking(p, seed=1, time_limit=60, on_step=None, clock=time.time):
    """Backtracking (Algorithm 1). The seed is not used: backtracking is deterministic."""
    step = None
    if on_step is not None:
        step = lambda grid, nodes: on_step(grid, nodes, None)
    result = backtracking_solve(to_tuple(p), time_limit=time_limit, on_step=step, clock=clock)
    grid = result["solution"]
    solved = grid is not None
    if grid is None:                                  # no solution or time limit reached
        grid = [[0] * p.n for _ in range(p.n)]
    if solved:
        reason = "solved"
    elif result["timed_out"]:
        reason = "time limit"
    else:
        reason = "no solution"
    return {"grid": grid, "solved": solved, "time": result["seconds"],
            "steps": result["nodes"], "evals": "", "cost": 0 if solved else None,
            "history": [], "stop_reason": reason}


def _from_ga(result, puzzle):
    """Turn a GA / MA result into the dict the GUI expects (grid, solved, time, steps, ...)."""
    return {"grid": result["best"], "solved": result["solved"],
            "time": result["seconds"], "steps": result["generations"],
            "evals": result["evaluations"], "cost": cost(puzzle, result["best"]),
            "history": result["history"], "stop_reason": result["stop_reason"]}


def solve_ga(p, seed=1, time_limit=60, on_step=None, clock=time.time):
    """Genetic algorithm (Algorithm 2), restarted with a new seed when it gets stuck."""
    puzzle = to_tuple(p)
    result = ga_with_restarts(puzzle, seed=seed, max_seconds=time_limit, on_step=on_step, clock=clock)
    return _from_ga(result, puzzle)


def solve_ma(p, seed=1, time_limit=60, on_step=None, clock=time.time):
    """Memetic algorithm (Algorithm 3), k = 10, restarted with a new seed when it gets stuck."""
    puzzle = to_tuple(p)
    result = ma_with_restarts(puzzle, seed=seed, max_seconds=time_limit, on_step=on_step, clock=clock)
    return _from_ga(result, puzzle)
