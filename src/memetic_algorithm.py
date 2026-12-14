# # Algorithm 3: Memetic algorithm (report Section 3.5)
#
# The MA is the GA from `genetic_algorithm.py` plus one step: every child goes through
# `LOCAL_SEARCH(child, k)` before it joins the next generation.
#
# `LOCAL_SEARCH` is a hill-climbing loop:
#
# | Hill climbing | KenKen `local_search` |
# |---|---|
# | the next states | `grid_moves(grid)`: swap a **bad** cell with another free cell of the same row |
# | the heuristic: smaller is better | `cost(puzzle, grid)`: smaller is better, 0 = solved |
# | keep the best next state | keep the best next state |
# | stop when no next state is strictly better | stop when no next state is strictly better |
#
# The one addition is `k`, the largest number of moves, so a call cannot use up the whole budget.
#
# **Speed.** A swap inside row `r` only changes two columns and at most two cages, so `local_search`
# tries each swap in place and re-checks just those (`swap_cost`), instead of copying the grid and
# running the full `cost()` again. It picks exactly the same moves as before, about 10 times faster.
#
# **Possible digits.** Like the GA, the MA only uses the digits `cell_domains` allows in each cell:
# a swap that would put a digit where it cannot go is not a next state.
#
# **Restarts.** `solve_ma` runs the MA with `patience = 5`: after 5 generations without improvement it
# starts again with a new seed, until the puzzle is solved or the 60 s are used up.
# A bad cell is a free cell in a violated cage or with a digit repeated in its column; swapping inside a
# row keeps every row a permutation, just like the GA's mutation.
# Every cost() call counts as one evaluation against `E_max`.

import random
import time
from kenken_puzzle import check, cage_ok, cost, PUZZLE_4, SOLUTION_4, BROKEN_4
from genetic_algorithm import (fixed_cells, free_columns, random_grid, swap_mutation, grid_mutate,
                               can_swap, kenken_fitness, kenken_ga, with_restarts)
from backtracking import cage_index

def bad_cells(puzzle, grid, free_cols):
    """BAD: free cells in a violated cage, and free cells whose digit is repeated in their column."""
    n, cages = puzzle
    free = set()
    for r in range(n):
        for c in free_cols[r]:
            free.add((r, c))
    bad = []
    for cells, op, target in cages:
        values = [grid[r][c] for r, c in cells]
        if not cage_ok(values, op, target):
            for cell in cells:
                if cell in free and cell not in bad:
                    bad.append(cell)
    for c in range(n):
        column = [grid[r][c] for r in range(n)]
        for r in range(n):
            if column.count(grid[r][c]) > 1 and (r, c) in free and (r, c) not in bad:
                bad.append((r, c))
    return bad


def grid_moves(puzzle, grid, free_cols):
    """The next states of a grid: swap a bad cell with another free cell in its row."""
    moves = []
    seen = set()
    for r, c in bad_cells(puzzle, grid, free_cols):
        for c2 in free_cols[r]:
            pair = (r, min(c, c2), max(c, c2))
            if c2 == c or pair in seen:
                continue                                   # the same swap only once
            seen.add(pair)
            nxt = [row[:] for row in grid]
            nxt[r] = swap_mutation(nxt[r], c, c2)
            moves.append(nxt)
    return moves


def part_cost(puzzle, grid, cols, cage_ids):
    """The part of cost() that comes from the columns `cols` and the cages `cage_ids`."""
    n, cages = puzzle
    total = 0
    for c in cols:
        column = [grid[r][c] for r in range(n)]
        total = total + (n - len(set(column)))
    for k in cage_ids:
        cells, op, target = cages[k]
        if not cage_ok([grid[r][c] for r, c in cells], op, target):
            total = total + 1
    return total


def swap_cost(puzzle, cage_of, grid, current_cost, r, c, c2):
    """cost() of the grid after swapping (r, c) and (r, c2), found by re-checking only what changes.
    The grid is swapped, checked and swapped back, so it is unchanged afterwards."""
    ids = {cage_of[(r, c)], cage_of[(r, c2)]}
    before = part_cost(puzzle, grid, (c, c2), ids)
    grid[r][c], grid[r][c2] = grid[r][c2], grid[r][c]
    after = part_cost(puzzle, grid, (c, c2), ids)
    grid[r][c], grid[r][c2] = grid[r][c2], grid[r][c]
    return current_cost - before + after


