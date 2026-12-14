# # Experiments (report Sections 4.3 and 4.4)
#
# The test set:
# * the public demo puzzles `kenken3 ... kenken7` from repository [19] (files in `data/`),
# * our own `kenken8` and `kenken9` (made with `generate_puzzle`, also in `data/`),
# * `PUZZLES_PER_SIZE` new puzzles with exactly one solution for every size 3x3 ... 9x9
#   (puzzle k of size n uses `random.Random(1000 * n + k)`, the same as the GUI's Scalability tab).
#
# Every solver runs **30 times per puzzle** (seeds 0 ... 29) with a 60 s limit per run. Backtracking does not
# use the seed (it always does the same search), so its 30 runs only measure the time more precisely.
# For each puzzle and algorithm we report the success rate; the time as mean, median, standard deviation,
# best and worst; the nodes expanded (backtracking), the generations and the cost evaluations (GA and MA)
# as mean and standard deviation; the final cost (solution quality: 0 = solved) as mean, median, standard
# deviation, best and worst; the best cost reached by failed runs (Section 4.4); and the peak memory.
#
# Memory is measured in one extra run per puzzle and algorithm (seed 0) with tracemalloc. tracemalloc
# slows a run down, so the timed runs are run without it.
#
# Every run is written to `results/runs.csv` as soon as it finishes, and the summary to `results/summary.csv`.
#
# How to run (from the `src` folder):
# * `python KenKen_exp/experiments.py` - a quick check (sizes 3 to 5, 3 seeds, 10 s), a few minutes.
# * `python KenKen_exp/experiments.py full` - the final results (all puzzles, 30 seeds, 60 s). This takes hours; the runs
#   are spread over several processes (`WORKERS`).
# * `python KenKen_exp/experiments.py stats` - rebuilds `results/summary_final.csv` and `results/by_size_final.png`
#   from the saved runs (`results/runs.csv`, with the 9x9 rows from `results/9x9/runs.csv`) and measures
#   the memory. No timed run is repeated.

import ast
import csv
import os
import random
import sys
import tracemalloc
from multiprocessing import Pool

# The solver files are one folder up, in src: add it so this file can also be run directly.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backtracking import solve
from KenKen_exp.generator import generate_puzzle
from genetic_algorithm import solve_ga
from memetic_algorithm import solve_ma
from kenken_puzzle import check, is_solution
from puzzle import load_puzzle, to_tuple

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(HERE, "..", "..", "data")
RESULTS_DIR = os.path.join(HERE, "..", "..", "results")
DEMO_FILES = ["kenken3.txt", "kenken4a.txt", "kenken4b.txt", "kenken5.txt", "kenken6.txt", "kenken7.txt"]
OWN_FILES = ["kenken8.txt", "kenken9.txt"]
ALGORITHMS = ["Backtracking", "GA", "MA"]
MA_K = 10                   # local search steps per child in the MA

def mean(values):
    """The average of a list of numbers: sum(s) / len(s)."""
    return sum(values) / len(values)


def std_dev(values):
    """Sample standard deviation. 0 for a single value."""
    if len(values) < 2:
        return 0.0
    m = mean(values)
    return (sum((v - m) ** 2 for v in values) / (len(values) - 1)) ** 0.5


def median(values):
    """The middle value of the sorted list (the mean of the two middle values for an even length)."""
    s = sorted(values)
    middle = len(s) // 2
    if len(s) % 2 == 1:
        return s[middle]
    return (s[middle - 1] + s[middle]) / 2

# ## The test puzzles

def file_puzzles(names, source):
    """[(name, source, puzzle)] for puzzle files in data/."""
    return [(name[:-4], source, to_tuple(load_puzzle(os.path.join(DATA_DIR, name)))) for name in names]


