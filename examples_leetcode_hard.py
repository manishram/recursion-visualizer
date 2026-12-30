"""Curated LeetCode Hard (and complex) recursion presets for learning and debugging."""

from __future__ import annotations

from typing import Dict


EXAMPLES: Dict[str, Dict[str, str]] = {
    "n_queens": {
        "title": "LC 51: N-Queens (n=4)",
        "description": "Backtracking with shared sets, 2D board state mutations, pruning, and base-case snapshots.",
        "call": "Solution().solveNQueens(4)",
        "code": '''
class Solution:
    def solveNQueens(self, n: int) -> List[List[str]]:
        cols = set()
        posDiag = set()
        negDiag = set()
        res = []
        board = [["."] * n for _ in range(n)]

        def backtrack(r):
            if r == n:
                res.append(["".join(row) for row in board])
                return
            for c in range(n):
                if c in cols or (r + c) in posDiag or (r - c) in negDiag:
                    continue
                cols.add(c)
                posDiag.add(r + c)
                negDiag.add(r - c)
                board[r][c] = "Q"
                backtrack(r + 1)
                cols.remove(c)
                posDiag.remove(r + c)
                negDiag.remove(r - c)
                board[r][c] = "."

        backtrack(0)
        return res
''',
    },
    "burst_balloons": {
        "title": "LC 312: Burst Balloons ([3, 1, 5])",
        "description": "Interval DP with @cache, loop splitting at k, and two recursive calls on one line.",
        "call": "Solution().maxCoins([3, 1, 5])",
        "code": '''
from functools import cache

class Solution:
    def maxCoins(self, nums: List[int]) -> int:
        nums = [1] + nums + [1]

        @cache
        def dp(l, r):
            if l > r:
                return 0
            best = 0
            for k in range(l, r + 1):
                coins = nums[l - 1] * nums[k] * nums[r + 1]
                best = max(best, dp(l, k - 1) + dp(k + 1, r) + coins)
            return best

        return dp(1, len(nums) - 2)
''',
    },
    "regex_matching": {
        "title": "LC 10: Regular Expression Matching",
        "description": "Memoized 2-pointer recursion with Kleene star branching and short-circuit boolean logic.",
        "call": 'Solution().isMatch("aab", "c*a*b")',
        "code": '''
from functools import lru_cache

class Solution:
    def isMatch(self, s: str, p: str) -> bool:
        @lru_cache(None)
        def dp(i, j):
            if j == len(p):
                return i == len(s)
            match = i < len(s) and (s[i] == p[j] or p[j] == ".")
            if j + 1 < len(p) and p[j + 1] == "*":
                return dp(i, j + 2) or (match and dp(i + 1, j))
            return match and dp(i + 1, j + 1)

        return dp(0, 0)
''',
    },
    "max_path_sum": {
        "title": "LC 124: Binary Tree Maximum Path Sum",
        "description": "Post-order TreeNode recursion updating nonlocal max_sum while returning upward branch gain.",
        "call": "Solution().maxPathSum(build_tree([-10, 9, 20, None, None, 15, 7]))",
        "code": '''
class Solution:
    def maxPathSum(self, root: Optional[TreeNode]) -> int:
        max_sum = float("-inf")

        def dfs(node):
            nonlocal max_sum
            if not node:
                return 0
            left_gain = max(dfs(node.left), 0)
            right_gain = max(dfs(node.right), 0)
            through_node = node.val + left_gain + right_gain
            max_sum = max(max_sum, through_node)
            return node.val + max(left_gain, right_gain)

        dfs(root)
        return max_sum
''',
    },
    "word_break_ii": {
        "title": "LC 140: Word Break II",
        "description": "Memoized DFS returning lists of valid sentences from each suffix index.",
        "call": 'Solution().wordBreak("catsanddog", ["cat", "cats", "and", "sand", "dog"])',
        "code": '''
from functools import cache

class Solution:
    def wordBreak(self, s: str, wordDict: List[str]) -> List[str]:
        words = set(wordDict)

        @cache
        def dfs(start):
            if start == len(s):
                return [""]
            res = []
            for end in range(start + 1, len(s) + 1):
                prefix = s[start:end]
                if prefix in words:
                    for sub in dfs(end):
                        sentence = prefix if not sub else prefix + " " + sub
                        res.append(sentence)
            return res

        return dfs(0)
''',
    },
    "edit_distance": {
        "title": "LC 72: Edit Distance ('ros' -> 'horse')",
        "description": "3-way recursive DP (insert/delete/replace) showing overlapping subproblems and @cache hits.",
        "call": 'Solution().minDistance("ros", "horse")',
        "code": '''
from functools import cache

class Solution:
    def minDistance(self, word1: str, word2: str) -> int:
        @cache
        def dp(i, j):
            if i == len(word1):
                return len(word2) - j
            if j == len(word2):
                return len(word1) - i
            if word1[i] == word2[j]:
                return dp(i + 1, j + 1)
            ins = dp(i, j + 1)
            rem = dp(i + 1, j)
            rep = dp(i + 1, j + 1)
            return 1 + min(ins, rem, rep)

        return dp(0, 0)
''',
    },
    "expression_add_ops": {
        "title": "LC 282: Expression Add Operators ('123', 6)",
        "description": "Multi-branch recursion handling operator precedence for '+', '-', and '*' via prev operand.",
        "call": 'Solution().addOperators("123", 6)',
        "code": '''
class Solution:
    def addOperators(self, num: str, target: int) -> List[str]:
        res = []

        def dfs(idx, expr, val, prev):
            if idx == len(num):
                if val == target:
                    res.append(expr)
                return
            for end in range(idx + 1, len(num) + 1):
                if end > idx + 1 and num[idx] == "0":
                    break
                cur_str = num[idx:end]
                cur = int(cur_str)
                if idx == 0:
                    dfs(end, cur_str, cur, cur)
                else:
                    dfs(end, expr + "+" + cur_str, val + cur, cur)
                    dfs(end, expr + "-" + cur_str, val - cur, -cur)
                    dfs(end, expr + "*" + cur_str, val - prev + prev * cur, prev * cur)

        dfs(0, "", 0, 0)
        return res
''',
    },
    "sudoku_mini": {
        "title": "LC 37 Style: 4x4 Sudoku Backtracking",
        "description": "In-place 2D board backtracking returning True/False early to stop search once solved.",
        "call": 'solve_sudoku([["1",".",".","4"],[".",".","1","."],[".","4",".","."],["3",".",".","2"]])',
        "code": '''
def solve_sudoku(board):
    n = 4
    box = 2

    def valid(r, c, ch):
        for i in range(n):
            if board[r][i] == ch or board[i][c] == ch:
                return False
        br, bc = (r // box) * box, (c // box) * box
        for dr in range(box):
            for dc in range(box):
                if board[br + dr][bc + dc] == ch:
                    return False
        return True

    def backtrack():
        for r in range(n):
            for c in range(n):
                if board[r][c] == ".":
                    for ch in ("1", "2", "3", "4"):
                        if valid(r, c, ch):
                            board[r][c] = ch
                            if backtrack():
                                return True
                            board[r][c] = "."
                    return False
        return True

    backtrack()
    return board
''',
    },
}
