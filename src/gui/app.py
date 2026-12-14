"""KenKen Solver GUI (Phase 2).

Features, as listed in the Phase 2 report (Sections 2.2 and 5.5):
  1. Input        - load a puzzle from data/, open any puzzle file, or generate a random
                    puzzle of size 3..9 (with a unique solution); save a generated puzzle.
  2. Algorithm    - choose Backtracking, GA or MA, the random seed and a time limit.
  3. Visualise    - watch the board while it is solved (nodes for backtracking, best grid
                    per generation for GA / MA), with wrong cells shaded red, and a live
                    convergence graph (best cost per generation).
  4. Results      - time, memory, nodes / generations, evaluations, final cost, valid or not.
  5. Compare      - run all three algorithms on the same puzzle several times and show the
                    boards side by side, a table (mean time, std. dev., memory, success rate,
                    solution quality) and bar charts.
  6. Scalability  - generate puzzles of increasing size and plot time, memory, success rate
                    and solution quality against the puzzle size for all three algorithms.
  7. Export       - every run, the comparison and the scalability table to CSV; charts to PNG.

Run it from the src folder:   python main.py
"""

import csv
import os
import queue
import random
import statistics
import threading
import time
import tracemalloc
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

from puzzle import Puzzle, Cage, load_puzzle, rows_cols_valid, cage_valid
from KenKen_exp.generator import generate_puzzle
from gui import app_solver

try:
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
    HAVE_PLOTS = True
except ImportError:                                  # the GUI still works without graphs
    HAVE_PLOTS = False


# ---------------------------------------------------------------- settings ---

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "data")

# Algorithm name shown in the GUI -> solver function in app_solver.py
SOLVERS = {
    "Backtracking": app_solver.solve_backtracking,
    "GA": app_solver.solve_ga,
    "MA": app_solver.solve_ma,
}

# Colours (navy theme)
NAVY = "#0f1f3d"
NAVY_LIGHT = "#22355e"
NAVY_HOVER = "#2e4677"
BLUE = "#3a6df0"
BLUE_HOVER = "#5582ff"
TEXT = "#e8ecf5"
MUTED = "#8fa3c8"
CAGE = "#1b2a4a"
CELL_LINE = "#d6dbe6"
GOOD = "#2fbf71"
BAD = "#e5484d"
CELL_BAD = "#fde2e2"
CELL_GOOD = "#e3f6ec"
ALGO_COLOURS = {"Backtracking": "#3a6df0", "GA": "#e8912d", "MA": "#2fbf71"}

FONT = "Segoe UI"
SHOW = {"+": "+", "-": "−", "*": "×", "/": "÷", "=": ""}
FILE_OPS = {"+": "add", "-": "sub", "*": "mult", "/": "div", "=": ""}
BOARD = 420           # size of the main board in pixels
SMALL_BOARD = 230     # size of each board on the Compare tab
POLL_MS = 40          # how often the GUI reads messages from the worker thread
MAX_PAUSE = 10.0      # seconds of animation pauses per Solve run; after that the board updates without pausing


# ----------------------------------------------------------------- helpers ---

class StopRun(Exception):
    """Raised inside a solver's on_step callback when the user presses Stop."""


def puzzle_files():
    """Return the names of all puzzle files in the data folder."""
    try:
        return sorted(f for f in os.listdir(DATA_DIR) if f.endswith(".txt"))
    except FileNotFoundError:
        return []


def to_rows(grid, n):
    """Accept a grid as a list of rows or as a flat list of n*n numbers."""
    if grid and not isinstance(grid[0], (list, tuple)):
        return [list(grid[r * n:(r + 1) * n]) for r in range(n)]
    return [list(row) for row in grid]


def is_valid_solution(p, grid):
    """Independent check of a filled grid: rows, columns and every cage."""
    if any(0 in row for row in grid):
        return False
    return rows_cols_valid(grid, p.n) and all(cage_valid(c, grid) for c in p.cages)


def conflict_cells(p, grid):
    """Cells that break a rule: a repeated digit in a row or column, or a wrong cage."""
    bad = set()
    n = p.n
    if any(0 in row for row in grid):                # partial grid (backtracking): no check
        return bad
    for i in range(n):
        for line in ([(i, c) for c in range(n)], [(r, i) for r in range(n)]):
            seen = {}
            for (r, c) in line:
                seen.setdefault(grid[r][c], []).append((r, c))
            for cells in seen.values():
                if len(cells) > 1:
                    bad.update(cells)
    for cage in p.cages:
        if not cage_valid(cage, grid):
            bad.update(cage.cells)
    return bad


def tuple_to_puzzle(t):
    """(n, cages) tuple from generator.py -> Puzzle object (puzzle.py)."""
    n, cages = t
    return Puzzle(n, [Cage(list(cells), op, target) for cells, op, target in cages])


def save_puzzle(p, path):
    """Write a puzzle in the same format as the files in data/ (load_puzzle reads it back)."""
    with open(path, "w") as f:
        f.write(f"{p.n}\n")
        for cage in p.cages:
            cells = "[" + ",".join(f"({r},{c})" for r, c in cage.cells) + "]"
            f.write(f"{cells} '{FILE_OPS[cage.op]}' {cage.target}\n")


def run_one(algo, p, seed, time_limit, on_step=None, memory=False, clock=time.time):
    """Run one solver. With memory=True the peak Python memory is measured with tracemalloc.
    clock: where the solver reads the time (on_solve passes one that stops during animation pauses)."""
    solve = SOLVERS[algo]
    if not memory:
        result = solve(p, seed=seed, time_limit=time_limit, on_step=on_step, clock=clock)
        result["memory_mb"] = None
        return result
    tracemalloc.start()
    try:
        result = solve(p, seed=seed, time_limit=time_limit, on_step=on_step)
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    result["memory_mb"] = peak / (1024 * 1024)
    return result


def make_run_row(algo, puzzle_name, p, seed, result):
    """One row of the Run log table / runs CSV."""
    grid = to_rows(result["grid"], p.n)
    return {
        "algorithm": algo,
        "puzzle": puzzle_name,
        "size": f"{p.n}x{p.n}",
        "seed": seed if algo != "Backtracking" else "-",
        "solved": "Yes" if result["solved"] else "No",
        "valid": "Yes" if is_valid_solution(p, grid) else "No",
        "time_ms": round(result["time"] * 1000, 2),
        "memory_mb": "" if result["memory_mb"] is None else round(result["memory_mb"], 3),
        "steps": result["steps"],
        "evaluations": result["evals"],
        "final_cost": "" if result["cost"] is None else result["cost"],
        "stop_reason": result["stop_reason"],
    }


