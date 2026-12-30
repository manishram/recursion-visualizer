# Python Recursion Visualizer (LeetCode Hard Ready)

An interactive, zero-dependency Python recursion & DP execution visualizer that generates a **self-contained HTML/SVG** view you can open directly in any browser.

Unlike standard recursion tree tools that only show `f(n)` labels, every node renders a **live annotated copy of the function's source code**, showing:

- **Input arguments** bound to each call frame
- **Base-case & conditional evaluations** inline (`i > j` → `2 > 1 -> True • BASE CASE`, `s[i] == s[j]` → `'#' == '#' -> True`)
- **Line-by-line state diffs** (locals, `nonlocal` closures, `self.*` attributes, and 2D boards like N-Queens / Sudoku)
- **Call arrows** from the exact calling line in the parent frame to the child's inputs
- **Return arrows** looping back to the exact waiting line with the returned value (`↩ 35`)
- **`@cache` / `@lru_cache` detection & toggle** with purple `⚡ CACHE HIT` cards and `Total Calls / Executed / Cached / Unique States` counters
- **Full Tree View** (with loop `Pass #1/#2/...` switcher) & **Step-by-Step Debugger Mode**

---

## Screenshots

### Step-by-Step Execution & Live Return Arrows (`LC 312: Burst Balloons`)
Step forward/backward through execution as call arrows shoot down from the active line, return arrows carry values back up, and the Inspector tracks the active call stack and variables:

![Step-by-step execution view of Burst Balloons](docs/screenshots/burst_balloons_step.png)

### Full Recursion Tree with `@cache` Hits (`LC 312: Burst Balloons`)
See all 22 calls (`11` executed + `11` cached) and `11` unique `(l, r)` states laid out together:

![Full tree view of Burst Balloons](docs/screenshots/burst_balloons_full.png)

### Toggle Cached Calls OFF (`H` key or `⚡ Cached` button)
Hide memoized `⚡ CACHE HIT` nodes to focus purely on executed subproblems while keeping inline `cached hidden` indicators:

![Burst Balloons with cached nodes toggled off](docs/screenshots/burst_balloons_cached_off.png)

### Backtracking & Live 2D Grid State (`LC 51: N-Queens`)
Watch shared sets (`cols`, `posDiag`, `negDiag`) and the 2D `board` update in place and restore during backtracking:

![N-Queens backtracking visualization](docs/screenshots/n_queens_backtracking.png)

---

## Requirements

- **Python 3.10+** (tested on Python 3.13)
- **Zero external packages required** — uses only the Python standard library and outputs standalone offline HTML.

---

## Quick Start

```powershell
# Clone the repo and enter it
cd "recursion visualizer"

# List built-in LeetCode Hard presets
python recursion_visualizer.py --list-examples

# Run a preset and open it in your browser
python recursion_visualizer.py --example burst_balloons
python recursion_visualizer.py --example n_queens
```

---

## Visualize Your Own Solution

Standard LeetCode types (`List`, `Dict`, `Set`, `Tuple`, `Optional`, `defaultdict`, `Counter`, `deque`, `cache`, `lru_cache`, `TreeNode`, `ListNode`, `Node`, `build_tree`, `build_list`, `build_graph`) are automatically pre-loaded.

### Run on a Python File

```powershell
# With a Solution class and explicit call
python recursion_visualizer.py my_solution.py --call "Solution().maxCoins([3, 1, 5])"

# PowerShell string arguments: wrap --call in double quotes with single quotes inside!
# (PowerShell strips inner "..." inside '...', which causes NameError)
python recursion_visualizer.py my_solution.py --call "Solution().longestPalindrome('babad')"

# Interactive prompt (no --call needed) or run a file that already calls the function at bottom
python recursion_visualizer.py my_solution.py
```

### Paste Code or Pass Inline

```powershell
# Paste code interactively in terminal
python recursion_visualizer.py --paste

# Inline snippet
python recursion_visualizer.py --code "def fib(n): return n if n <= 1 else fib(n-1)+fib(n-2)" --call "fib(4)"
```

