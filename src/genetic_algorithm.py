# %% [markdown]
# # Algorithm 3: Genetic algorithm (report Section 3.3, Table 4)
#
# **Owner: Yasmeen Mohamed** | Lab it follows: Lab 7 `genetic_algorithm`, `tournament_select`, `swap_mutation`
#
# This is the Lab 7 `genetic_algorithm` loop (generational, with elitism). The KenKen parts:
#
# | GA part | KenKen version | Lab 7 function it follows |
# |---|---|---|
# | Individual | a full grid; every row is a permutation of 1..n; single-cell cages are written in and never move | `random_tour` (a permutation) |
# | Fitness | `1 / (1 + cost)`, so 1.0 means solved | `queens_fitness` |
# | Selection | tournament of 3 | `tournament_select` |
# | Crossover | each row of the child comes from parent 1 or parent 2 | (new, report Algorithm 3) |
# | Mutation | with probability 0.2, swap two free cells inside one row | `swap_mutation`, `tsp_mutate` |
# | Elitism | the best 5% of the population are copied unchanged | `elitism` in `genetic_algorithm` |
# | Stop | solved, `E_max` cost evaluations used, or the time limit | `max_evaluations` in `queens_ga` |
# | Restart | after `R = 200` generations without improvement, the worse half is replaced by new random grids | `patience` in `genetic_algorithm` |
#
# Row-wise crossover and in-row swaps never break the row rule, so only columns and cages can be wrong.
#
# `memetic_algorithm.py` reuses `kenken_ga` and passes in its own `local_search` function,
# the same way Lab 7 `genetic_algorithm` takes its fitness, selection and mutation functions as arguments.

# %%
import random
import time
from kenken_puzzle import check, cost, PUZZLE_4, SOLUTION_4, BROKEN_4

# %%
def fixed_cells(puzzle):
    """dict: cell -> digit, for every single-cell cage (written in before the GA starts)."""
    fixed = {}
    for cells, op, target in puzzle[1]:
        if len(cells) == 1:
            fixed[cells[0]] = target
    return fixed


def free_columns(puzzle, fixed):
    """For each row, the list of columns the GA may change."""
    n = puzzle[0]
    return [[c for c in range(n) if (r, c) not in fixed] for r in range(n)]


def random_grid(puzzle, fixed, rng):
    """A random individual: fixed digits in place, the other cells of each row are a
    random permutation of the digits still missing from that row."""
    n = puzzle[0]
    grid = []
    for r in range(n):
        row = [fixed.get((r, c), 0) for c in range(n)]
        missing = [d for d in range(1, n + 1) if d not in row]
        rng.shuffle(missing)
        k = 0
        for c in range(n):
            if row[c] == 0:
                row[c] = missing[k]
                k = k + 1
        grid.append(row)
    return grid


def kenken_fitness(puzzle, grid):
    """Inverse cost, to be maximised. 1.0 means a solution. (Lab 7 queens_fitness)"""
    return 1 / (1 + cost(puzzle, grid))


def tournament_select(population, fitnesses, rng, size=2):
    """Pick `size` members at random; the fittest one wins. (Lab 7)"""
    picked = rng.sample(range(len(population)), size)
    return population[max(picked, key=lambda i: fitnesses[i])]


def swap_mutation(perm, i, j):
    """Swap the values at positions i and j. (Lab 7)"""
    out = perm[:]
    out[i], out[j] = out[j], out[i]
    return out


def row_crossover(p1, p2, rng):
    """Report Algorithm 3: each row of the child is copied from p1 or from p2."""
    child = []
    for r in range(len(p1)):
        if rng.random() < 0.5:
            child.append(p1[r][:])
        else:
            child.append(p2[r][:])
    return child


def grid_mutate(grid, free_cols, rng, rate=0.2):
    """With probability `rate`, swap two free cells inside one row. (Lab 7 tsp_mutate)"""
    if rng.random() >= rate:
        return grid
    rows = [r for r in range(len(grid)) if len(free_cols[r]) >= 2]
    if len(rows) == 0:
        return grid
    r = rng.choice(rows)
    i, j = rng.sample(free_cols[r], 2)
    child = [row[:] for row in grid]
    child[r] = swap_mutation(child[r], i, j)
    return child

# %%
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
    check("fitness of the broken grid", kenken_fitness(PUZZLE_4, BROKEN_4), 1 / 3)
    child = row_crossover(SOLUTION_4, BROKEN_4, rng)
    check("crossover: every row comes from a parent",
          all(child[r] in (SOLUTION_4[r], BROKEN_4[r]) for r in range(4)), True)
    valid = True
    for _ in range(500):
        m = grid_mutate(random_grid(PUZZLE_4, fixed, rng), free_cols, rng, rate=1.0)
        valid = valid and all(sorted(row) == [1, 2, 3, 4] for row in m) and m[3][1] == 3 and m[3][2] == 4
    check("500 mutations keep the rows and the fixed cells", valid, True)

