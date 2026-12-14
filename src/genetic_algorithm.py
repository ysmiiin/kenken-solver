# # Algorithm 2: Genetic algorithm (report Section 3.3, Table 4)
#
# A generational genetic algorithm with elitism. The KenKen parts:
#
# | GA part | KenKen version |
# |---|---|
# | Individual | a full grid; every row is a permutation of 1..n; cells with only one possible digit are written in and never move |
# | Fitness | `1 / (1 + graded_cost)`, so 1.0 means solved. A wrong cage costs more the further it is from its target |
# | Selection | tournament of 3 |
# | Crossover | one-point crossover on the list of rows: rows above the point from one parent, the rest from the other |
# | Mutation | with probability 0.9: swap a cell whose digit is repeated in its column with another free cell of its row, or (`rectangle_mutate`) swap the same two digits in two rows so every column keeps its digits |
# | Population | 50 grids |
# | Elitism | the best 5% of the population are copied unchanged |
# | Stop | solved, `patience` generations without improvement, or the time limit |
# | Restart | after `patience` generations without improvement, start again with a new seed until the time limit |
#
# **Possible digits.** Before the search, `cell_domains` (in `kenken_puzzle.py`) works out which digits can
# still go in each cell, from the cage arithmetic and the row and column rules. Every grid the GA makes
# uses only those digits: `random_grid` builds each row from them, and a mutation only swaps two cells
# if each digit is allowed in its new cell (`can_swap`). Cells with one possible digit are fixed.
#
# Crossover moves whole rows and mutation swaps inside a row, so every row stays a permutation:
# only columns and cages can be wrong.
#
# `memetic_algorithm.py` reuses `kenken_ga` and passes in its own `local_search` function,
# the same way it takes its fitness and mutation functions as arguments.

import random
import time
from kenken_puzzle import check, cost, graded_cost, cell_domains, PUZZLE_4, SOLUTION_4, BROKEN_4

def fixed_cells(puzzle, allowed=None):
    """dict: cell -> digit, for every cell that can hold only one digit (written in before the GA starts).
    Without `allowed` (the result of cell_domains), these are the single-cell cages."""
    fixed = {}
    if allowed is not None:
        for cell, digits in allowed.items():
            if len(digits) == 1:
                fixed[cell] = min(digits)
        return fixed
    for cells, op, target in puzzle[1]:
        if len(cells) == 1:
            fixed[cells[0]] = target
    return fixed


def free_columns(puzzle, fixed):
    """For each row, the list of columns the GA may change."""
    n = puzzle[0]
    return [[c for c in range(n) if (r, c) not in fixed] for r in range(n)]


def random_row(n, r, allowed, rng):
    """A random permutation of 1..n for row r where every cell gets one of its allowed digits.
    Small backtracking: fill the cells with the fewest choices first, digits in random order."""
    row = [0] * n
    order = sorted(range(n), key=lambda c: len(allowed[(r, c)]))

    def fill(k):
        """Fill the free cells of the row from position k on with allowed digits; True if it worked."""
        if k == n:
            return True
        c = order[k]
        digits = sorted(allowed[(r, c)])
        for d in rng.sample(digits, len(digits)):
            if d not in row:
                row[c] = d
                if fill(k + 1):
                    return True
                row[c] = 0
        return False

    fill(0)
    return row


def random_grid(puzzle, fixed, rng, allowed=None):
    """A random individual: fixed digits in place, the other cells of each row are a
    random permutation of the digits still missing from that row.
    With `allowed`, every cell only gets one of its possible digits (random_row)."""
    n = puzzle[0]
    if allowed is not None:
        return [random_row(n, r, allowed, rng) for r in range(n)]
    grid = []
    for r in range(n):
        row = [fixed.get((r, c), 0) for c in range(n)]
        missing = [d for d in range(1, n + 1) if d not in row]
        missing = rng.sample(missing, len(missing))       # a random order
        k = 0
        for c in range(n):
            if row[c] == 0:
                row[c] = missing[k]
                k = k + 1
        grid.append(row)
    return grid