def make_generated(job):
    """job = (n, k, time_limit). Puzzle k of size n, with exactly one solution (None if none found)."""
    n, k, time_limit = job
    puzzle, solution = generate_puzzle(n, random.Random(1000 * n + k), time_limit=time_limit)
    return (f"gen{n}x{n}_{k + 1}", "generated", puzzle)


def generated_puzzles(sizes, per_size, time_limit, pool):
    """PUZZLES_PER_SIZE unique puzzles for every size, made in parallel."""
    jobs = [(n, k, time_limit) for n in sizes for k in range(per_size)]
    made = pool.map(make_generated, jobs, chunksize=1)
    for (n, k, _), (name, _, puzzle) in zip(jobs, made):
        if puzzle is None:
            print(f"  no unique {n}x{n} puzzle found for k = {k}, skipped")
    return [m for m in made if m[2] is not None]

# ## One run, and the summary of many runs

def run_once(job):
    """job = (algorithm, name, source, puzzle, seed, max_seconds). Run one solver once -> one row of runs.csv.
    A run counts as solved only if is_solution accepts the grid it returns."""
    algo, name, source, puzzle, seed, max_seconds = job
    row = {"puzzle": name, "source": source, "n": puzzle[0], "algorithm": algo, "seed": seed,
           "solved": False, "seconds": 0.0, "nodes": "", "generations": "", "evaluations": "",
           "best_cost": "", "restarts": ""}
    if algo == "Backtracking":
        r = solve(puzzle, time_limit=max_seconds)
        row["solved"] = r["solution"] is not None and is_solution(puzzle, r["solution"])
        row["nodes"] = r["nodes"]
    else:
        if algo == "GA":
            r = solve_ga(puzzle, seed=seed, max_seconds=max_seconds)
        else:
            r = solve_ma(puzzle, seed=seed, max_seconds=max_seconds, k=MA_K)
        row["solved"] = r["solved"] and is_solution(puzzle, r["best"])
        row["generations"] = r["generations"]
        row["evaluations"] = r["evaluations"]
        row["best_cost"] = r["best_cost"]
        row["restarts"] = r["restarts"]
    row["seconds"] = round(r["seconds"], 4)
    return row


def summarise(runs):
    """One summary row for the runs of one algorithm on one puzzle."""
    first = runs[0]
    row = {"puzzle": first["puzzle"], "source": first["source"], "n": first["n"],
           "algorithm": first["algorithm"], "runs": len(runs),
           "success_rate": round(mean([1 if r["solved"] else 0 for r in runs]), 4),
           "mean_seconds": round(mean([r["seconds"] for r in runs]), 4),
           "std_seconds": round(std_dev([r["seconds"] for r in runs]), 4)}
    for key in ["nodes", "generations", "evaluations"]:
        values = [r[key] for r in runs if r[key] != ""]
        row["mean_" + key] = round(mean(values), 1) if values else ""
        row["std_" + key] = round(std_dev(values), 1) if values else ""
    failed = [r["best_cost"] for r in runs if not r["solved"] and r["best_cost"] != ""]
    row["failed_runs"] = len([r for r in runs if not r["solved"]])
    row["failed_mean_best_cost"] = round(mean(failed), 2) if failed else ""

    # time: median, best (fastest) and worst (slowest) run
    seconds = [r["seconds"] for r in runs]
    row["median_seconds"] = round(median(seconds), 4)
    row["best_seconds"] = round(min(seconds), 4)
    row["worst_seconds"] = round(max(seconds), 4)

    # solution quality: the cost of the final grid (0 = solved). Backtracking returns a grid only
    # when it solves the puzzle, so its cost is 0 for a solved run and unknown otherwise.
    if first["algorithm"] == "Backtracking":
        costs = [0 for r in runs if r["solved"]]
    else:
        costs = [r["best_cost"] for r in runs if r["best_cost"] != ""]
    row["mean_final_cost"] = round(mean(costs), 2) if costs else ""
    row["median_final_cost"] = median(costs) if costs else ""
    row["std_final_cost"] = round(std_dev(costs), 2) if costs else ""
    row["best_final_cost"] = min(costs) if costs else ""
    row["worst_final_cost"] = max(costs) if costs else ""
    row["peak_memory_mb"] = ""                     # filled in by add_memory
    return row