# %%
def kenken_ga(puzzle, pop_size=200, elitism=None, tournament_size=3, mutation_rate=0.2,
              max_evaluations=None, max_seconds=60, patience=200,
              local_search=None, local_search_steps=0, seed=0):
    """Report Algorithm 3: the Lab 7 genetic_algorithm loop for KenKen.

    local_search = None -> the GA.
    local_search = a function and local_search_steps = k > 0 -> the memetic algorithm:
    every child gets local_search(puzzle, child, free_cols, k, rng) (see memetic_algorithm.py).
    Every cost() call counts as one evaluation, also the ones inside local_search.
    """
    n = puzzle[0]
    if elitism is None:
        elitism = max(1, pop_size * 5 // 100)            # E = 5% of P
    if max_evaluations is None:
        max_evaluations = 20000 * n * n                  # E_max = 20,000 x N^2
    rng = random.Random(seed)
    start = time.time()
    fixed = fixed_cells(puzzle)
    free_cols = free_columns(puzzle, fixed)

    population = [random_grid(puzzle, fixed, rng) for _ in range(pop_size)]   # INITIALISE
    scores = [kenken_fitness(puzzle, g) for g in population]                  # EVALUATE
    evaluations = pop_size
    history = [round(1 / max(scores) - 1)]               # best cost of each generation
    best_so_far, stall = max(scores), 0
    while True:                                          # REPEAT UNTIL
        if best_so_far == 1:
            stop_reason = "solved"
            break
        if evaluations >= max_evaluations:
            stop_reason = "evaluation budget"
            break
        if time.time() - start >= max_seconds:
            stop_reason = "time limit"
            break
        if stall >= patience:                            # re-seed the worse half
            ranked = sorted(range(pop_size), key=lambda i: scores[i], reverse=True)
            for i in ranked[pop_size // 2:]:
                population[i] = random_grid(puzzle, fixed, rng)
                scores[i] = kenken_fitness(puzzle, population[i])
                evaluations = evaluations + 1
            stall = 0

        ranked = sorted(range(pop_size), key=lambda i: scores[i], reverse=True)
        new_population = [population[i] for i in ranked[:elitism]]           # elitism
        new_scores = [scores[i] for i in ranked[:elitism]]
        while len(new_population) < pop_size and evaluations < max_evaluations:
            p1 = tournament_select(population, scores, rng, tournament_size)  # 1 SELECT parents
            p2 = tournament_select(population, scores, rng, tournament_size)
            child = row_crossover(p1, p2, rng)                                # 2 RECOMBINE
            child = grid_mutate(child, free_cols, rng, mutation_rate)         # 3 MUTATE
            if local_search is not None and local_search_steps > 0:          # MA only
                child, child_cost, used = local_search(puzzle, child, free_cols,
                                                       local_search_steps, rng)
                evaluations = evaluations + used
                fit = 1 / (1 + child_cost)
            else:
                fit = kenken_fitness(puzzle, child)                           # 4 EVALUATE
                evaluations = evaluations + 1
            new_population.append(child)
            new_scores.append(fit)
        i = elitism                                      # budget ran out in this generation:
        while len(new_population) < pop_size:            # fill up with the best old members
            new_population.append(population[ranked[i]])
            new_scores.append(scores[ranked[i]])
            i = i + 1
        population, scores = new_population, new_scores  # 5 SELECT survivors

        history.append(round(1 / max(scores) - 1))
        if max(scores) > best_so_far:
            best_so_far, stall = max(scores), 0
        else:
            stall = stall + 1

    best = max(range(pop_size), key=lambda i: scores[i])
    return {"best": population[best], "best_cost": cost(puzzle, population[best]),
            "solved": scores[best] == 1, "generations": len(history) - 1,
            "evaluations": evaluations, "seconds": time.time() - start,
            "history": history, "stop_reason": stop_reason}

# %%
if __name__ == "__main__":
    import matplotlib.pyplot as plt
    from generator import generate_puzzle

    ga = kenken_ga(PUZZLE_4, seed=0)
    check("GA solves the 4x4", ga["solved"], True)
    print("GA 4x4:", ga["generations"], "generations,", ga["evaluations"], "evaluations,", ga["stop_reason"])

    PUZZLE_6, SOLUTION_6 = generate_puzzle(6, random.Random(1))
    ga6 = kenken_ga(PUZZLE_6, seed=0, max_seconds=20)
    print("GA 6x6: best cost", ga6["best_cost"], "|", ga6["evaluations"], "evaluations |", ga6["stop_reason"])

    plt.figure(figsize=(7, 3))
    plt.plot(ga6["history"], label="GA")
    plt.xlabel("generation"); plt.ylabel("best cost"); plt.title("6x6 puzzle"); plt.legend()
    plt.show()
