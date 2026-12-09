import ast


class Cage:
    """Represents a KenKen cage with its cells, mathematical operation, and target value."""

    def __init__(self, cells, op, target):
        """Initializes a cage with its cell coordinates, operation, and target."""
        self.cells=cells
        self.op=op
        self.target=target


class Puzzle:
    """Represents a KenKen puzzle defined by its grid size and cages."""
    def __init__(self, n, cages):
        """Initializes a puzzle with its size and list of cages."""
        self.n=n
        self.cages=cages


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
        return max(vals) / min(vals) == cage.target
    elif cage.op == "=":
        return vals[0] == cage.target
    elif cage.op == "*":
        prod = 1
        for v in vals:
            prod = prod * v
        return prod == cage.target
    return False


OP_SYMBOLS = {"add": "+", "sub": "-", "mult": "*", "div": "/", "": "="}


def load_puzzle(path):
    """Reads a puzzle file and returns it as a Puzzle object."""
    with open(path) as f:
        lines = [line.strip() for line in f if line.strip()]
    n = int(lines[0])
    cages = []
    for line in lines[1:]:
        # e.g. "[(0,3),(1,3)] 'add' 5" -> "[(0,3),(1,3)]", "'add'", "5"
        cells_text, op_text, target_text = line.rsplit(" ", 2)
        cells = ast.literal_eval(cells_text)
        op = OP_SYMBOLS[op_text.strip("'")]
        target = int(target_text)
        cages.append(Cage(cells, op, target))
    return Puzzle(n, cages)