def local_search(puzzle, grid, free_cols, k, allowed=None):
    """Report Algorithm 3: hill climbing, at most k moves.

    The next states are the swaps of grid_moves. Move to the best one while it is strictly
    better than the current grid. With `allowed`, swaps that break it are skipped. Returns (the grid where it stopped, its cost, number of evaluations).
    """
    cage_of = cage_index(puzzle)
    current = [row[:] for row in grid]
    current_cost = cost(puzzle, current)
    evaluations = 1
    for _ in range(k):
        best, best_cost = None, None
        seen = set()
        for r, c in bad_cells(puzzle, current, free_cols):
            for c2 in free_cols[r]:
                pair = (r, min(c, c2), max(c, c2))
                if c2 == c or pair in seen:
                    continue                               # the same swap only once
                seen.add(pair)
                if not can_swap(current, allowed, r, c, c2):
                    continue                               # a digit would go where it cannot be
                nxt_cost = swap_cost(puzzle, cage_of, current, current_cost, r, c, c2)
                evaluations = evaluations + 1
                if best is None or nxt_cost < best_cost:
                    best, best_cost = (r, c, c2), nxt_cost
        if best is None or best_cost >= current_cost:
            break                                          # no next state is better: stop
        r, c, c2 = best
        current[r] = swap_mutation(current[r], c, c2)      # move to the best next state
        current_cost = best_cost
    return current, current_cost, evaluations


def kenken_ma(puzzle, k=10, **settings):
    """The memetic algorithm = the GA with LOCAL_SEARCH(child, k) on every child.
    It keeps the first GA settings: 200 grids, plain cost, mutation grid_mutate with rate 0.2."""
    settings.setdefault("pop_size", 200)
    settings.setdefault("mutation_rate", 0.2)
    settings.setdefault("fitness", kenken_fitness)
    settings.setdefault("mutate", grid_mutate)
    return kenken_ga(puzzle, local_search=local_search, local_search_steps=k, **settings)


MA_PATIENCE = 5       # MA: restart after 5 generations without improvement


def solve_ma(puzzle, seed=0, max_seconds=60, on_step=None, k=10, clock=time.time):
    """The MA with restarts, as used by the GUI and the experiments."""
    return with_restarts(kenken_ma, puzzle, MA_PATIENCE, max_seconds, seed, on_step, clock, k=k)

if __name__ == "__main__":
    rng = random.Random(0)
    fixed = fixed_cells(PUZZLE_4)
    free_cols = free_columns(PUZZLE_4, fixed)
    check("no bad cells in the solution", bad_cells(PUZZLE_4, SOLUTION_4, free_cols), [])
    check("bad cells of the broken grid: the cells with a repeated digit in their column",
          sorted(bad_cells(PUZZLE_4, BROKEN_4, free_cols)), [(0, 1), (1, 2), (2, 1), (2, 2)])
    check("the solution has no next states", grid_moves(PUZZLE_4, SOLUTION_4, free_cols), [])
    fixed_back, back_cost, used = local_search(PUZZLE_4, BROKEN_4, free_cols, 10)
    check("hill climbing repairs the broken grid in one move", (fixed_back, back_cost), (SOLUTION_4, 0))
    g = random_grid(PUZZLE_4, fixed, rng)
    g_copy = [row[:] for row in g]
    better, better_cost, used = local_search(PUZZLE_4, g, free_cols, 10)
    check("local search never makes the cost worse", better_cost <= cost(PUZZLE_4, g), True)
    check("local search keeps the rows and the fixed cells",
          all(sorted(row) == [1, 2, 3, 4] for row in better) and better[3][1] == 3 and better[3][2] == 4, True)
    check("local search returns the true cost", better_cost, cost(PUZZLE_4, better))
    check("local search does not change its input", g == g_copy, True)
    same = True
    for _ in range(200):
        g = random_grid(PUZZLE_4, fixed, rng)
        for nxt in grid_moves(PUZZLE_4, g, free_cols):
            r = [i for i in range(4) if nxt[i] != g[i]][0]
            c, c2 = [j for j in range(4) if nxt[r][j] != g[r][j]]
            same = same and swap_cost(PUZZLE_4, cage_index(PUZZLE_4), g, cost(PUZZLE_4, g), r, c, c2) == cost(PUZZLE_4, nxt)
    check("swap_cost gives the same cost as cost() for every move", same, True)

if __name__ == "__main__":
    import matplotlib.pyplot as plt
    from KenKen_exp.generator import generate_puzzle

    ma = kenken_ma(PUZZLE_4, seed=0)
    check("MA solves the 4x4", ma["solved"], True)
    print("MA 4x4:", ma["generations"], "generations,", ma["evaluations"], "evaluations,", ma["stop_reason"])

    PUZZLE_6, SOLUTION_6 = generate_puzzle(6, random.Random(1))
    from genetic_algorithm import solve_ga
    ga6 = solve_ga(PUZZLE_6, seed=0, max_seconds=20)
    ma6 = solve_ma(PUZZLE_6, seed=0, max_seconds=20)
    print("6x6 GA: best cost", ga6["best_cost"], "|", round(ga6["seconds"], 1), "s |", ga6["stop_reason"])
    print("6x6 MA: best cost", ma6["best_cost"], "|", round(ma6["seconds"], 1), "s |", ma6["stop_reason"])

    plt.figure(figsize=(7, 3))
    plt.plot(ga6["history"], label="GA")
    plt.plot(ma6["history"], label="MA")
    plt.xlabel("generation"); plt.ylabel("best cost"); plt.title("6x6 puzzle"); plt.legend()
    plt.show()
