"""KenKen Solver GUI: load a puzzle, run Backtracking, GA or MA, watch it solve,
compare the three algorithms and export the results to CSV."""

import csv
import importlib
import os
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

from puzzle import load_puzzle, rows_cols_valid, cage_valid


# ---------------------------------------------------------------- settings ---

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")

# Algorithm name shown in the GUI -> (module file, function name).
# Change these if a teammate names their file or function differently.
SOLVERS = {
    "Backtracking": ("backtracking", "solve"),
    "GA": ("ga", "solve"),
    "MA": ("ma", "solve"),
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

FONT = "Segoe UI"
SHOW = {"+": "+", "-": "−", "*": "×", "/": "÷", "=": ""}
BOARD = 440          # board size in pixels
MARGIN = 14          # space around the board
DRAW_EVERY = 25      # during animation, redraw once every this many steps


# ----------------------------------------------------------------- helpers ---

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
    """Check the rows, columns and every cage of a filled grid."""
    if any(0 in row for row in grid):
        return False
    return rows_cols_valid(grid, p.n) and all(cage_valid(c, grid) for c in p.cages)


def get_solver(name):
    """Import the solver for an algorithm name, or return None if it is missing."""
    module_name, func_name = SOLVERS[name]
    try:
        module = importlib.import_module(module_name)
        return getattr(module, func_name)
    except (ImportError, AttributeError):
        return None


# --------------------------------------------------------------------- app ---

class KenKenApp:
    """Main window: control panel on the left, board and results on the right."""

    def __init__(self, root):
        self.root = root
        self.puzzle = None
        self.results = []          # one dict per finished run, for the table and CSV
        self.step_count = 0

        root.title("KenKen Solver")
        root.configure(bg=NAVY)
        root.minsize(900, 640)
        self.setup_styles()
        self.build_panel()
        self.build_main_area()
        self.set_status("Choose a puzzle to begin.")

    # ---- look and feel

    def setup_styles(self):
        """Theme the ttk widgets (dropdowns, spinbox, table) to match the navy look."""
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TCombobox", fieldbackground="white", padding=4)
        style.configure("TSpinbox", fieldbackground="white", padding=4)
        style.configure("Treeview", font=(FONT, 10), rowheight=26,
                        background="white", fieldbackground="white")
        style.configure("Treeview.Heading", font=(FONT, 10, "bold"),
                        background=NAVY_LIGHT, foreground=TEXT, relief="flat")
        style.map("Treeview.Heading", background=[("active", NAVY_HOVER)])
        style.map("Treeview", background=[("selected", BLUE)])

    def make_button(self, parent, text, command, primary=False):
        """A flat coloured button that lightens when the mouse is over it."""
        bg, hover = (BLUE, BLUE_HOVER) if primary else (NAVY_LIGHT, NAVY_HOVER)
        btn = tk.Button(parent, text=text, command=command, bg=bg, fg="white",
                        activebackground=hover, activeforeground="white",
                        font=(FONT, 10, "bold"), relief="flat", bd=0,
                        padx=10, pady=8, cursor="hand2")
        btn.bind("<Enter>", lambda e: btn.configure(bg=hover))
        btn.bind("<Leave>", lambda e: btn.configure(bg=bg))
        btn.pack(fill="x", pady=4)
        return btn

    def section_label(self, text):
        tk.Label(self.panel, text=text, bg=NAVY, fg=MUTED,
                 font=(FONT, 9, "bold")).pack(anchor="w", pady=(14, 4))

    # ---- left panel

    def build_panel(self):
        self.panel = tk.Frame(self.root, bg=NAVY, padx=20, pady=20, width=230)
        self.panel.pack(side="left", fill="y")
        self.panel.pack_propagate(False)

        tk.Label(self.panel, text="🧠 KenKen Solver", bg=NAVY, fg=TEXT,
                 font=(FONT, 16, "bold")).pack(anchor="w")
        tk.Label(self.panel, text="Backtracking · GA · MA", bg=NAVY, fg=MUTED,
                 font=(FONT, 10)).pack(anchor="w")

        self.section_label("PUZZLE")
        self.puzzle_box = ttk.Combobox(self.panel, values=puzzle_files(),
                                       state="readonly", font=(FONT, 10))
        self.puzzle_box.pack(fill="x")
        self.puzzle_box.bind("<<ComboboxSelected>>", lambda e: self.load_selected())

        self.section_label("ALGORITHM")
        self.algo_box = ttk.Combobox(self.panel, values=list(SOLVERS),
                                     state="readonly", font=(FONT, 10))
        self.algo_box.current(0)
        self.algo_box.pack(fill="x")

        self.section_label("RANDOM SEED")
        self.seed_var = tk.IntVar(value=1)
        ttk.Spinbox(self.panel, from_=1, to=1000, textvariable=self.seed_var,
                    font=(FONT, 10)).pack(fill="x")

        self.animate_var = tk.BooleanVar(value=True)
        tk.Checkbutton(self.panel, text="Animate solving",
                       variable=self.animate_var, bg=NAVY, fg=TEXT,
                       selectcolor=NAVY_LIGHT, activebackground=NAVY,
                       activeforeground=TEXT, font=(FONT, 9)).pack(anchor="w", pady=(10, 6))

        self.buttons = [
            self.make_button(self.panel, "▶  Solve", self.on_solve, primary=True),
            self.make_button(self.panel, "⇄  Compare all", self.on_compare),
            self.make_button(self.panel, "⤓  Export CSV", self.on_export),
            self.make_button(self.panel, "✕  Clear results", self.on_clear),
        ]

    # ---- right side: board, status line, results table

    def build_main_area(self):
        main = tk.Frame(self.root, bg=NAVY, padx=10, pady=20)
        main.pack(side="left", fill="both", expand=True)

        self.canvas = tk.Canvas(main, width=BOARD, height=BOARD, bg="white",
                                highlightthickness=0)
        self.canvas.pack(pady=(0, 10))

        self.status = tk.Label(main, text="", bg=NAVY, fg=TEXT, font=(FONT, 10))
        self.status.pack(fill="x", pady=(0, 10))

        columns = ("algorithm", "puzzle", "seed", "solved", "valid",
                   "time", "steps", "evals")
        headings = ("Algorithm", "Puzzle", "Seed", "Solved", "Valid",
                    "Time (s)", "Nodes / Gens", "Evaluations")
        widths = (100, 100, 50, 60, 60, 80, 100, 100)
        self.table = ttk.Treeview(main, columns=columns, show="headings", height=6)
        for col, head, w in zip(columns, headings, widths):
            self.table.heading(col, text=head)
            self.table.column(col, width=w, anchor="center")
        self.table.pack(fill="both", expand=True)

    def set_status(self, text, colour=TEXT):
        self.status.configure(text=text, fg=colour)

    # ---- drawing

    def draw_puzzle(self, p, grid=None):
        """Draw the grid, the cage borders and labels, and the numbers if a grid is given."""
        c = self.canvas
        c.delete("all")
        n = p.n
        size = (BOARD - 2 * MARGIN) // n

        def corner(r, col):
            return MARGIN + col * size, MARGIN + r * size

        # thin cell lines
        for r in range(n):
            for col in range(n):
                x, y = corner(r, col)
                c.create_rectangle(x, y, x + size, y + size, outline=CELL_LINE)

        # numbers (drawn before the borders so the borders stay on top)
        if grid is not None:
            for r in range(n):
                for col in range(n):
                    v = grid[r][col]
                    if v:
                        x, y = corner(r, col)
                        c.create_text(x + size // 2, y + size // 2 + 4, text=str(v),
                                      fill=BLUE, font=(FONT, max(10, size // 3), "bold"))

        # thick cage borders: draw a side when the neighbour is in another cage
        for cage in p.cages:
            cells = set(cage.cells)
            for (r, col) in cage.cells:
                x, y = corner(r, col)
                sides = [((r - 1, col), (x, y, x + size, y)),
                         ((r + 1, col), (x, y + size, x + size, y + size)),
                         ((r, col - 1), (x, y, x, y + size)),
                         ((r, col + 1), (x + size, y, x + size, y + size))]
                for neighbour, line in sides:
                    if neighbour not in cells:
                        c.create_line(*line, width=3, fill=CAGE, capstyle="projecting")

        # cage labels in each cage's top-left cell
        for cage in p.cages:
            r, col = min(cage.cells)
            x, y = corner(r, col)
            c.create_text(x + 5, y + 4, text=f"{cage.target}{SHOW[cage.op]}",
                          anchor="nw", fill=CAGE, font=(FONT, max(8, size // 7), "bold"))

    # ---- actions

    def load_selected(self):
        """Load the puzzle chosen in the dropdown and draw it. Returns True on success."""
        name = self.puzzle_box.get()
        if not name:
            messagebox.showerror("No puzzle", "Please choose a puzzle first.")
            return False
        try:
            self.puzzle = load_puzzle(os.path.join(DATA_DIR, name))
        except Exception as err:
            messagebox.showerror("Could not load puzzle", f"{name} could not be read:\n{err}")
            return False
        self.draw_puzzle(self.puzzle)
        self.set_status(f"{name} loaded: {self.puzzle.n}×{self.puzzle.n}, "
                        f"{len(self.puzzle.cages)} cages.")
        return True

    def run_algorithm(self, algo, animate):
        """Run one solver on the current puzzle, show its grid and add a table row."""
        solve = get_solver(algo)
        if solve is None:
            module_name, func_name = SOLVERS[algo]
            messagebox.showerror("Solver not found",
                                 f"Could not find {func_name}() in {module_name}.py.\n"
                                 f"Make sure the file is in the src folder.")
            return None

        p = self.puzzle
        self.step_count = 0

        def on_step(grid):
            self.step_count += 1
            if self.step_count % DRAW_EVERY == 0:
                self.draw_puzzle(p, to_rows(grid, p.n))
                self.root.update()

        self.set_status(f"Running {algo}…", MUTED)
        self.root.update()
        try:
            result = solve(p, seed=self.seed_var.get(),
                           on_step=on_step if animate else None)
        except Exception as err:
            messagebox.showerror(f"{algo} failed", f"The solver stopped with an error:\n{err}")
            self.set_status(f"{algo} stopped with an error.", BAD)
            return None

        grid = to_rows(result["grid"], p.n)
        valid = is_valid_solution(p, grid)
        self.draw_puzzle(p, grid)

        row = {
            "algorithm": algo,
            "puzzle": self.puzzle_box.get(),
            "seed": self.seed_var.get(),
            "solved": "Yes" if result.get("solved") else "No",
            "valid": "Yes" if valid else "No",
            "time": round(result.get("time", 0), 4),
            "steps": result.get("steps", ""),
            "evals": result.get("evals", ""),
        }
        self.results.append(row)
        self.table.insert("", "end", values=list(row.values()))
        return row

    def set_buttons(self, enabled):
        for b in self.buttons:
            b.configure(state="normal" if enabled else "disabled")

    def on_solve(self):
        if not self.load_selected():
            return
        self.set_buttons(False)
        row = self.run_algorithm(self.algo_box.get(), self.animate_var.get())
        self.set_buttons(True)
        if row:
            ok = row["valid"] == "Yes"
            self.set_status(f"{row['algorithm']}: {'solved ✓' if ok else 'not solved ✗'} "
                            f"in {row['time']} s", GOOD if ok else BAD)

    def on_compare(self):
        """Run all three algorithms on the same puzzle and seed, one after another."""
        if not self.load_selected():
            return
        self.set_buttons(False)
        done = []
        for algo in SOLVERS:
            row = self.run_algorithm(algo, animate=False)
            if row:
                done.append(f"{algo} {'✓' if row['valid'] == 'Yes' else '✗'}")
        self.set_buttons(True)
        if done:
            self.set_status("Compared: " + "   ".join(done))

    def on_export(self):
        if not self.results:
            messagebox.showinfo("Nothing to export", "Run a solver first, then export.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".csv",
                                            filetypes=[("CSV files", "*.csv")],
                                            initialfile="kenken_results.csv")
        if not path:
            return
        try:
            with open(path, "w", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=list(self.results[0]))
                writer.writeheader()
                writer.writerows(self.results)
        except OSError as err:
            messagebox.showerror("Export failed", str(err))
            return
        self.set_status(f"Saved {len(self.results)} results to {os.path.basename(path)}", GOOD)

    def on_clear(self):
        self.results.clear()
        self.table.delete(*self.table.get_children())
        self.set_status("Results cleared.")


if __name__ == "__main__":
    root = tk.Tk()
    KenKenApp(root)
    root.mainloop()
