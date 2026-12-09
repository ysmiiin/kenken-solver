class Cage:
    def __init__(self, cells, op, target):
        self.cells=cells
        self.op=op
        self.target=target

class Puzzle:
    def __init__(self, n, cages):
        self.n=n
        self.cages=cages