def summarise(algo, size, puzzle_name, runs, memory_mb):
    """Mean / std. dev. / success rate over repeated runs (report Table 5.2)."""
    times = [r["time"] * 1000 for r in runs]
    costs = [r["cost"] for r in runs if r["cost"] is not None]
    steps = [r["steps"] for r in runs if r["steps"] != ""]
    return {
        "algorithm": algo,
        "size": size,
        "puzzle": puzzle_name,
        "runs": len(runs),
        "mean_time_ms": round(statistics.mean(times), 2),
        "std_time_ms": round(statistics.stdev(times), 2) if len(times) > 1 else 0.0,
        "memory_mb": "" if memory_mb is None else round(memory_mb, 3),
        "success_pct": round(100 * sum(r["solved"] for r in runs) / len(runs), 1),
        "mean_final_cost": round(statistics.mean(costs), 2) if costs else "n/a",
        "mean_steps": round(statistics.mean(steps), 1) if steps else "",
    }


def export_csv(rows, default_name):
    """Ask for a file name and write a list of dicts to CSV. Returns the path or None."""
    if not rows:
        messagebox.showinfo("Nothing to export", "There are no results to export yet.")
        return None
    path = filedialog.asksaveasfilename(defaultextension=".csv",
                                        filetypes=[("CSV files", "*.csv")],
                                        initialfile=default_name)
    if not path:
        return None
    try:
        with open(path, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    except OSError as err:
        messagebox.showerror("Export failed", str(err))
        return None
    return path


# ------------------------------------------------------------------- board ---

class Board:
    """A canvas that draws a KenKen puzzle: cages, labels, numbers and wrong cells."""

    def __init__(self, parent, size):
        """Create a square canvas of `size` pixels inside `parent`."""
        self.size = size
        self.canvas = tk.Canvas(parent, width=size, height=size, bg="white",
                                highlightthickness=0)

    def message(self, text):
        """Clear the board and show `text` in its middle."""
        self.canvas.delete("all")
        self.canvas.create_text(self.size // 2, self.size // 2, text=text,
                                fill=MUTED, font=(FONT, 11), width=self.size - 20)

    def draw(self, p, grid=None):
        """Draw puzzle p: the grid, thick cage borders, cage labels and, if given, the digits of grid.

        Cells that break a rule are shaded red; a valid full solution is shaded green."""
        c = self.canvas
        c.delete("all")
        n = p.n
        margin = max(6, self.size // 30)
        cell = (self.size - 2 * margin) // n

        def corner(r, col):
            """Pixel position of the top-left corner of cell (r, col)."""
            return margin + col * cell, margin + r * cell

        bad = conflict_cells(p, grid) if grid is not None else set()
        full = grid is not None and not any(0 in row for row in grid)

        # cell backgrounds and thin lines
        for r in range(n):
            for col in range(n):
                x, y = corner(r, col)
                fill = "white"
                if (r, col) in bad:
                    fill = CELL_BAD
                elif full and not bad:
                    fill = CELL_GOOD
                c.create_rectangle(x, y, x + cell, y + cell, outline=CELL_LINE, fill=fill)

        # numbers
        if grid is not None:
            for r in range(n):
                for col in range(n):
                    v = grid[r][col]
                    if v:
                        x, y = corner(r, col)
                        colour = BAD if (r, col) in bad else BLUE
                        c.create_text(x + cell // 2, y + cell // 2 + cell // 12, text=str(v),
                                      fill=colour, font=(FONT, max(9, cell // 3), "bold"))

        # thick cage borders: draw a side when the neighbour is in another cage
        for cage in p.cages:
            cells = set(cage.cells)
            for (r, col) in cage.cells:
                x, y = corner(r, col)
                sides = [((r - 1, col), (x, y, x + cell, y)),
                         ((r + 1, col), (x, y + cell, x + cell, y + cell)),
                         ((r, col - 1), (x, y, x, y + cell)),
                         ((r, col + 1), (x + cell, y, x + cell, y + cell))]
                for neighbour, line in sides:
                    if neighbour not in cells:
                        c.create_line(*line, width=max(2, cell // 22), fill=CAGE,
                                      capstyle="projecting")

        # cage labels in each cage's top-left cell
        for cage in p.cages:
            r, col = min(cage.cells)
            x, y = corner(r, col)
            c.create_text(x + 4, y + 3, text=f"{cage.target}{SHOW[cage.op]}", anchor="nw",
                          fill=CAGE, font=(FONT, max(7, cell // 7), "bold"))


# --------------------------------------------------------------------- app ---

class KenKenApp:
    """Control panel on the left, tabs (Solve, Compare, Scalability, Run log) on the right."""

    def __init__(self, root):
        """Set up the app state, build the side panel and the tabs, and start polling the worker queue."""
        self.root = root
        self.puzzle = None
        self.puzzle_name = ""
        self.run_rows = []           # every finished run (Run log tab, runs CSV)
        self.compare_rows = []       # last comparison summary
        self.scale_rows = []         # last scalability summary
        self.history = []            # (generation, best cost) of the current Solve run
        self.run_algo = None         # algorithm of the current Solve run (the box may change meanwhile)
        self.queue = queue.Queue()   # messages from the worker thread
        self.stop_event = threading.Event()
        self.busy = False
        self.last_chart_draw = 0.0

        root.title("KenKen Solver")
        root.configure(bg=NAVY)
        root.geometry("1280x820")
        root.minsize(1100, 720)
        self.setup_styles()
        self.build_panel()
        self.build_tabs()
        self.set_status("Choose, open or generate a puzzle to begin.")
        root.after(POLL_MS, self.poll)

    # ---- look and feel

    def setup_styles(self):
        """Set the ttk theme, fonts and colours of the combo boxes, spin boxes, tables and tabs."""
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TCombobox", fieldbackground="white", padding=3)
        style.configure("TSpinbox", fieldbackground="white", padding=3)
        style.configure("Treeview", font=(FONT, 9), rowheight=22,
                        background="white", fieldbackground="white")
        style.configure("Treeview.Heading", font=(FONT, 9, "bold"),
                        background=NAVY_LIGHT, foreground=TEXT, relief="flat")
        style.map("Treeview.Heading", background=[("active", NAVY_HOVER)])
        style.map("Treeview", background=[("selected", BLUE)])
        style.configure("TNotebook", background=NAVY, borderwidth=0)
        style.configure("TNotebook.Tab", font=(FONT, 10, "bold"), padding=(14, 6),
                        background=NAVY_LIGHT, foreground=TEXT)
        style.map("TNotebook.Tab", background=[("selected", BLUE)],
                  foreground=[("selected", "white")])
        style.configure("Navy.TFrame", background=NAVY)

    def make_button(self, parent, text, command, primary=False, side=None):
        """Create a flat button with a hover colour; primary buttons are blue. Packs it and returns it."""
        bg, hover = (BLUE, BLUE_HOVER) if primary else (NAVY_LIGHT, NAVY_HOVER)
        btn = tk.Button(parent, text=text, command=command, bg=bg, fg="white",
                        activebackground=hover, activeforeground="white",
                        disabledforeground=MUTED, font=(FONT, 9, "bold"), relief="flat",
                        bd=0, padx=10, pady=6, cursor="hand2")
        btn.bind("<Enter>", lambda e: btn.configure(bg=hover) if btn["state"] == "normal" else None)
        btn.bind("<Leave>", lambda e: btn.configure(bg=bg))
        if side:
            btn.pack(side=side, padx=(0, 6))
        else:
            btn.pack(fill="x", pady=3)
        return btn

    def section_label(self, parent, text):
        """Add a small bold heading to the side panel."""
        tk.Label(parent, text=text, bg=NAVY, fg=MUTED,
                 font=(FONT, 8, "bold")).pack(anchor="w", pady=(10, 3))

    def labelled_spin(self, parent, label, var, low, high, inc=1):
        """Add a row with a label on the left and a spin box for `var` (low..high) on the right."""
        row = tk.Frame(parent, bg=NAVY)
        row.pack(fill="x", pady=2)
        tk.Label(row, text=label, bg=NAVY, fg=TEXT, font=(FONT, 9)).pack(side="left")
        ttk.Spinbox(row, from_=low, to=high, increment=inc, textvariable=var, width=6,
                    font=(FONT, 9)).pack(side="right")

    def check(self, parent, text, var):
        """Add a check box bound to the boolean variable `var`."""
        tk.Checkbutton(parent, text=text, variable=var, bg=NAVY, fg=TEXT,
                       selectcolor=NAVY_LIGHT, activebackground=NAVY,
                       activeforeground=TEXT, font=(FONT, 9)).pack(anchor="w")

    # ---- left panel: input and settings

    def build_panel(self):
        """Build the left panel: puzzle input, algorithm and settings, and the run buttons."""
        panel = tk.Frame(self.root, bg=NAVY, padx=16, pady=14, width=260)
        panel.pack(side="left", fill="y")
        panel.pack_propagate(False)

        tk.Label(panel, text="KenKen Solver", bg=NAVY, fg=TEXT,
                 font=(FONT, 16, "bold")).pack(anchor="w")
        tk.Label(panel, text="Backtracking · GA · MA", bg=NAVY, fg=MUTED,
                 font=(FONT, 9)).pack(anchor="w")

        # 1. input
        self.section_label(panel, "1  PUZZLE INPUT")
        self.puzzle_box = ttk.Combobox(panel, values=puzzle_files(), state="readonly",
                                       font=(FONT, 9))
        self.puzzle_box.pack(fill="x")
        self.puzzle_box.bind("<<ComboboxSelected>>", lambda e: self.load_selected())
        self.input_buttons = [self.make_button(panel, "Open puzzle file…", self.on_open)]
        gen = tk.Frame(panel, bg=NAVY)
        gen.pack(fill="x", pady=(2, 0))
        tk.Label(gen, text="Size", bg=NAVY, fg=TEXT, font=(FONT, 9)).pack(side="left")
        self.gen_size = tk.IntVar(value=5)
        ttk.Spinbox(gen, from_=3, to=9, textvariable=self.gen_size, width=3,
                    font=(FONT, 9)).pack(side="left", padx=(4, 8))
        tk.Label(gen, text="Seed", bg=NAVY, fg=TEXT, font=(FONT, 9)).pack(side="left")
        self.gen_seed = tk.IntVar(value=1)
        ttk.Spinbox(gen, from_=0, to=9999, textvariable=self.gen_seed, width=5,
                    font=(FONT, 9)).pack(side="left", padx=(4, 0))
        self.input_buttons.append(self.make_button(panel, "Generate random puzzle", self.on_generate))
        self.input_buttons.append(self.make_button(panel, "Save puzzle…", self.on_save_puzzle))
        self.puzzle_info = tk.Label(panel, text="No puzzle loaded.", bg=NAVY, fg=MUTED,
                                    font=(FONT, 8), justify="left", wraplength=225)
        self.puzzle_info.pack(anchor="w", pady=(2, 0))

        # 2. algorithm and settings
        self.section_label(panel, "2  ALGORITHM AND SETTINGS")
        self.algo_box = ttk.Combobox(panel, values=list(SOLVERS), state="readonly",
                                     font=(FONT, 9))
        self.algo_box.current(0)
        self.algo_box.pack(fill="x", pady=(0, 2))
        self.seed_var = tk.IntVar(value=2)
        self.time_var = tk.IntVar(value=60)            # 60 s per run, as in the report
        self.runs_var = tk.IntVar(value=5)
        self.labelled_spin(panel, "Random seed (GA / MA)", self.seed_var, 0, 9999)
        self.labelled_spin(panel, "Time limit per run (s)", self.time_var, 1, 600)
        self.labelled_spin(panel, "Runs per algorithm", self.runs_var, 1, 50)

        self.animate_var = tk.BooleanVar(value=True)
        self.memory_var = tk.BooleanVar(value=True)
        self.check(panel, "Animate solving", self.animate_var)
        delay = tk.Frame(panel, bg=NAVY)
        delay.pack(fill="x")
        tk.Label(delay, text="Animation delay (ms)", bg=NAVY, fg=TEXT,
                 font=(FONT, 9)).pack(side="left")
        self.delay_var = tk.IntVar(value=10)
        tk.Scale(delay, from_=0, to=200, orient="horizontal", variable=self.delay_var,
                 bg=NAVY, fg=TEXT, highlightthickness=0, troughcolor=NAVY_LIGHT,
                 length=90, showvalue=True, font=(FONT, 7)).pack(side="right")
        self.check(panel, "Measure memory (tracemalloc)", self.memory_var)

        # 3. actions
        self.section_label(panel, "3  RUN")
        self.run_buttons = [
            self.make_button(panel, "▶  Solve", self.on_solve, primary=True),
            self.make_button(panel, "⇄  Compare all algorithms", self.on_compare),
        ]
        self.stop_button = self.make_button(panel, "■  Stop", self.on_stop)
        self.stop_button.configure(state="disabled")

    # ---- right side: status line and tabs

    def build_tabs(self):
        """Build the status line and the four tabs: Solve, Compare, Scalability and Run log."""
        main = tk.Frame(self.root, bg=NAVY, padx=10, pady=12)
        main.pack(side="left", fill="both", expand=True)
        self.status = tk.Label(main, text="", bg=NAVY, fg=TEXT, font=(FONT, 10), anchor="w")
        self.status.pack(fill="x", pady=(0, 6))
        self.tabs = ttk.Notebook(main)
        self.tabs.pack(fill="both", expand=True)
        self.build_solve_tab()
        self.build_compare_tab()
        self.build_scale_tab()
        self.build_log_tab()

    def new_tab(self, title):
        """Add a tab called `title` and return its frame."""
        frame = ttk.Frame(self.tabs, style="Navy.TFrame", padding=10)
        self.tabs.add(frame, text=title)
        return frame

    def make_table(self, parent, columns, height):
        """columns: list of (key, heading, width)."""
        box = tk.Frame(parent, bg=NAVY)
        table = ttk.Treeview(box, columns=[c[0] for c in columns], show="headings",
                             height=height)
        for key, head, width in columns:
            table.heading(key, text=head)
            table.column(key, width=width, anchor="center", stretch=True)
        bar = ttk.Scrollbar(box, orient="vertical", command=table.yview)
        table.configure(yscrollcommand=bar.set)
        table.pack(side="left", fill="both", expand=True)
        bar.pack(side="right", fill="y")
        return box, table

    def make_figure(self, parent, width, height):
        """Embed a matplotlib figure in `parent`. Returns (figure, canvas), or (None, None) without matplotlib."""
        if not HAVE_PLOTS:
            tk.Label(parent, text="Install matplotlib to see the graphs.", bg=NAVY,
                     fg=MUTED, font=(FONT, 10)).pack(pady=20)
            return None, None
        fig = Figure(figsize=(width, height), dpi=100)
        canvas = FigureCanvasTkAgg(fig, master=parent)
        canvas.get_tk_widget().pack(fill="both", expand=True)
        return fig, canvas

    # Solve tab: board + live statistics + convergence graph
    def build_solve_tab(self):
        """Build the Solve tab: the board, the result values and the convergence chart."""
        tab = self.new_tab("  Solve  ")
        left = tk.Frame(tab, bg=NAVY)
        left.pack(side="left", fill="y")
        self.board = Board(left, BOARD)
        self.board.canvas.pack()
        self.board.message("No puzzle loaded")
        tk.Label(left, text="Red cells break a rule; green means the grid is a valid solution.",
                 bg=NAVY, fg=MUTED, font=(FONT, 8)).pack(anchor="w", pady=(6, 0))

        right = tk.Frame(tab, bg=NAVY, padx=16)
        right.pack(side="left", fill="both", expand=True)
        tk.Label(right, text="RESULT", bg=NAVY, fg=MUTED,
                 font=(FONT, 8, "bold")).pack(anchor="w")
        grid = tk.Frame(right, bg=NAVY)
        grid.pack(fill="x", pady=(4, 10))
        self.stat_labels = {}
        names = [("algorithm", "Algorithm"), ("state", "Status"), ("time", "Time (ms)"),
                 ("memory", "Peak memory (MB)"), ("steps", "Nodes / generations"),
                 ("evals", "Evaluations"), ("cost", "Best cost (0 = solved)"),
                 ("valid", "Verified solution"), ("reason", "Stop reason")]
        for i, (key, text) in enumerate(names):
            tk.Label(grid, text=text, bg=NAVY, fg=MUTED, font=(FONT, 9)).grid(
                row=i, column=0, sticky="w", pady=1)
            value = tk.Label(grid, text="–", bg=NAVY, fg=TEXT, font=(FONT, 10, "bold"))
            value.grid(row=i, column=1, sticky="w", padx=(16, 0), pady=1)
            self.stat_labels[key] = value

        tk.Label(right, text="CONVERGENCE (GA / MA): best cost per generation", bg=NAVY,
                 fg=MUTED, font=(FONT, 8, "bold")).pack(anchor="w")
        chart = tk.Frame(right, bg=NAVY)
        chart.pack(fill="both", expand=True)
        self.solve_fig, self.solve_canvas = self.make_figure(chart, 5, 3)
        buttons = tk.Frame(right, bg=NAVY)
        buttons.pack(fill="x", pady=(6, 0))
        self.make_button(buttons, "Save graph PNG",
                         lambda: self.save_figure(self.solve_fig, "convergence.png"), side="left")

    # Compare tab: three boards side by side + summary table + bar charts
    def build_compare_tab(self):
        """Build the Compare tab: one small board per algorithm, the summary table and the charts."""
        tab = self.new_tab("  Compare  ")
        boards = tk.Frame(tab, bg=NAVY)
        boards.pack(fill="x")
        self.compare_boards = {}
        self.compare_captions = {}
        for algo in SOLVERS:
            col = tk.Frame(boards, bg=NAVY, padx=8)
            col.pack(side="left", expand=True)
            tk.Label(col, text=algo, bg=NAVY, fg=ALGO_COLOURS[algo],
                     font=(FONT, 11, "bold")).pack()
            b = Board(col, SMALL_BOARD)
            b.canvas.pack()
            b.message("Press Compare")
            self.compare_boards[algo] = b
            cap = tk.Label(col, text="", bg=NAVY, fg=TEXT, font=(FONT, 9))
            cap.pack()
            self.compare_captions[algo] = cap

        columns = [("algorithm", "Algorithm", 95), ("runs", "Runs", 45),
                   ("mean_time_ms", "Mean time (ms)", 105), ("std_time_ms", "Std. dev. (ms)", 100),
                   ("memory_mb", "Memory (MB)", 90), ("success_pct", "Success (%)", 85),
                   ("mean_final_cost", "Mean final cost", 105), ("mean_steps", "Nodes / gens", 95)]
        box, self.compare_table = self.make_table(tab, columns, 3)
        box.pack(fill="x", pady=(8, 4))
        chart = tk.Frame(tab, bg=NAVY)
        chart.pack(fill="both", expand=True)
        self.compare_fig, self.compare_canvas = self.make_figure(chart, 9, 2.4)
        buttons = tk.Frame(tab, bg=NAVY)
        buttons.pack(fill="x", pady=(4, 0))
        self.make_button(buttons, "Export comparison CSV",
                         lambda: self.export(self.compare_rows, "kenken_comparison.csv"), side="left")
        self.make_button(buttons, "Save chart PNG",
                         lambda: self.save_figure(self.compare_fig, "comparison.png"), side="left")

    # Scalability tab: sizes -> table + 4 line charts
    def build_scale_tab(self):
        """Build the Scalability tab: size range controls, the results table and the charts."""
        tab = self.new_tab("  Scalability  ")
        controls = tk.Frame(tab, bg=NAVY)
        controls.pack(fill="x")
        self.size_from = tk.IntVar(value=3)
        self.size_to = tk.IntVar(value=6)
        self.puzzles_per_size = tk.IntVar(value=1)
        for text, var, low, high in [("Sizes from", self.size_from, 3, 9),
                                     ("to", self.size_to, 3, 9),
                                     ("Puzzles per size", self.puzzles_per_size, 1, 30)]:
            tk.Label(controls, text=text, bg=NAVY, fg=TEXT, font=(FONT, 9)).pack(side="left")
            ttk.Spinbox(controls, from_=low, to=high, textvariable=var, width=4,
                        font=(FONT, 9)).pack(side="left", padx=(4, 12))
        self.run_buttons.append(self.make_button(controls, "▶  Run scalability test",
                                                 self.on_scalability, primary=True, side="left"))
        tk.Label(tab, text="Uses the seed, time limit, runs per algorithm and memory setting "
                           "from the left panel. Puzzles are generated with a unique solution.",
                 bg=NAVY, fg=MUTED, font=(FONT, 8)).pack(anchor="w", pady=(4, 4))

        columns = [("algorithm", "Algorithm", 95), ("size", "Size", 50), ("runs", "Runs", 45),
                   ("mean_time_ms", "Mean time (ms)", 105), ("std_time_ms", "Std. dev. (ms)", 100),
                   ("memory_mb", "Memory (MB)", 90), ("success_pct", "Success (%)", 85),
                   ("mean_final_cost", "Mean final cost", 105)]
        box, self.scale_table = self.make_table(tab, columns, 5)
        box.pack(fill="x", pady=(0, 4))
        chart = tk.Frame(tab, bg=NAVY)
        chart.pack(fill="both", expand=True)
        self.scale_fig, self.scale_canvas = self.make_figure(chart, 9, 3.6)
        buttons = tk.Frame(tab, bg=NAVY)
        buttons.pack(fill="x", pady=(4, 0))
        self.make_button(buttons, "Export scalability CSV",
                         lambda: self.export(self.scale_rows, "kenken_scalability.csv"), side="left")
        self.make_button(buttons, "Save charts PNG",
                         lambda: self.save_figure(self.scale_fig, "scalability.png"), side="left")

    # Run log tab: every single run
    def build_log_tab(self):
        """Build the Run log tab: one row per finished run, with export and clear buttons."""
        tab = self.new_tab("  Run log  ")
        columns = [("algorithm", "Algorithm", 90), ("puzzle", "Puzzle", 150), ("size", "Size", 50),
                   ("seed", "Seed", 50), ("solved", "Solved", 55), ("valid", "Valid", 55),
                   ("time_ms", "Time (ms)", 85), ("memory_mb", "Memory (MB)", 85),
                   ("steps", "Nodes / gens", 85), ("evaluations", "Evaluations", 85),
                   ("final_cost", "Final cost", 70), ("stop_reason", "Stop reason", 110)]
        box, self.log_table = self.make_table(tab, columns, 20)
        box.pack(fill="both", expand=True)
        buttons = tk.Frame(tab, bg=NAVY)
        buttons.pack(fill="x", pady=(6, 0))
        self.make_button(buttons, "Export all runs CSV",
                         lambda: self.export(self.run_rows, "kenken_runs.csv"), side="left")
        self.make_button(buttons, "Clear log", self.on_clear_log, side="left")

    # ---- small UI helpers

    def set_status(self, text, colour=TEXT):
        """Show `text` in the status line in the given colour."""
        self.status.configure(text=text, fg=colour)

    def set_busy(self, busy):
        """Disable the run and input buttons while a solver runs (busy=True) and enable Stop; undo it afterwards."""
        self.busy = busy
        state = "disabled" if busy else "normal"
        for b in self.run_buttons + self.input_buttons:
            b.configure(state=state)
        self.puzzle_box.configure(state="disabled" if busy else "readonly")
        self.stop_button.configure(state="normal" if busy else "disabled")

    def export(self, rows, name):
        """Ask for a file name and save `rows` as CSV; report the result in the status line."""
        path = export_csv(rows, name)
        if path:
            self.set_status(f"Saved {len(rows)} rows to {os.path.basename(path)}", GOOD)

    def save_figure(self, fig, name):
        """Ask for a file name and save the figure as a PNG image."""
        if fig is None:
            return
        path = filedialog.asksaveasfilename(defaultextension=".png", initialfile=name,
                                            filetypes=[("PNG image", "*.png")])
        if path:
            fig.savefig(path, dpi=150, bbox_inches="tight")
            self.set_status(f"Saved {os.path.basename(path)}", GOOD)

    def need_puzzle(self):
        """True if a puzzle is loaded; otherwise show an error message and return False."""
        if self.puzzle is None:
            messagebox.showerror("No puzzle", "Choose, open or generate a puzzle first.")
            return False
        return True

    def show_puzzle(self, p, name):
        """Make p the current puzzle: draw it on every board and show its name and size."""
        self.puzzle, self.puzzle_name = p, name
        self.board.draw(p)
        for algo, b in self.compare_boards.items():
            b.draw(p)
            self.compare_captions[algo].configure(text="")
        self.puzzle_info.configure(text=f"{name}\n{p.n}×{p.n} grid, {len(p.cages)} cages")
        self.set_status(f"{name} loaded: {p.n}×{p.n}, {len(p.cages)} cages.")

    # ---- input actions

    def load_selected(self):
        """Load the puzzle file chosen in the list; show an error if it cannot be read."""
        name = self.puzzle_box.get()
        if not name:
            return
        try:
            p = load_puzzle(os.path.join(DATA_DIR, name))
        except Exception as err:
            messagebox.showerror("Could not load puzzle", f"{name} could not be read:\n{err}")
            return
        self.show_puzzle(p, name)

    def on_open(self):
        """Let the user open any puzzle file; show an error if it is not a valid puzzle."""
        path = filedialog.askopenfilename(initialdir=DATA_DIR,
                                          filetypes=[("Puzzle files", "*.txt"), ("All files", "*.*")])
        if not path:
            return
        try:
            p = load_puzzle(path)
        except Exception as err:
            messagebox.showerror("Could not load puzzle",
                                 f"{os.path.basename(path)} is not a valid puzzle file:\n{err}")
            return
        self.puzzle_box.set("")
        self.show_puzzle(p, os.path.basename(path))

    def on_generate(self):
        """Check the size and seed, then generate a random puzzle with one solution in the background."""
        try:
            n, seed = self.gen_size.get(), self.gen_seed.get()
        except tk.TclError:
            messagebox.showerror("Invalid input", "Size and seed must be whole numbers.")
            return
        if not 3 <= n <= 9:
            messagebox.showerror("Invalid size", "Choose a size from 3 to 9.")
            return

        def job():
            """Generate the puzzle (runs in the worker thread)."""
            self.queue.put(("status", f"Generating a {n}×{n} puzzle with a unique solution…"))
            t, _ = generate_puzzle(n, random.Random(seed), time_limit=30,
                                   on_step=self.stop_check)
            return t

        def done(t):
            """Show the generated puzzle, or an error if none with one solution was found."""
            if t is None:
                messagebox.showerror("Generation failed", "No unique puzzle found. Try another seed.")
                return
            self.puzzle_box.set("")
            self.show_puzzle(tuple_to_puzzle(t), f"generated {n}x{n} (seed {seed})")

        self.start_job(job, done)

    def on_save_puzzle(self):
        """Save the current puzzle to a .txt file in the puzzle file format."""
        if not self.need_puzzle():
            return
        name = self.puzzle_name.replace(" ", "_").replace("(", "").replace(")", "")
        path = filedialog.asksaveasfilename(initialdir=DATA_DIR, defaultextension=".txt",
                                            initialfile=os.path.splitext(name)[0] + ".txt",
                                            filetypes=[("Puzzle files", "*.txt")])
        if not path:
            return
        save_puzzle(self.puzzle, path)
        self.puzzle_box.configure(values=puzzle_files())
        self.set_status(f"Saved puzzle to {os.path.basename(path)}", GOOD)

    # ---- settings shared by the run actions

    def read_settings(self):
        """Read seed, time limit, runs, memory, animation and delay. None (after an error message) if invalid."""
        try:
            s = {"seed": self.seed_var.get(), "time": self.time_var.get(),
                 "runs": self.runs_var.get(), "memory": self.memory_var.get(),
                 "animate": self.animate_var.get(), "delay": self.delay_var.get() / 1000}
        except tk.TclError:
            messagebox.showerror("Invalid input", "Seed, time limit and runs must be whole numbers.")
            return None
        if s["time"] < 1 or s["runs"] < 1:
            messagebox.showerror("Invalid input", "Time limit and runs must be at least 1.")
            return None
        return s

    def stop_check(self, *args):
        """on_step callback for timed runs: only checks the Stop button."""
        if self.stop_event.is_set():
            raise StopRun()

    # ---- Solve (one algorithm, animated)

    def on_solve(self):
        """Run the chosen algorithm on the current puzzle in the background and animate the search."""
        if not self.need_puzzle():
            return
        s = self.read_settings()
        if s is None:
            return
        algo, p, name = self.algo_box.get(), self.puzzle, self.puzzle_name
        self.history = []
        self.run_algo = algo
        self.clear_stats()
        self.stat_labels["algorithm"].configure(text=algo)
        self.stat_labels["state"].configure(text="running…", fg=MUTED)
        self.draw_convergence()
        self.tabs.select(0)

        def job():
            """Run the solver with a clock that leaves out the animation pauses (runs in the worker thread)."""
            paused = [0.0]                       # seconds spent in animation pauses so far
            last = [0.0]

            def clock():
                """The solver's clock: real time minus the animation pauses, so pausing to
                show a frame never uses up the solver's time limit."""
                return time.perf_counter() - paused[0]

            def on_step(grid, step, cost):
                """Called by the solver at every step: stop if asked, and send frames to the GUI while animating."""
                if self.stop_event.is_set():
                    raise StopRun()
                if not s["animate"]:
                    return
                now = time.perf_counter()
                if s["delay"] > 0 and paused[0] < MAX_PAUSE:
                    self.queue.put(("frame", [row[:] for row in grid], step, cost))
                    time.sleep(s["delay"])
                    paused[0] += time.perf_counter() - now
                elif now - last[0] > 0.1:            # no pause: show a frame at most 10 times a second
                    last[0] = now
                    self.queue.put(("frame", [row[:] for row in grid], step, cost))

            self.queue.put(("status", f"Running {algo} on {name}…"))
            result = run_one(algo, p, s["seed"], s["time"], on_step, memory=False, clock=clock)
            if s["memory"]:
                # tracemalloc slows Python down, so memory is measured in a second run
                # (same seed, no animation) and the time above stays accurate.
                self.queue.put(("status", f"{algo}: measuring memory…"))
                traced = run_one(algo, p, s["seed"], s["time"], self.stop_check, memory=True)
                result["memory_mb"] = traced["memory_mb"]
            return result

        def done(result):
            """Show the final grid, the result values and the convergence chart, and log the run."""
            row = make_run_row(algo, name, p, s["seed"], result)
            self.add_run(row)
            grid = to_rows(result["grid"], p.n)
            self.board.draw(p, grid)
            if result["history"]:
                self.history = list(enumerate(result["history"]))
            self.draw_convergence()
            ok = row["valid"] == "Yes"
            self.stat_labels["state"].configure(text="solved ✓" if ok else "not solved ✗",
                                                fg=GOOD if ok else BAD)
            self.stat_labels["time"].configure(text=row["time_ms"])
            self.stat_labels["memory"].configure(text=row["memory_mb"] or "not measured")
            self.stat_labels["steps"].configure(text=row["steps"])
            self.stat_labels["evals"].configure(text=row["evaluations"] or "–")
            self.stat_labels["cost"].configure(text=row["final_cost"] if row["final_cost"] != "" else "–")
            self.stat_labels["valid"].configure(text=row["valid"], fg=GOOD if ok else BAD)
            self.stat_labels["reason"].configure(text=row["stop_reason"])
            note = " (animation pauses not counted)" if s["animate"] and s["delay"] > 0 else ""
            self.set_status(f"{algo}: {'solved ✓' if ok else 'not solved ✗'} in "
                            f"{row['time_ms']} ms{note}", GOOD if ok else BAD)

        self.start_job(job, done)

    def clear_stats(self):
        """Reset every result value on the Solve tab to a dash."""
        for label in self.stat_labels.values():
            label.configure(text="–", fg=TEXT)

    def show_frame(self, grid, step, cost):
        """Show one animation frame: the grid, the step number and the cost (redraw the chart at most 4 times a second)."""
        p = self.puzzle
        self.board.draw(p, to_rows(grid, p.n))
        self.stat_labels["steps"].configure(text=step)
        if cost is not None:
            self.stat_labels["cost"].configure(text=cost)
            if time.perf_counter() - self.last_chart_draw > 0.25:
                self.draw_convergence()

    def draw_convergence(self):
        """Draw the best cost per generation of the current GA / MA run."""
        self.last_chart_draw = time.perf_counter()
        if self.solve_fig is None:
            return
        self.solve_fig.clear()
        ax = self.solve_fig.add_subplot(111)
        algo = self.run_algo or self.algo_box.get()
        if self.history:
            xs = [h[0] for h in self.history]
            ys = [h[1] for h in self.history]
            # a line needs two points, so a run with only generation 0 is drawn as a dot
            ax.plot(xs, ys, color=ALGO_COLOURS.get(algo, BLUE), label=algo,
                    marker="o" if len(xs) == 1 else None)
            if len(xs) == 1:
                ax.set_xlim(-0.5, 5)
                ax.set_ylim(-0.5, max(5, ys[0] + 1))
                if ys[0] == 0:
                    ax.text(0.5, 0.5, "Solved at generation 0:\na starting grid was already the solution.",
                            ha="center", va="center", transform=ax.transAxes, color="#667")
            ax.legend(loc="upper right")
        else:
            ax.text(0.5, 0.5, "Backtracking has no generations:\nsee the nodes count above."
                    if algo == "Backtracking" else "Press Solve to see the graph.",
                    ha="center", va="center", transform=ax.transAxes, color="#667")
        ax.set_xlabel("generation")
        ax.set_ylabel("best cost")
        ax.grid(alpha=0.3)
        self.solve_fig.tight_layout()
        self.solve_canvas.draw_idle()

    # ---- Compare (all algorithms, repeated runs)

    def repeated_runs(self, algo, p, name, s, label):
        """Run one algorithm `runs` times (seeds seed, seed+1, ...) plus one memory run."""
        runs = []
        repeats = s["runs"]
        for i in range(repeats):
            if self.stop_event.is_set():
                raise StopRun()
            seed = s["seed"] + i
            self.queue.put(("status", f"{label}: {algo} run {i + 1} of {repeats}…"))
            result = run_one(algo, p, seed, s["time"], self.stop_check, memory=False)
            runs.append(result)
            self.queue.put(("run", make_run_row(algo, name, p, seed, result)))
        memory = None
        if s["memory"]:
            self.queue.put(("status", f"{label}: {algo} memory run…"))
            memory = run_one(algo, p, s["seed"], s["time"], self.stop_check, memory=True)["memory_mb"]
        return runs, memory

    def on_compare(self):
        """Run all three algorithms on the current puzzle `runs` times each and compare them side by side."""
        if not self.need_puzzle():
            return
        s = self.read_settings()
        if s is None:
            return
        p, name = self.puzzle, self.puzzle_name
        for algo, b in self.compare_boards.items():
            b.draw(p)
            self.compare_captions[algo].configure(text="waiting…", fg=MUTED)
        self.tabs.select(1)

        def job():
            """Run every algorithm `runs` times and summarise each (runs in the worker thread)."""
            summary = []
            for algo in SOLVERS:
                runs, memory = self.repeated_runs(algo, p, name, s, "Compare")
                self.queue.put(("compare_board", algo, runs[0]))
                summary.append(summarise(algo, f"{p.n}x{p.n}", name, runs, memory))
            return summary

        def done(summary):
            """Fill the comparison table and charts and name the fastest fully successful algorithm."""
            self.compare_rows = summary
            self.compare_table.delete(*self.compare_table.get_children())
            for row in summary:
                self.compare_table.insert("", "end", values=[
                    row["algorithm"], row["runs"], row["mean_time_ms"], row["std_time_ms"],
                    row["memory_mb"] or "–", row["success_pct"], row["mean_final_cost"],
                    row["mean_steps"]])
            self.draw_compare_chart(summary)
            best = min(summary, key=lambda r: (-r["success_pct"], r["mean_time_ms"]))
            if best["success_pct"] == 100:
                verdict = f"Fastest fully successful: {best['algorithm']}."
            elif best["success_pct"] > 0:
                verdict = (f"None solved every run. Highest success rate: {best['algorithm']} "
                           f"({best['success_pct']}%).")
            else:
                verdict = "No algorithm solved it."
            self.set_status(f"Compared {len(summary)} algorithms on {name} "
                            f"({s['runs']} runs each). {verdict}",
                            GOOD if best["success_pct"] == 100 else BAD)

        self.start_job(job, done)

    def show_compare_board(self, algo, result):
        """Show an algorithm's final grid on its Compare board, with solved or not, time and seed."""
        p = self.puzzle
        grid = to_rows(result["grid"], p.n)
        self.compare_boards[algo].draw(p, grid)
        ok = is_valid_solution(p, grid)
        self.compare_captions[algo].configure(
            text=f"{'✓ solved' if ok else '✗ not solved'}  ·  {result['time'] * 1000:.1f} ms  ·  "
                 f"seed {self.seed_var.get() if algo != 'Backtracking' else '-'}",
            fg=GOOD if ok else BAD)

    def draw_compare_chart(self, summary):
        """Draw the Compare charts: mean time with std. dev., peak memory and success rate per algorithm."""
        if self.compare_fig is None:
            return
        fig = self.compare_fig
        fig.clear()
        names = [r["algorithm"] for r in summary]
        colours = [ALGO_COLOURS[n] for n in names]
        ax1, ax2, ax3 = fig.subplots(1, 3)
        ax1.bar(names, [r["mean_time_ms"] for r in summary],
                yerr=[r["std_time_ms"] for r in summary], color=colours, capsize=4)
        ax1.set_title("Mean time (ms) ± std. dev.", fontsize=9)
        mem = [r["memory_mb"] if r["memory_mb"] != "" else 0 for r in summary]
        ax2.bar(names, mem, color=colours)
        ax2.set_title("Peak memory (MB)", fontsize=9)
        ax3.bar(names, [r["success_pct"] for r in summary], color=colours)
        ax3.set_ylim(0, 105)
        ax3.set_title("Success rate (%)", fontsize=9)
        for ax in (ax1, ax2, ax3):
            ax.tick_params(labelsize=8)
            ax.grid(axis="y", alpha=0.3)
        fig.tight_layout()
        self.compare_canvas.draw_idle()

    # ---- Scalability (all algorithms, increasing size)

    def on_scalability(self):
        """Check the size range, then run every algorithm on generated puzzles of each size in the background."""
        s = self.read_settings()
        if s is None:
            return
        try:
            low, high, per = self.size_from.get(), self.size_to.get(), self.puzzles_per_size.get()
        except tk.TclError:
            messagebox.showerror("Invalid input", "Sizes and puzzles per size must be whole numbers.")
            return
        if not 3 <= low <= high <= 9 or per < 1:
            messagebox.showerror("Invalid input", "Choose sizes from 3 to 9 (from ≤ to) and at "
                                                  "least 1 puzzle per size.")
            return
        self.tabs.select(2)

        def job():
            """For each size, generate the puzzles, run every algorithm on them and summarise (worker thread)."""
            summary = []
            for n in range(low, high + 1):
                runs = {algo: [] for algo in SOLVERS}
                memories = {algo: [] for algo in SOLVERS}
                for k in range(per):
                    if self.stop_event.is_set():
                        raise StopRun()
                    self.queue.put(("status", f"Scalability: generating {n}×{n} puzzle {k + 1} of {per}…"))
                    t, _ = generate_puzzle(n, random.Random(1000 * n + k), time_limit=s["time"],
                                           on_step=self.stop_check)
                    if t is None:
                        continue
                    p = tuple_to_puzzle(t)
                    name = f"generated {n}x{n} #{k + 1}"
                    for algo in SOLVERS:
                        r, m = self.repeated_runs(algo, p, name, s, f"Scalability {n}×{n}")
                        runs[algo].extend(r)
                        if m is not None:
                            memories[algo].append(m)
                for algo in SOLVERS:
                    if runs[algo]:
                        memory = statistics.mean(memories[algo]) if memories[algo] else None
                        row = summarise(algo, n, f"{per} generated", runs[algo], memory)
                        summary.append(row)
                        self.queue.put(("scale_row", row))
            return summary

        self.scale_rows = []
        self.scale_table.delete(*self.scale_table.get_children())

        def done(summary):
            """Redraw the Scalability charts and report that the test finished."""
            self.draw_scale_chart(self.scale_rows)
            self.set_status(f"Scalability test finished: sizes {low}–{high}, {per} puzzle(s) per "
                            f"size, {s['runs']} run(s) per algorithm.", GOOD)

        self.start_job(job, done)

    def add_scale_row(self, row):
        """Add one summary row to the Scalability table and redraw the charts."""
        self.scale_rows.append(row)
        self.scale_table.insert("", "end", values=[
            row["algorithm"], f"{row['size']}x{row['size']}", row["runs"], row["mean_time_ms"],
            row["std_time_ms"], row["memory_mb"] or "–", row["success_pct"], row["mean_final_cost"]])
        self.draw_scale_chart(self.scale_rows)

    def draw_scale_chart(self, rows):
        """Draw time, memory, success rate and final cost against the puzzle size, one line per algorithm."""
        if self.scale_fig is None:
            return
        fig = self.scale_fig
        fig.clear()
        axes = fig.subplots(1, 4)
        specs = [("mean_time_ms", "Mean time (ms, log scale)"), ("memory_mb", "Peak memory (MB)"),
                 ("success_pct", "Success rate (%)"), ("mean_final_cost", "Mean final cost")]
        for ax, (key, title) in zip(axes, specs):
            for algo in SOLVERS:
                pts = [(r["size"], r[key]) for r in rows
                       if r["algorithm"] == algo and isinstance(r[key], (int, float))]
                if pts:
                    ax.plot([x for x, _ in pts], [y for _, y in pts], marker="o",
                            color=ALGO_COLOURS[algo], label=algo)
                    if key == "mean_time_ms":
                        # on a log scale the lower bar must stay above 0
                        stds = [r["std_time_ms"] for r in rows if r["algorithm"] == algo]
                        lower = [min(sd, 0.9 * y) for sd, (_, y) in zip(stds, pts)]
                        ax.errorbar([x for x, _ in pts], [y for _, y in pts],
                                    yerr=[lower, stds], fmt="none",
                                    ecolor=ALGO_COLOURS[algo], capsize=3)
            if key == "mean_time_ms" and any(r["mean_time_ms"] > 0 for r in rows):
                ax.set_yscale("log")
            if key == "success_pct":
                ax.set_ylim(-5, 105)
            ax.set_title(title, fontsize=9)
            ax.set_xlabel("puzzle size N", fontsize=8)
            ax.tick_params(labelsize=8)
            ax.grid(alpha=0.3)
        axes[0].legend(fontsize=7)
        fig.tight_layout()
        self.scale_canvas.draw_idle()

    # ---- Run log

    def add_run(self, row):
        """Add a finished run to the Run log table and keep it for the CSV export."""
        self.run_rows.append(row)
        self.log_table.insert("", "end", values=list(row.values()))
        self.log_table.yview_moveto(1)

    def on_clear_log(self):
        """Delete every row of the Run log."""
        self.run_rows.clear()
        self.log_table.delete(*self.log_table.get_children())
        self.set_status("Run log cleared.")

    # ---- background work

    def start_job(self, job, on_done):
        """Run job() in a worker thread; on_done(result) is called in the GUI thread."""
        if self.busy:
            return
        self.stop_event.clear()
        self.set_busy(True)

        def worker():
            """Run job and send its result, a stop or an error message back to the GUI through the queue."""
            try:
                self.queue.put(("done", on_done, job()))
            except StopRun:
                self.queue.put(("stopped",))
            except Exception as err:                 # show solver errors instead of crashing
                self.queue.put(("error", f"{type(err).__name__}: {err}"))

        threading.Thread(target=worker, daemon=True).start()

    def on_stop(self):
        """Ask the running solver to stop at its next step."""
        self.stop_event.set()
        self.set_status("Stopping…", MUTED)

    def poll(self):
        """Read the worker's messages. Only the newest animation frame is drawn."""
        frame = None
        try:
            while True:
                msg = self.queue.get_nowait()
                kind = msg[0]
                if kind == "frame":
                    frame = msg[1:]
                    if msg[3] is not None:
                        if self.history and self.history[-1][0] == msg[2]:
                            self.history.pop()       # a restart: same generation number, new cost
                        self.history.append((msg[2], msg[3]))
                elif kind == "status":
                    self.set_status(msg[1], MUTED)
                elif kind == "run":
                    self.add_run(msg[1])
                elif kind == "compare_board":
                    self.show_compare_board(msg[1], msg[2])
                elif kind == "scale_row":
                    self.add_scale_row(msg[1])
                elif kind == "done":
                    frame = None
                    self.set_busy(False)
                    msg[1](msg[2])
                elif kind == "stopped":
                    frame = None
                    self.set_busy(False)
                    self.stat_labels["state"].configure(text="stopped", fg=BAD)
                    self.set_status("Stopped by the user.", BAD)
                elif kind == "error":
                    frame = None
                    self.set_busy(False)
                    self.set_status("The solver stopped with an error.", BAD)
                    messagebox.showerror("Solver error", msg[1])
        except queue.Empty:
            pass
        if frame is not None and self.busy:
            self.show_frame(*frame)
        self.root.after(POLL_MS, self.poll)


if __name__ == "__main__":
    root = tk.Tk()
    KenKenApp(root)
    root.mainloop()
