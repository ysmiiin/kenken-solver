# %% [markdown]
# # Algorithm 4: Memetic algorithm (report Section 3.5)
#
# **Owner: Rahma Hamada** | Lab it follows: Lab 5 `hill_climbing`, run inside the Lab 7 GA
#
# The MA is the GA from `genetic_algorithm.py` plus one step: every child goes through `LOCAL_SEARCH(child, k)`
# before it joins the next generation. `LOCAL_SEARCH` is the Lab 5 `hill_climbing` loop with two changes from the report:
#
# - the move is a swap of a **bad** cell (in a violated cage, or with a digit repeated in its column) with
#   another free cell of the same row, so the row rule is never broken;
# - a move is kept if its cost is **smaller or equal** (Lab 5 keeps only strictly better moves), so the search
#   can walk across flat parts of the landscape.
#
# A call makes at most `k + 1` cost() evaluations, and all of them count against `E_max`.

# %%
import random
from kenken_puzzle import check, cage_ok, cost, PUZZLE_4, SOLUTION_4, BROKEN_4
from genetic_algorithm import fixed_cells, free_columns, random_grid, swap_mutation, kenken_ga

# %%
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


def local_search(puzzle, grid, free_cols, k, rng):
    """Report Algorithm 4: hill climbing (Lab 5) with k swap attempts, keeping cost <= current.

    Returns (best grid, its cost, number of cost() evaluations used).
    """
    best = grid
    best_cost = cost(puzzle, best)
    evaluations = 1
    for _ in range(k):
        bad = bad_cells(puzzle, best, free_cols)
        if len(bad) == 0:
            break                                        # cost is 0
        r, c = rng.choice(bad)
        others = [x for x in free_cols[r] if x != c]
        if len(others) == 0:
            continue                                     # no valid swap in this row
        c2 = rng.choice(others)
        candidate = [row[:] for row in best]
        candidate[r] = swap_mutation(candidate[r], c, c2)
        new_cost = cost(puzzle, candidate)
        evaluations = evaluations + 1
        if new_cost <= best_cost:                        # accept equal cost too
            best, best_cost = candidate, new_cost
    return best, best_cost, evaluations


def kenken_ma(puzzle, k=10, **settings):
    """The memetic algorithm = the GA with LOCAL_SEARCH(child, k) on every child."""
    return kenken_ga(puzzle, local_search=local_search, local_search_steps=k, **settings)

# %%
if __name__ == "__main__":
    rng = random.Random(0)
    fixed = fixed_cells(PUZZLE_4)
    free_cols = free_columns(PUZZLE_4, fixed)
    check("no bad cells in the solution", bad_cells(PUZZLE_4, SOLUTION_4, free_cols), [])
    check("bad cells of the broken grid: the cells with a repeated digit in their column",
          sorted(bad_cells(PUZZLE_4, BROKEN_4, free_cols)), [(0, 1), (1, 2), (2, 1), (2, 2)])
    g = random_grid(PUZZLE_4, fixed, rng)
    better, better_cost, used = local_search(PUZZLE_4, g, free_cols, 10, rng)
    check("local search never makes the cost worse", better_cost <= cost(PUZZLE_4, g), True)
    check("local search uses at most k + 1 evaluations", used <= 11, True)
    check("local search keeps the rows and the fixed cells",
          all(sorted(row) == [1, 2, 3, 4] for row in better) and better[3][1] == 3 and better[3][2] == 4, True)

# %%
if __name__ == "__main__":
    import matplotlib.pyplot as plt
    from generator import generate_puzzle

    ma = kenken_ma(PUZZLE_4, seed=0)
    check("MA solves the 4x4", ma["solved"], True)
    print("MA 4x4:", ma["generations"], "generations,", ma["evaluations"], "evaluations,", ma["stop_reason"])

    PUZZLE_6, SOLUTION_6 = generate_puzzle(6, random.Random(1))
    ga6 = kenken_ga(PUZZLE_6, seed=0, max_seconds=20)
    ma6 = kenken_ma(PUZZLE_6, seed=0, max_seconds=20)
    print("6x6 GA: best cost", ga6["best_cost"], "|", ga6["evaluations"], "evaluations |", ga6["stop_reason"])
    print("6x6 MA: best cost", ma6["best_cost"], "|", ma6["evaluations"], "evaluations |", ma6["stop_reason"])

    plt.figure(figsize=(7, 3))
    plt.plot(ga6["history"], label="GA")
    plt.plot(ma6["history"], label="MA")
    plt.xlabel("generation"); plt.ylabel("best cost"); plt.title("6x6 puzzle"); plt.legend()
    plt.show()