def measure_memory(job):
    """job = (algorithm, name, puzzle, max_seconds). Run the solver once (seed 0) with tracemalloc on.
    Returns (name, algorithm, peak memory in MB)."""
    algo, name, puzzle, max_seconds = job
    tracemalloc.start()
    try:
        if algo == "Backtracking":
            solve(puzzle, time_limit=max_seconds)
        elif algo == "GA":
            solve_ga(puzzle, seed=0, max_seconds=max_seconds)
        else:
            solve_ma(puzzle, seed=0, max_seconds=max_seconds, k=MA_K)
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    return name, algo, round(peak / (1024 * 1024), 3)


def add_memory(summary, puzzles, max_seconds, pool):
    """Measure the peak memory of every algorithm on every puzzle and write it into the summary rows."""
    jobs = [(algo, name, puzzle, max_seconds) for name, source, puzzle in puzzles for algo in ALGORITHMS]
    print(f"Measuring memory: {len(jobs)} runs ...", flush=True)
    peaks = {}
    for i, (name, algo, mb) in enumerate(pool.imap_unordered(measure_memory, jobs), 1):
        peaks[(name, algo)] = mb
        if i % 20 == 0 or i == len(jobs):
            print(f"  {i} of {len(jobs)} memory runs done", flush=True)
    for row in summary:
        row["peak_memory_mb"] = peaks.get((row["puzzle"], row["algorithm"]), "")

if __name__ == "__main__":
    check("mean of 1, 2, 3", mean([1, 2, 3]), 2)
    check("standard deviation of 2, 4, 4, 4, 5, 5, 7, 9", round(std_dev([2, 4, 4, 4, 5, 5, 7, 9]), 4), 2.1381)
    check("standard deviation of one value", std_dev([5]), 0.0)
    runs = [{"puzzle": "p", "source": "s", "n": 3, "algorithm": "GA", "solved": True, "seconds": 1.0,
             "nodes": "", "generations": 2, "evaluations": 10, "best_cost": 0},
            {"puzzle": "p", "source": "s", "n": 3, "algorithm": "GA", "solved": False, "seconds": 3.0,
             "nodes": "", "generations": 4, "evaluations": 30, "best_cost": 2}]
    s = summarise(runs)
    check("summary: success rate", s["success_rate"], 0.5)
    check("summary: mean evaluations", s["mean_evaluations"], 20.0)
    check("summary: no nodes for the GA", s["mean_nodes"], "")
    check("summary: best cost of the failed run", s["failed_mean_best_cost"], 2.0)
    check("median of an odd number of values", median([3, 1, 2]), 2)
    check("median of an even number of values", median([4, 1, 3, 2]), 2.5)
    check("summary: median, best and worst time", (s["median_seconds"], s["best_seconds"], s["worst_seconds"]),
          (2.0, 1.0, 3.0))
    check("summary: best and worst final cost", (s["best_final_cost"], s["worst_final_cost"]), (0, 2))

# ## Run everything