### CLI Options

| Flag | Description | Default |
| :--- | :--- | :--- |
| `--call`, `-c` | Call expression to evaluate and trace | *(auto / interactive)* |
| `--example`, `-e` | Run a built-in LeetCode Hard preset | `None` |
| `--list-examples` | Print all available built-in presets | `False` |
| `--output`, `-o` | Output HTML file path | `outputs/<name>.html` |
| `--no-open` | Generate HTML without launching browser | `False` |
| `--max-frames` | Safety cap on traced call frames | `250` |
| `--max-steps` | Safety cap on traced execution events | `4000` |
| `--title` | Custom page title in the UI | Call expression / filename |

---

## Built-in LeetCode Hard Presets

| Preset Key | Problem | Concepts Highlighted |
| :--- | :--- | :--- |
| `n_queens` | LC 51 — N-Queens | Shared sets, 2D board mutations & backtracking restores |
| `burst_balloons` | LC 312 — Burst Balloons | Interval DP with `@cache`, loop + 2 calls on one line |
| `regex_matching` | LC 10 — Regular Expression Matching | `@lru_cache`, short-circuit `or`/`and` branching |
| `max_path_sum` | LC 124 — Binary Tree Maximum Path Sum | `TreeNode` post-order DFS + `nonlocal` tracking |
| `word_break_ii` | LC 140 — Word Break II | Memoized DFS returning list combinations |
| `edit_distance` | LC 72 — Edit Distance | 3-branch DP with overlapping `@cache` hits |
| `expression_add_ops` | LC 282 — Expression Add Operators | Multi-branch DFS tracking `prev` for `*` precedence |
| `sudoku_mini` | LC 37 Style — 4x4 Sudoku Solver | In-place grid backtracking returning early boolean `True`/`False` |

---

## Python API

```python
from recursion_visualizer import visualize_code

code = """
from functools import cache

class Solution:
    def maxCoins(self, numz: list[int]) -> int:
        nums = [1, *numz, 1]

        @cache
        def f(i, j):
            if i > j:
                return 0
            points = float('-inf')
            for ind in range(i, j + 1):
                points = max(points, nums[i - 1] * nums[ind] * nums[j + 1] + f(i, ind - 1) + f(ind + 1, j))
            return points

        return f(1, len(nums) - 2)
"""

visualize_code(code, "Solution().maxCoins([3, 1, 5])", output="outputs/burst.html")
```

---

## Browser Controls & Keyboard Shortcuts

- **Pan / Zoom:** Drag canvas background to pan, scroll wheel to zoom, or click anywhere on the **Minimap**.
- **`M`:** Toggle between **Full Tree** and **Step-by-Step** playback.
- **`←` / `→`:** Step backward / forward.
- **`Space`:** Play / Pause stepping.
- **`Next Base` / `Next Return`:** Jump directly to the next base-case/cache hit or child return arrow.
- **`H` (`⚡ Cached`):** Toggle `@cache` / `@lru_cache` nodes ON/OFF.
- **`F`:** Fit the entire recursion tree in the viewport.
- **`Compact`:** Collapse unvisited code lines and variable footers on large trees.
- **`[-]` on card header:** Collapse or expand a specific subtree.
- **Hover any call chip or arrow:** Spotlight that exact Call + Return loop.

---

## Project Structure

```text
.
├── __init__.py
├── tracer.py                  # sys.settrace + AST execution tracer & @cache hook
├── html_renderer.py           # Self-contained interactive HTML/CSS/SVG/JS generator
├── recursion_visualizer.py    # CLI & Python API entry point
├── examples_leetcode_hard.py  # Built-in LeetCode Hard recursion presets
├── docs/screenshots/          # README screenshots
└── tests/
    └── test_tracer.py         # Unit & integration tests
```

## Running Tests

```powershell
python -m unittest discover -s tests -v
```
