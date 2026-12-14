# # Part 1: The KenKen puzzle model (report Section 3.1)
#
# Every other file imports from this one, so agree as a team before changing it.
#
# A puzzle is a pair `(n, cages)`. Each cage is `(cells, op, target)`:
#
# - `cells` is a list of `(row, col)`, counted from 0
# - `op` is `"+"`, `"-"`, `"*"`, `"/"` or `"="` (a single cell)
# - `"-"` and `"/"` cages always have exactly two cells
#
# A grid is a list of `n` rows, and each row is a list of `n` digits (0 means empty).
#
# The GA and MA minimise
#
# `cost(G) = sum over columns of (n - number of distinct digits) + number of violated cages`
#
# A solution has cost 0: the cost counts what is wrong.

def check(what, got, expected):
    """A tiny test: PASS if got == expected, otherwise FAIL with both values."""
    if got == expected:
        print("PASS ", what)
    else:
        print("FAIL ", what, "-> got", got, "but expected", expected)

PUZZLE_4 = (4, [
    ([(0, 0), (1, 0)], "-", 2),
    ([(0, 1), (0, 2)], "*", 6),
    ([(0, 3), (1, 3)], "/", 2),
    ([(1, 1), (1, 2)], "+", 5),
    ([(2, 0), (3, 0)], "/", 2),
    ([(2, 1), (2, 2)], "+", 3),
    ([(2, 3), (3, 3)], "-", 2),
    ([(3, 1)], "=", 3),
    ([(3, 2)], "=", 4),
])

SOLUTION_4 = [[1, 2, 3, 4],
              [3, 4, 1, 2],
              [4, 1, 2, 3],
              [2, 3, 4, 1]]

BROKEN_4 = [[1, 2, 3, 4],
            [3, 4, 1, 2],
            [4, 2, 1, 3],                         # two cells of row 3 swapped
            [2, 3, 4, 1]]


def cage_ok(values, op, target):
    """True if the digits in `values` give the cage's target."""
    if op == "+":
        return sum(values) == target
    if op == "*":
        product = 1
        for v in values:
            product = product * v
        return product == target
    if op == "-":
        return abs(values[0] - values[1]) == target
    if op == "/":
        return max(values) == target * min(values)
    return values[0] == target                    # "=": a single cell


def cost(puzzle, grid):
    """Column clashes + violated cages. 0 means the grid is a solution (rows are permutations)."""
    n, cages = puzzle
    total = 0
    for c in range(n):
        column = [grid[r][c] for r in range(n)]
        total = total + (n - len(set(column)))
    for cells, op, target in cages:
        values = [grid[r][c] for r, c in cells]
        if not cage_ok(values, op, target):
            total = total + 1
    return total


def cage_gap(values, op, target):
    """How far a cage is from its target: 0 if it is right, bigger the further off it is."""
    if op == "+":
        return abs(sum(values) - target)
    if op == "-":
        return abs(abs(values[0] - values[1]) - target)
    if op == "/":
        return abs(max(values) / min(values) - target)
    if op == "*":
        product = 1
        for v in values:
            product = product * v
        return abs(product - target) / min(product, target)
    return abs(values[0] - target)


def graded_cost(puzzle, grid):
    """Like cost(), but a wrong cage adds 1 + (its gap / n), at most 2, instead of just 1.

    A cage that is almost right now costs less than one that is far off, so the GA can tell
    a nearly good grid from a bad one. Still 0 only for a solution.
    """
    n, cages = puzzle
    total = 0
    for c in range(n):
        column = [grid[r][c] for r in range(n)]
        total = total + (n - len(set(column)))
    for cells, op, target in cages:
        gap = cage_gap([grid[r][c] for r, c in cells], op, target)
        if gap > 0:
            total = total + min(1 + gap / n, 2)
    return total