def run_experiments(sizes, per_size, seeds, max_seconds, workers, out_dir=RESULTS_DIR,
                    demo_files=DEMO_FILES, own_files=OWN_FILES):
    """Run every algorithm on every puzzle once per seed; write runs.csv and summary.csv. Returns the summary."""
    os.makedirs(out_dir, exist_ok=True)
    with Pool(workers) as pool:
        print("Making the generated puzzles ...", flush=True)
        puzzles = (file_puzzles(demo_files, "demo [19]") + file_puzzles(own_files, "own file")
                   + generated_puzzles(sizes, per_size, max_seconds, pool))
        with open(os.path.join(out_dir, "puzzles.txt"), "w") as f:      # so every puzzle can be checked later
            for name, source, puzzle in puzzles:
                f.write(f"{name}\t{source}\t{puzzle!r}\n")
        print(f"{len(puzzles)} puzzles, {len(seeds)} runs per algorithm each", flush=True)

        jobs = [(algo, name, source, puzzle, seed, max_seconds)
                for name, source, puzzle in puzzles for algo in ALGORITHMS for seed in seeds]
        all_runs = []
        columns = ["puzzle", "source", "n", "algorithm", "seed", "solved", "seconds", "nodes",
                   "generations", "evaluations", "best_cost", "restarts"]
        with open(os.path.join(out_dir, "runs.csv"), "w", newline="") as f:
            writer = csv.DictWriter(f, columns)
            writer.writeheader()
            for i, row in enumerate(pool.imap_unordered(run_once, jobs), 1):
                writer.writerow(row)
                f.flush()
                all_runs.append(row)
                if i % 50 == 0 or i == len(jobs):
                    print(f"  {i} of {len(jobs)} runs done", flush=True)

        summary = []
        for name, source, puzzle in puzzles:
            for algo in ALGORITHMS:
                runs = [r for r in all_runs if r["puzzle"] == name and r["algorithm"] == algo]
                summary.append(summarise(runs))
        add_memory(summary, puzzles, max_seconds, pool)
    write_csv(summary, os.path.join(out_dir, "summary.csv"))
    return summary


def write_csv(rows, path):
    """Write a list of dicts as a CSV file, one column per key."""
    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def read_runs(path):
    """Read a runs.csv file and turn its values back into numbers and True / False."""
    with open(path) as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["n"] = int(r["n"])
        r["seed"] = int(r["seed"])
        r["solved"] = r["solved"] == "True"
        r["seconds"] = float(r["seconds"])
        for key in ["nodes", "generations", "evaluations", "best_cost", "restarts"]:
            if r[key] != "":
                r[key] = int(float(r[key]))
    return rows


def read_puzzles(path):
    """Read a puzzles.txt file written by run_experiments -> [(name, source, puzzle)]."""
    puzzles = []
    with open(path) as f:
        for line in f:
            name, source, text = line.rstrip("\n").split("\t")
            puzzles.append((name, source, ast.literal_eval(text)))
    return puzzles


def print_summary(summary):
    """Print the summary as a table: success rate, time (mean +- std. dev., median, best, worst),
    nodes, generations, evaluations, mean final cost and peak memory."""
    print(f"\n{'puzzle':14}{'algorithm':14}{'success':>8}{'time (s)':>17}{'median':>9}{'best':>9}{'worst':>9}"
          f"{'nodes':>12}{'generations':>13}{'evaluations':>13}{'cost':>7}{'memory MB':>11}")
    for r in summary:
        time_text = f"{r['mean_seconds']:.3f} +- {r['std_seconds']:.3f}"
        print(f"{r['puzzle']:14}{r['algorithm']:14}{r['success_rate']:>8.0%}{time_text:>17}"
              f"{r['median_seconds']:>9.3f}{r['best_seconds']:>9.3f}{r['worst_seconds']:>9.3f}"
              f"{str(r['mean_nodes']):>12}{str(r['mean_generations']):>13}{str(r['mean_evaluations']):>13}"
              f"{str(r['mean_final_cost']):>7}{str(r['peak_memory_mb']):>11}")


