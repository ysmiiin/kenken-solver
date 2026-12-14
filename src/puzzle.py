class Cage:
    """Represents a KenKen cage with its cells, mathematical operation, and target value."""

    def __init__(self, cells, op, target):
        """Initializes a cage with its cell coordinates, operation, and target."""
        self.cells = cells
        self.op = op
        self.target = target


class Puzzle:
    """Represents a KenKen puzzle defined by its grid size and cages."""

    def __init__(self, n, cages):
        """Initializes a puzzle with its size and list of cages."""
        self.n = n
        self.cages = cages


def rows_cols_valid(grid, n):
    """Checks whether all rows and columns contain unique values."""
    for r in range(n):
        if len(set(grid[r])) != n:
            return False
    for c in range(n):
        col = []
        for r in range(n):
            col.append(grid[r][c])
        if len(set(col)) != n:
            return False
    return True


def cage_valid(cage, grid):
    """Checks whether the values in a cage satisfy its operation and target."""
    vals = []
    for (r, c) in cage.cells:
        vals.append(grid[r][c])
    if cage.op == "+":
        return sum(vals) == cage.target
    elif cage.op == "-":
        return max(vals) - min(vals) == cage.target
    elif cage.op == "/":
        return max(vals) == cage.target * min(vals)
    elif cage.op == "=":
        return vals[0] == cage.target
    elif cage.op == "*":
        prod = 1
        for v in vals:
            prod = prod * v
        return prod == cage.target
    return False


OP_SYMBOLS = {"add": "+", "sub": "-", "mult": "*", "div": "/", "": "="}


def read_cells(text):
    """Turn the text "[(0,3),(1,3)]" into the list [(0, 3), (1, 3)].

    Only string methods are used: drop the brackets, split on commas, pair the numbers.
    """
    for ch in "[]() ":
        text = text.replace(ch, "")
    numbers = [int(x) for x in text.split(",") if x != ""]
    cells = []
    for i in range(0, len(numbers), 2):
        cells.append((numbers[i], numbers[i + 1]))
    return cells


def check_puzzle(p):
    """Raises a ValueError that says what is wrong if p is not a complete KenKen puzzle:
    every cell of the grid must be in exactly one cage, and every cage must fit its operation."""
    if p.n < 1:
        raise ValueError("The grid size must be at least 1.")
    seen = set()
    for cage in p.cages:
        if cage.target < 1:
            raise ValueError(f"The target {cage.target} must be at least 1.")
        if cage.op in ("-", "/") and len(cage.cells) != 2:
            raise ValueError(f"A '{cage.op}' cage must have exactly 2 cells, not {len(cage.cells)}.")
        if cage.op == "=" and len(cage.cells) != 1:
            raise ValueError("A cage without an operation must have exactly 1 cell.")
        for (r, c) in cage.cells:
            if not (0 <= r < p.n and 0 <= c < p.n):
                raise ValueError(f"Cell ({r},{c}) is outside the {p.n}x{p.n} grid.")
            if (r, c) in seen:
                raise ValueError(f"Cell ({r},{c}) is used more than once.")
            seen.add((r, c))
    missing = p.n * p.n - len(seen)
    if missing > 0:
        raise ValueError(f"{missing} of the {p.n * p.n} cells are not in any cage.")


def load_puzzle(path):
    """Reads a puzzle file and returns it as a Puzzle object.
    Raises a ValueError if the puzzle is not complete (check_puzzle).

    File format (data/kenken*.txt): the first line is n, then one cage per line, e.g.
        [(0,3),(1,3)] 'add' 5
    """
    with open(path) as f:
        lines = [line.strip() for line in f if line.strip()]
    if not lines:
        raise ValueError("The file is empty.")
    n = int(lines[0])
    cages = []
    for line in lines[1:]:
        # "[(0,3),(1,3)] 'add' 5" -> "[(0,3),(1,3)]", "'add'", "5"
        cells_text, op_text, target_text = line.rsplit(" ", 2)
        cells = read_cells(cells_text)
        op = OP_SYMBOLS[op_text.strip("'")]
        target = int(target_text)
        cages.append(Cage(cells, op, target))
    p = Puzzle(n, cages)
    check_puzzle(p)
    return p


def to_tuple(p):
    """Puzzle object -> the (n, cages) tuple that the solvers use (kenken_puzzle.py)."""
    cages = []
    for cage in p.cages:
        cages.append((list(cage.cells), cage.op, cage.target))
    return (p.n, cages)