def cage_tuples(cage, allowed):
    """Every way to fill the cage: tuples of digits (one per cell, in the order of the cells) that
    give the target, use only digits in allowed[cell], and never repeat a digit in one row or column."""
    cells, op, target = cage
    result = []
    values = []

    def fill(i):                                   # small backtracking over the cage's cells
        """Try every allowed digit in cell i of the cage; keep each full combination that meets the target."""
        if i == len(cells):
            if cage_ok(values, op, target):
                result.append(tuple(values))
            return
        r, c = cells[i]
        for d in sorted(allowed[(r, c)]):
            clash = False
            for j in range(i):
                if values[j] == d and (cells[j][0] == r or cells[j][1] == c):
                    clash = True
            if not clash:
                values.append(d)
                fill(i + 1)
                values.pop()

    fill(0)
    return result


def cell_domains(puzzle):
    """dict: cell -> set of digits that can still go there. Used by the GA and the MA.

    Start with 1..n in every cell and repeat until nothing changes:
    1. a digit stays in a cell only if some way to fill its cage uses it (cage_tuples);
    2. a cell with one digit left removes that digit from the rest of its row and column;
    3. a digit that fits only one cell of a row or column must go there.
    This only removes digits no solution can use, so every solution is still possible.
    """
    n, cages = puzzle
    allowed = {}
    for r in range(n):
        for c in range(n):
            allowed[(r, c)] = set(range(1, n + 1))
    lines = [[(r, c) for c in range(n)] for r in range(n)] + [[(r, c) for r in range(n)] for c in range(n)]
    changed = True
    while changed:
        changed = False
        for cage in cages:                                             # rule 1
            tuples = cage_tuples(cage, allowed)
            for i in range(len(cage[0])):
                digits = set(t[i] for t in tuples)
                if digits != allowed[cage[0][i]]:
                    allowed[cage[0][i]] = digits
                    changed = True
        for line in lines:
            for cell in line:                                          # rule 2
                if len(allowed[cell]) == 1:
                    d = min(allowed[cell])
                    for other in line:
                        if other != cell and d in allowed[other]:
                            allowed[other].discard(d)
                            changed = True
            for d in range(1, n + 1):                                  # rule 3
                places = [cell for cell in line if d in allowed[cell]]
                if len(places) == 1 and len(allowed[places[0]]) > 1:
                    allowed[places[0]] = {d}
                    changed = True
        if any(len(digits) == 0 for digits in allowed.values()):
            break                                                      # no solution: stop
    return allowed


def is_solution(puzzle, grid):
    """True if every row holds 1..n once and cost is 0 (so every column and cage is right too)."""
    n = puzzle[0]
    for row in grid:
        if sorted(row) != list(range(1, n + 1)):
            return False
    return cost(puzzle, grid) == 0


def show_grid(grid):
    """Print a grid, one row per line, with . for an empty cell."""
    for row in grid:
        line = ""
        for d in row:
            if d == 0:
                line = line + ". "
            else:
                line = line + str(d) + " "
        print(line)

if __name__ == "__main__":
    check("cost of the solution", cost(PUZZLE_4, SOLUTION_4), 0)
    check("cost after one swap: 2 column clashes", cost(PUZZLE_4, BROKEN_4), 2)
    check("the solution is a solution", is_solution(PUZZLE_4, SOLUTION_4), True)
    check("the broken grid is not", is_solution(PUZZLE_4, BROKEN_4), False)
    check("division cage 4 / 2", cage_ok([2, 4], "/", 2), True)
    check("subtraction cage |1 - 3|", cage_ok([1, 3], "-", 2), True)
    check("graded cost of the solution", graded_cost(PUZZLE_4, SOLUTION_4), 0)
    check("graded cost of the broken grid: columns only, cages are right", graded_cost(PUZZLE_4, BROKEN_4), 2)
    check("cage 2 + 3 is 1 away from 6", cage_gap([2, 3], "+", 6), 1)
    check("ways to fill a 2-cell 3+ cage in one row", cage_tuples(([(0, 0), (0, 1)], "+", 3),
          {(0, 0): {1, 2, 3, 4}, (0, 1): {1, 2, 3, 4}}), [(1, 2), (2, 1)])
    allowed = cell_domains(PUZZLE_4)
    check("pruning keeps the solution digit in every cell",
          all(SOLUTION_4[r][c] in allowed[(r, c)] for r in range(4) for c in range(4)), True)
    check("pruning fixes the single-cell cages", (allowed[(3, 1)], allowed[(3, 2)]), ({3}, {4}))
    show_grid(SOLUTION_4)