def plot_by_size(summary, path):
    """Success rate, mean time, peak memory and mean final cost against the puzzle size
    (mean over the puzzles of each size), all algorithms on the same axes."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    panels = [("success_rate", "success rate"), ("mean_seconds", "mean time (s, log scale)"),
              ("peak_memory_mb", "peak memory (MB)"), ("mean_final_cost", "mean final cost (0 = solved)")]
    fig, axes = plt.subplots(1, 4, figsize=(18, 3.8))
    for ax, (key, label) in zip(axes, panels):
        for algo in ALGORITHMS:
            sizes, values = [], []
            for n in sorted(set(r["n"] for r in summary if r["algorithm"] == algo)):
                v = [r[key] for r in summary if r["algorithm"] == algo and r["n"] == n
                     and r.get(key, "") != ""]
                if v:                                  # skip sizes with no value (e.g. no memory run)
                    sizes.append(n)
                    values.append(mean([float(x) for x in v]))
            if sizes:
                ax.plot(sizes, values, marker="o", label=algo)
        ax.set_xlabel("puzzle size N")
        ax.set_ylabel(label)
        ax.legend()
    axes[0].set_ylim(0, 1.05)
    axes[1].set_yscale("log")
    fig.tight_layout()
    fig.savefig(path, dpi=300)

if __name__ == "__main__":
    MODE = sys.argv[1] if len(sys.argv) > 1 else "quick"
    if MODE == "stats":
        # The final summary from the saved runs: results/runs.csv with its 9x9 puzzles replaced by the
        # rerun in results/9x9/runs.csv, plus one memory run per puzzle and algorithm.
        nine_puzzles = read_puzzles(os.path.join(RESULTS_DIR, "9x9", "puzzles.txt"))
        nine_names = set(name for name, source, puzzle in nine_puzzles)
        puzzles = [p for p in read_puzzles(os.path.join(RESULTS_DIR, "puzzles.txt"))
                   if p[0] not in nine_names] + nine_puzzles
        all_runs = ([r for r in read_runs(os.path.join(RESULTS_DIR, "runs.csv")) if r["puzzle"] not in nine_names]
                    + read_runs(os.path.join(RESULTS_DIR, "9x9", "runs.csv")))
        summary = []
        for name, source, puzzle in puzzles:
            for algo in ALGORITHMS:
                runs = [r for r in all_runs if r["puzzle"] == name and r["algorithm"] == algo]
                summary.append(summarise(runs))
        # 4 memory runs at a time, so the runs do not slow each other down (as for the 9x9 rerun)
        with Pool(4) as pool:
            add_memory(summary, puzzles, 60, pool)
        write_csv(summary, os.path.join(RESULTS_DIR, "summary_final.csv"))
        plot_by_size(summary, os.path.join(RESULTS_DIR, "by_size_final.png"))
        print_summary(summary)
        print("Wrote summary_final.csv and by_size_final.png")
        sys.exit()
    DEMO, OWN = DEMO_FILES, OWN_FILES
    WORKERS = max(1, min(16, (os.cpu_count() or 2) - 2))
    if MODE == "full":
        SIZES = range(3, 10)
        PUZZLES_PER_SIZE = 5
        SEEDS = range(30)
        MAX_SECONDS = 60
        OUT_DIR = RESULTS_DIR
    elif MODE == "9x9":
        # The 9x9 puzzles again with only 4 runs at a time: with 16 at once every run was about
        # 1.9x slower, so some runs hit the 60 s limit only because they shared the CPU.
        SIZES = range(9, 10)
        PUZZLES_PER_SIZE = 5
        SEEDS = range(30)
        MAX_SECONDS = 60
        OUT_DIR = os.path.join(RESULTS_DIR, "9x9")
        DEMO, OWN = [], ["kenken9.txt"]
        WORKERS = 4
    else:                                   # quick check
        SIZES = range(3, 6)
        PUZZLES_PER_SIZE = 1
        SEEDS = range(3)
        MAX_SECONDS = 10
        OUT_DIR = os.path.join(RESULTS_DIR, "quick")

    summary = run_experiments(SIZES, PUZZLES_PER_SIZE, SEEDS, MAX_SECONDS, WORKERS, OUT_DIR, DEMO, OWN)
    print_summary(summary)
    if MODE != "9x9":
        plot_by_size(summary, os.path.join(OUT_DIR, "by_size.png"))
    print(f"\nResults written to {os.path.abspath(OUT_DIR)}")