def kenken_fitness(puzzle, grid):
    """Inverse cost, to be maximised. 1.0 means a solution. Used by the MA."""
    return 1 / (1 + cost(puzzle, grid))


def graded_fitness(puzzle, grid):
    """Inverse graded cost, to be maximised. 1.0 means a solution. Used by the GA."""
    return 1 / (1 + graded_cost(puzzle, grid))


def tournament_select(population, fitnesses, rng, size=2):
    """Pick `size` members at random; the fittest one wins."""
    picked = rng.sample(range(len(population)), size)
    return population[max(picked, key=lambda i: fitnesses[i])]


def one_point_crossover(p1, p2, point):
    """Child = first part of p1 + second part of p2 (cut after `point` genes).
    Here a gene is a whole row, so each row is copied to keep the parents unchanged."""
    return [row[:] for row in p1[:point]] + [row[:] for row in p2[point:]]


def grid_crossover(p1, p2, rng):
    """One random cut point between rows; returns two children."""
    point = rng.randint(1, len(p1) - 1)
    return one_point_crossover(p1, p2, point), one_point_crossover(p2, p1, point)


def swap_mutation(perm, i, j):
    """Swap the values at positions i and j."""
    out = perm[:]
    out[i], out[j] = out[j], out[i]
    return out


def can_swap(grid, allowed, r, i, j):
    """True if swapping (r, i) and (r, j) puts each digit in a cell where it is allowed."""
    if allowed is None:
        return True
    return grid[r][j] in allowed[(r, i)] and grid[r][i] in allowed[(r, j)]


def grid_mutate(grid, free_cols, rng, rate=0.2, allowed=None):
    """With probability `rate`, swap two free cells inside one row."""
    if rng.random() >= rate:
        return grid
    swaps = []
    for r in range(len(grid)):
        cols = free_cols[r]
        for a in range(len(cols)):
            for b in range(a + 1, len(cols)):
                if can_swap(grid, allowed, r, cols[a], cols[b]):
                    swaps.append((r, cols[a], cols[b]))
    if len(swaps) == 0:
        return grid
    r, i, j = rng.choice(swaps)
    child = [row[:] for row in grid]
    child[r] = swap_mutation(child[r], i, j)
    return child


def clash_cells(grid, free_cols):
    """Free cells whose digit appears more than once in their column (and whose row has another free cell)."""
    n = len(grid)
    cells = []
    for c in range(n):
        times = {}                                    # digit -> how often it is in column c
        for r in range(n):
            times[grid[r][c]] = times.get(grid[r][c], 0) + 1
        for r in range(n):
            if times[grid[r][c]] > 1 and c in free_cols[r] and len(free_cols[r]) >= 2:
                cells.append((r, c))
    return cells


def rectangle_mutate(grid, free_cols, rng, allowed=None, tries=30):
    """Swap the same two digits in two rows at once, so no row or column changes its digits:
    row r1 has a, b in columns i, j and row r2 has b, a there; after the move r1 has b, a and r2 has a, b.
    Tries `tries` random places; returns the new grid, or None if no such rectangle was found."""
    n = len(grid)
    for _ in range(tries):
        r1 = rng.randrange(n)
        if len(free_cols[r1]) < 2:
            continue
        i, j = rng.sample(free_cols[r1], 2)
        a, b = grid[r1][i], grid[r1][j]
        for r2 in rng.sample(range(n), n):
            if r2 != r1 and grid[r2][i] == b and grid[r2][j] == a \
                    and i in free_cols[r2] and j in free_cols[r2] \
                    and can_swap(grid, allowed, r1, i, j) and can_swap(grid, allowed, r2, i, j):
                child = [row[:] for row in grid]
                child[r1] = swap_mutation(child[r1], i, j)
                child[r2] = swap_mutation(child[r2], i, j)
                return child
    return None


RECTANGLE_RATE = 0.3   # how often guided_mutate tries a rectangle move while columns still clash


