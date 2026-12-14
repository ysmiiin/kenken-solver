# KenKen Solver

26CSCI05I Logic and Artificial Intelligence, Phase 2 (Project 9: KenKen solver).

The application solves KenKen puzzles from 3x3 to 9x9 with three algorithms and shows the solving
process in a desktop GUI:

- **Backtracking**: fills one cell at a time, always the empty cell with the fewest digits that still fit,
  and undoes a choice as soon as it breaks a row, column or cage rule.
- **Genetic algorithm (GA)**: evolves a population of full grids (every row a permutation of 1..n) with
  tournament selection, one-point row crossover, guided mutation, elitism and restarts.
- **Memetic algorithm (MA)**: the same GA, plus a short hill-climbing local search on every child.

## Project structure

```
KenKen solver GP_28/
├── src/                     all source code
│   ├── main.py              entry point: opens the GUI
│   ├── gui/                 the GUI
│   │   ├── app.py           the window (Tkinter + matplotlib)
│   │   └── app_solver.py    connects the GUI to the three solvers
│   ├── backtracking.py      Algorithm 1: backtracking
│   ├── genetic_algorithm.py Algorithm 2: genetic algorithm
│   ├── memetic_algorithm.py Algorithm 3: memetic algorithm
│   ├── kenken_puzzle.py     puzzle model, cost function, possible digits of each cell
│   ├── puzzle.py            Puzzle / Cage classes and the puzzle file reader
│   └── KenKen_exp/          puzzle generator and experiments
│       ├── generator.py     random puzzles with exactly one solution
│       └── experiments.py   repeated seeded runs, summary tables and charts
├── data/                    test puzzles kenken3.txt ... kenken9.txt
├── results/                 experiment results (CSV tables, charts, logs)
├── User Manual.pdf          how to install and use the program
├── requirements.txt         required Python libraries, with versions
└── README.md                this file
```

## Requirements

- **Python 3.13** (tested with 3.13.17) from python.org.
  During installation tick **"Add python.exe to PATH"** and keep **"tcl/tk and IDLE"** ticked:
  Tkinter (Tk 8.6) is needed for the GUI.
- **matplotlib 3.11.2** (listed in `requirements.txt`).

No other libraries are needed: the algorithms use only the Python standard library.

## Installation

Open a terminal in this folder (in VS Code: **Terminal > New Terminal**) and run:

```
pip install -r requirements.txt
```

## Running the application

From this folder:

```
python src/main.py
```

or from inside `src`:

```
cd src
python main.py
```

The paths contain spaces, so put them in quotes when you type them, for example
`cd "C:\Users\...\KenKen solver GP_28\src"`.

## Using the GUI

1. **Puzzle input**: choose a puzzle from `data/` (kenken3 ... kenken9), open any puzzle file, or
   generate a random puzzle of size 3 to 9 with a chosen seed. A generated puzzle can be saved.
2. **Algorithm**: choose Backtracking, GA or MA, the random seed and the time limit (default 60 s).
3. **Solve**: watch the board while it is solved. Wrong cells are shaded red; a valid solution turns green.
   The GA and MA also show the best cost of each generation.
4. **Results**: time, peak memory, nodes (backtracking) or generations (GA / MA), cost evaluations,
   final cost and whether the grid is a valid solution.
5. **Compare**: runs all three algorithms several times on the same puzzle and shows the boards side by
   side with mean time, standard deviation, memory and success rate.
6. **Scalability**: runs the algorithms on puzzles of increasing size and plots time, memory and
   success rate against the size.
7. **Export**: save any results table as CSV and any chart as PNG.

Invalid input (for example a size outside 3..9 or a file that cannot be read) is shown in an error message.
**Stop** ends a running solver.

## Puzzle file format

The first line is the size n. Every other line is one cage: its cells, its operation and its target.

```
4
[(0,0),(0,1),(1,1)] 'mult' 24
[(1,0),(2,0)] 'div' 2
[(0,2),(1,2)] 'sub' 2
```

Operations: `add`, `sub`, `mult`, `div`, and `''` for a single cell with a fixed digit.

## Tests

Each algorithm file checks itself when it is run directly (from inside `src`):

```
python kenken_puzzle.py
python backtracking.py
python KenKen_exp/generator.py
python genetic_algorithm.py
python memetic_algorithm.py
```

Every line should say `PASS`. `genetic_algorithm.py` and `memetic_algorithm.py` also open a chart;
close it to let the file finish.

## Experiments

Run from inside `src`:

| Command | What it runs | Time | Output folder |
|---|---|---|---|
| `python KenKen_exp/experiments.py` | Quick check: sizes 3 to 5, 3 seeds, 10 s per run | a few minutes | `results/quick/` |
| `python KenKen_exp/experiments.py full` | Final results: all test puzzles plus 5 generated puzzles per size 3 to 9, 30 seeds, 60 s per run | hours | `results/` |
| `python KenKen_exp/experiments.py 9x9` | The 9x9 puzzles again with only 4 runs at a time, so runs do not slow each other down | about an hour | `results/9x9/` |
| `python KenKen_exp/experiments.py stats` | Builds the final summary from the saved runs (`results/runs.csv`, with the 9x9 puzzles from `results/9x9/runs.csv`) and measures the memory; no timed run is repeated | 10 to 30 minutes | `results/summary_final.csv`, `results/by_size_final.png` |

Each run writes `runs.csv` (one row per run), `summary.csv` and the chart `by_size.png`.
For every puzzle and algorithm the summary gives:

- the success rate;
- the time: mean, median, standard deviation, best and worst;
- the nodes (backtracking), generations and cost evaluations (GA / MA): mean and standard deviation;
- the final cost, i.e. the solution quality (0 = solved): mean, median, standard deviation, best and worst;
- the peak memory (MB), measured with `tracemalloc` in one extra run per puzzle and algorithm, so that
  the timed runs are not slowed down by it.

The chart shows success rate, mean time, peak memory and mean final cost against the puzzle size, with
all three algorithms on the same axes. The results used in the report are `results/summary_final.csv`
and `results/by_size_final.png`.

## Data source

`kenken3.txt` to `kenken7.txt` are public demo puzzles from the JohnPapad KenKen repository [19].
`kenken8.txt` and `kenken9.txt` were made with `generator.py` and checked to have exactly one solution.
