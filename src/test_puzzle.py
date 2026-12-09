from puzzle import Cage, Puzzle, rows_cols_valid, cage_valid, load_puzzle

# A solved 3x3 grid
grid = [
    [1, 2, 3],
    [2, 3, 1],
    [3, 1, 2],
]

# One cage that matches the grid: 1 + 2 = 3
cage = Cage([(0, 0), (0, 1)], "+", 3)
puzzle = Puzzle(3, [cage])

print("rows_cols_valid:", rows_cols_valid(grid, puzzle.n))
print("cage_valid:", cage_valid(cage, grid))

p = load_puzzle("../data/kenken4a.txt")
print("size:", p.n, "cages:", len(p.cages))