def guided_mutate(grid, free_cols, rng, rate=0.6, allowed=None):
    """With probability `rate`, mutate the grid:
    - when no column clashes (only cages are wrong) usually, and otherwise with probability
      RECTANGLE_RATE, a rectangle move (rectangle_mutate), which keeps every column as it is;
    - else swap a clashing cell with another free cell of its row (same swap as grid_mutate,
      but one of the two cells breaks a column rule). If no cell clashes, it falls back to grid_mutate."""
    if rng.random() >= rate:
        return grid
    cells = clash_cells(grid, free_cols)
    if (len(cells) == 0 and rng.random() < 0.9) or rng.random() < RECTANGLE_RATE:
        child = rectangle_mutate(grid, free_cols, rng, allowed)
        if child is not None:
            return child
    if len(cells) == 0:
        return grid_mutate(grid, free_cols, rng, 1.0, allowed)
    r, i = rng.choice(cells)
    partners = [c for c in free_cols[r] if c != i and can_swap(grid, allowed, r, i, c)]
    if len(partners) == 0:
        return grid_mutate(grid, free_cols, rng, 1.0, allowed)
    j = rng.choice(partners)
    child = [row[:] for row in grid]
    child[r] = swap_mutation(child[r], i, j)
    return child

if __name__ == "__main__":
    rng = random.Random(0)
    fixed = fixed_cells(PUZZLE_4)
    free_cols = free_columns(PUZZLE_4, fixed)
    check("fixed cells of PUZZLE_4", fixed, {(3, 1): 3, (3, 2): 4})
    check("free columns of row 4", free_cols[3], [0, 3])
    g = random_grid(PUZZLE_4, fixed, rng)
    check("random grid: rows are permutations", all(sorted(row) == [1, 2, 3, 4] for row in g), True)
    check("random grid: the fixed digits are in place", (g[3][1], g[3][2]), (3, 4))
    check("fitness of the solution", kenken_fitness(PUZZLE_4, SOLUTION_4), 1.0)
    check("graded fitness of the solution", graded_fitness(PUZZLE_4, SOLUTION_4), 1.0)
    check("fitness of the broken grid", kenken_fitness(PUZZLE_4, BROKEN_4), 1 / 3)
    check("one-point crossover after 2 rows",
          one_point_crossover(SOLUTION_4, BROKEN_4, 2), SOLUTION_4[:2] + BROKEN_4[2:])
    c1, c2 = grid_crossover(SOLUTION_4, BROKEN_4, rng)
    check("crossover: every row comes from a parent",
          all(c1[r] in (SOLUTION_4[r], BROKEN_4[r]) and c2[r] in (SOLUTION_4[r], BROKEN_4[r])
              for r in range(4)), True)
    valid = True
    for _ in range(500):
        m = grid_mutate(random_grid(PUZZLE_4, fixed, rng), free_cols, rng, rate=1.0)
        valid = valid and all(sorted(row) == [1, 2, 3, 4] for row in m) and m[3][1] == 3 and m[3][2] == 4
    check("500 mutations keep the rows and the fixed cells", valid, True)
    allowed = cell_domains(PUZZLE_4)
    ok = True
    for _ in range(200):
        g2 = random_grid(PUZZLE_4, fixed_cells(PUZZLE_4, allowed), rng, allowed)
        ok = ok and all(sorted(row) == [1, 2, 3, 4] for row in g2) and \
            all(g2[r][c] in allowed[(r, c)] for r in range(4) for c in range(4))
    check("random grids with pruning: rows are permutations of allowed digits", ok, True)
    check("can_swap refuses a digit that is not allowed", can_swap([[1, 2]], {(0, 0): {1}, (0, 1): {1, 2}}, 0, 0, 1), False)
    square = [[1, 2, 3, 4], [2, 1, 4, 3], [3, 4, 1, 2], [4, 3, 2, 1]]
    moved = rectangle_mutate(square, [[0, 1, 2, 3]] * 4, rng)
    check("a rectangle move changes two rows", sum(moved[r] != square[r] for r in range(4)), 2)
    check("a rectangle move keeps every column a permutation",
          all(sorted(moved[r][c] for r in range(4)) == [1, 2, 3, 4] for c in range(4)), True)
    check("clashing cells of the broken grid", sorted(clash_cells(BROKEN_4, free_cols)),
          [(0, 1), (1, 2), (2, 1), (2, 2)])
    valid = True
    for _ in range(500):
        m = guided_mutate(random_grid(PUZZLE_4, fixed, rng), free_cols, rng, rate=1.0)
        valid = valid and all(sorted(row) == [1, 2, 3, 4] for row in m) and m[3][1] == 3 and m[3][2] == 4
    check("500 guided mutations keep the rows and the fixed cells", valid, True)

def kenken_ga(puzzle, pop_size=50, crossover_rate=0.9, elitism=None, tournament_size=3,
              mutation_rate=0.9, max_evaluations=None, max_seconds=60, patience=None,
              local_search=None, local_search_steps=0, seed=0, on_step=None,
              fitness=graded_fitness, mutate=guided_mutate, allowed=None, clock=time.time):
    """Report Algorithm 2: the genetic algorithm loop for KenKen.

    fitness and mutate are passed in as arguments. The GA uses graded_fitness and
    guided_mutate; the MA passes kenken_fitness and grid_mutate.
    max_evaluations = None: no evaluation budget, the run stops at the time limit (or patience).

    local_search = None -> the GA.
    local_search = a function and local_search_steps = k > 0 -> the memetic algorithm:
    every child gets local_search(puzzle, child, free_cols, k) (see memetic_algorithm.py).
    Every cost() call counts as one evaluation, also the ones inside local_search.
    The stopping conditions are checked before every generation.
    on_step(best_grid, generation, best_cost) is optional: the GUI uses it to animate.
    allowed: the possible digits of each cell (cell_domains); worked out here if not given.
    clock: the function that tells the time (the GUI passes one that stops while it animates).
    """
    n = puzzle[0]
    if elitism is None:
        elitism = max(1, pop_size * 5 // 100)            # E = 5% of P
    rng = random.Random(seed)
    start = clock()
    if allowed is None:
        allowed = cell_domains(puzzle)
    fixed = fixed_cells(puzzle, allowed)
    free_cols = free_columns(puzzle, fixed)

    population = [random_grid(puzzle, fixed, rng, allowed) for _ in range(pop_size)]   # INITIALISE
    scores = [fitness(puzzle, g) for g in population]                         # EVALUATE
    evaluations = pop_size
    best_index = max(range(pop_size), key=lambda i: scores[i])
    history = [cost(puzzle, population[best_index])]     # best cost of each generation
    best_so_far, stall = max(scores), 0
    if on_step is not None:
        on_step(population[max(range(pop_size), key=lambda i: scores[i])], 0, history[-1])
    while True:                                          # REPEAT UNTIL
        if best_so_far == 1:
            stop_reason = "solved"
            break
        if max_evaluations is not None and evaluations >= max_evaluations:
            stop_reason = "evaluation budget"
            break
        if patience is not None and stall >= patience:
            stop_reason = f"no improvement for {patience} generations"
            break
        if clock() - start >= max_seconds:
            stop_reason = "time limit"
            break

        ranked = sorted(range(pop_size), key=lambda i: scores[i], reverse=True)
        new_population = [population[i] for i in ranked[:elitism]]           # elitism
        new_scores = [scores[i] for i in ranked[:elitism]]
        while len(new_population) < pop_size:
            p1 = tournament_select(population, scores, rng, tournament_size)  # 1 SELECT parents
            p2 = tournament_select(population, scores, rng, tournament_size)
            if rng.random() < crossover_rate:                                 # 2 RECOMBINE
                children = grid_crossover(p1, p2, rng)
            else:
                children = ([row[:] for row in p1], [row[:] for row in p2])
            for child in children:
                if len(new_population) == pop_size:
                    break
                child = mutate(child, free_cols, rng, mutation_rate, allowed) # 3 MUTATE
                if local_search is not None and local_search_steps > 0:      # MA only
                    child, child_cost, used = local_search(puzzle, child, free_cols,
                                                           local_search_steps, allowed)
                    evaluations = evaluations + used
                    fit = 1 / (1 + child_cost)
                else:
                    fit = fitness(puzzle, child)                              # 4 EVALUATE
                    evaluations = evaluations + 1
                new_population.append(child)
                new_scores.append(fit)
        population, scores = new_population, new_scores  # 5 SELECT survivors

        best_index = max(range(pop_size), key=lambda i: scores[i])
        history.append(cost(puzzle, population[best_index]))
        if on_step is not None:
            on_step(population[max(range(pop_size), key=lambda i: scores[i])],
                    len(history) - 1, history[-1])
        if max(scores) > best_so_far:
            best_so_far, stall = max(scores), 0
        else:
            stall = stall + 1

    best = max(range(pop_size), key=lambda i: scores[i])
    return {"best": population[best], "best_cost": cost(puzzle, population[best]),
            "solved": scores[best] == 1, "generations": len(history) - 1,
            "evaluations": evaluations, "seconds": clock() - start,
            "history": history, "stop_reason": stop_reason}


def with_restarts(algorithm, puzzle, patience, max_seconds=60, seed=0, on_step=None,
                  clock=time.time, **settings):
    """Run `algorithm` (kenken_ga or kenken_ma) again and again until it solves the puzzle or time is up.

    Each run stops after `patience` generations without improvement and the next one starts
    with a new seed (seed, seed + 1000, ...).
    The result has the same keys as kenken_ga, for the best run, plus "restarts".
    The possible digits (cell_domains) are worked out once and shared by all the runs.
    """
    start = clock()
    allowed = cell_domains(puzzle)
    best, history, generations, evaluations, restarts, s = None, [], 0, 0, 0, seed

    def step(grid, generation, best_cost):            # number generations across all runs
        """Pass a frame on to on_step, counting the generations of all runs so far."""
        on_step(grid, generations + generation, best_cost)

    while True:
        left = max_seconds - (clock() - start)
        result = algorithm(puzzle, max_seconds=left, patience=patience, seed=s,
                           on_step=step if on_step is not None else None,
                           allowed=allowed, clock=clock, **settings)
        # A restart takes the place of the last generation of the run before it (the same number
        # as in step), so history always has generations + 1 values.
        history = history[:-1] + result["history"]
        generations = generations + result["generations"]
        evaluations = evaluations + result["evaluations"]
        if best is None or result["best_cost"] < best["best_cost"]:
            best = result
        if result["solved"] or clock() - start >= max_seconds:
            break
        restarts = restarts + 1
        s = s + 1000
    stop_reason = "solved" if best["solved"] else "time limit"
    if restarts > 0:
        stop_reason = stop_reason + f" ({restarts} restarts)"
    return {"best": best["best"], "best_cost": best["best_cost"], "solved": best["solved"],
            "generations": generations, "evaluations": evaluations,
            "seconds": clock() - start, "history": history,
            "stop_reason": stop_reason, "restarts": restarts}


GA_PATIENCE = 30      # GA: restart after 30 generations without improvement


def solve_ga(puzzle, seed=0, max_seconds=60, on_step=None, clock=time.time):
    """The GA with restarts, as used by the GUI and the experiments."""
    return with_restarts(kenken_ga, puzzle, GA_PATIENCE, max_seconds, seed, on_step, clock)

if __name__ == "__main__":
    import matplotlib.pyplot as plt
    from KenKen_exp.generator import generate_puzzle

    ga = kenken_ga(PUZZLE_4, seed=0)
    check("GA solves the 4x4", ga["solved"], True)
    print("GA 4x4:", ga["generations"], "generations,", ga["evaluations"], "evaluations,", ga["stop_reason"])
    plain = kenken_ga(PUZZLE_4, seed=0, fitness=kenken_fitness)
    check("with elitism the best cost never goes up",
          all(b <= a for a, b in zip(plain["history"], plain["history"][1:])), True)

    PUZZLE_6, SOLUTION_6 = generate_puzzle(6, random.Random(1))
    ga6 = solve_ga(PUZZLE_6, seed=0, max_seconds=20)
    print("GA 6x6: best cost", ga6["best_cost"], "|", round(ga6["seconds"], 1), "s |", ga6["stop_reason"])

    plt.figure(figsize=(7, 3))
    plt.plot(ga6["history"], label="GA")
    plt.xlabel("generation"); plt.ylabel("best cost"); plt.title("6x6 puzzle"); plt.legend()
    plt.show()
