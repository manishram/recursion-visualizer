"""Comprehensive unit and integration tests for the Recursion Visualizer."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

import examples_leetcode_hard
import html_renderer
import recursion_visualizer
import tracer


class TestLeetCodeHardExamples(unittest.TestCase):
    def test_all_presets_trace_and_render_html(self) -> None:
        expected_results = {
            "n_queens": lambda d: len(d["final_result"]["snap"]["rows"]) == 2,
            "burst_balloons": lambda d: d["final_result"]["snap"] == 35 and d["stats"]["cache_hits"] > 0,
            "regex_matching": lambda d: d["final_result"]["snap"] is True,
            "max_path_sum": lambda d: d["final_result"]["snap"] == 42,
            "word_break_ii": lambda d: set(
                [x for x in d["final_result"]["snap"]["items"]]
            ) == {"cat sand dog", "cats and dog"},
            "edit_distance": lambda d: d["final_result"]["snap"] == 3 and d["stats"]["cache_hits"] > 0,
            "expression_add_ops": lambda d: set(d["final_result"]["snap"]["items"]) == {"1+2+3", "1*2*3"},
            "sudoku_mini": lambda d: len(d["final_result"]["snap"]["rows"]) == 4,
        }

        for key, ex in examples_leetcode_hard.EXAMPLES.items():
            with self.subTest(example=key):
                data = tracer.trace_code(ex["code"], ex["call"], title=ex["title"])
                self.assertIsNone(data["top_error"], f"Unexpected error in {key}: {data['top_error']}")
                self.assertFalse(data["truncated"], f"Unexpected truncation in {key}")
                self.assertGreater(data["stats"]["total_frames"], 1)
                self.assertGreater(data["stats"]["total_steps"], 2)
                self.assertTrue(expected_results[key](data), f"Unexpected result in {key}: {data['final_result']}")

                html = html_renderer.render_html(data)
                self.assertIn("<!DOCTYPE html>", html)
                self.assertIn(ex["title"], html)
                self.assertIn('id="trace-data"', html)


class TestTracerSemantics(unittest.TestCase):
    def test_mutable_backtracking_snapshots_isolated(self) -> None:
        code = """
def subsets(nums):
    res = []
    path = []
    def dfs(i):
        if i == len(nums):
            res.append(path[:])
            return
        path.append(nums[i])
        dfs(i + 1)
        path.pop()
        dfs(i + 1)
    dfs(0)
    return res
"""
        data = tracer.trace_code(code, "subsets([1, 2])")
        self.assertEqual(data["final_result"]["repr"], "[[1, 2], [1], [2], []]")
        # Verify frame dfs(1) after first append still shows path=[1] in its init_state
        dfs_frames = [f for f in data["frames"] if f["func_name"] == "dfs"]
        first_i1 = next(f for f in dfs_frames if f["args_short"] == "i=1")
        self.assertEqual(first_i1["init_state"]["path"]["items"], [1])

    def test_multiple_calls_same_line_order_and_return_events(self) -> None:
        code = """
def fib(n):
    if n <= 1:
        return n
    return fib(n - 1) + fib(n - 2)
"""
        data = tracer.trace_code(code, "fib(3)")
        self.assertEqual(data["final_result"]["snap"], 2)
        root = data["frames"][0]
        self.assertEqual(len(root["children"]), 2)
        c1 = data["frames"][root["children"][0]]
        c2 = data["frames"][root["children"][1]]
        self.assertEqual(c1["parent_call_expr"], "fib(n - 1)")
        self.assertEqual(c2["parent_call_expr"], "fib(n - 2)")
        self.assertEqual(c1["return_val"]["snap"], 1)
        self.assertEqual(c2["return_val"]["snap"], 1)

        child_rets = [e for e in data["events"] if e["kind"] == "child_return" and e["frame_id"] == 0]
        self.assertEqual(len(child_rets), 2)
        self.assertEqual(child_rets[0]["lineno"], 4)
        self.assertEqual(child_rets[1]["lineno"], 4)

    def test_generator_expression_proxy_attributes_calls_to_parent(self) -> None:
        code = """
def solve(n):
    if n <= 0:
        return True
    return any(solve(n - k) for k in (1, 2))
"""
        data = tracer.trace_code(code, "solve(2)")
        self.assertEqual(data["final_result"]["snap"], True)
        # Should have no <genexpr> frames; children attach directly to solve
        for f in data["frames"]:
            self.assertEqual(f["func_name"], "solve")
        self.assertGreater(len(data["frames"][0]["children"]), 0)
        self.assertEqual(data["frames"][1]["parent_id"], 0)
        self.assertEqual(data["frames"][1]["parent_call_line"], 4)

    def test_condition_evaluations_and_base_case_detection(self) -> None:
        code = """
def fact(n):
    if n <= 1:
        return 1
    return n * fact(n - 1)
"""
        data = tracer.trace_code(code, "fact(3)")
        self.assertEqual(data["final_result"]["snap"], 6)
        self.assertEqual(data["stats"]["base_cases"], 1)
        cond_events = [e for e in data["events"] if e["kind"] == "line_exec" and e.get("cond")]
        outcomes = [(e["frame_id"], e["cond"]["outcome"], e["cond"]["is_base_case"]) for e in cond_events]
        self.assertEqual(outcomes, [(0, False, False), (1, False, False), (2, True, True)])

    def test_max_frames_limit_truncates_cleanly(self) -> None:
        code = """
def inf_rec(n):
    return inf_rec(n + 1)
"""
        data = tracer.trace_code(code, "inf_rec(0)", max_frames=8)
        self.assertTrue(data["truncated"])
        self.assertEqual(len(data["frames"]), 8)
        self.assertIsNone(data["top_error"])

    def test_script_tag_escaping_in_html(self) -> None:
        code = """
def echo(s):
    if len(s) <= 1:
        return s
    return echo(s[1:])
"""
        data = tracer.trace_code(code, 'echo("</script>x")')
        html = html_renderer.render_html(data)
        self.assertEqual(html.count("</script>"), 2)  # Only the 2 real closing tags

    def test_loop_calling_recursive_helper_method(self) -> None:
        code = """
class Solution:
    def findLongestPalindrome(self, s, i, j, ans):
        if i < 0 or j >= len(s):
            return ans

        if s[i] == s[j]:
            ans = s[i]+ans+s[j]
            return self.findLongestPalindrome(s, i-1, j+1, ans)
        return ans
    def longestPalindrome(self, s: str) -> str:
        if len(s) < 2:
            return s
        st = "#"
        for c in s:
            st += c+"#"
        ans = ""
        for i in range(0, len(st)-1):
            pali = self.findLongestPalindrome(st, i-1, i+1,st[i])
            pali = pali.replace("#", "")
            if len(pali) > len(ans):
                ans = pali
        return ans
"""
        data = tracer.trace_code(code, 'Solution().longestPalindrome("babad")')
        self.assertIsNone(data["top_error"])
        self.assertEqual(data["final_result"]["snap"], "bab")
        self.assertEqual(data["stats"]["total_frames"], 20)
        self.assertEqual(len(data["frames"][0]["children"]), 10)
        html = html_renderer.render_html(data)
        self.assertIn("findLongestPalindrome", html)
        self.assertIn("longestPalindrome", html)

    def test_cli_and_file_visualization(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            py_path = os.path.join(tmp, "sample.py")
            out_path = os.path.join(tmp, "out.html")
            with open(py_path, "w", encoding="utf-8") as f:
                f.write("def f(n):\n    if n == 0:\n        return 1\n    return n * f(n - 1)\n")
            rc = recursion_visualizer.main([py_path, "--call", "f(3)", "--output", out_path, "--no-open"])
            self.assertEqual(rc, 0)
            self.assertTrue(os.path.exists(out_path))
            with open(out_path, "r", encoding="utf-8") as f:
                content = f.read()
            self.assertIn("f(n=3)", content)

    def test_powershell_quote_hint_helper(self) -> None:
        hint = recursion_visualizer._format_ps_quoting_hint(
            "NameError: name 'babad' is not defined",
            "Solution().longestPalindrome(babad)",
        )
        self.assertIsNotNone(hint)
        self.assertIn("--call \"Solution().longestPalindrome('babad')\"", hint)

    def test_cache_and_call_breakdown_stats_and_toggle_ui(self) -> None:
        ex = examples_leetcode_hard.EXAMPLES["burst_balloons"]
        data = tracer.trace_code(ex["code"], ex["call"])
        st = data["stats"]
        self.assertEqual(st["total_frames"], 22)
        self.assertEqual(st["executed_calls"], 11)
        self.assertEqual(st["cache_hits"], 11)
        self.assertEqual(st["unique_states"], 11)
        by_name = {fn["name"]: fn for fn in st["per_function"]}
        self.assertEqual(by_name["dp"]["total"], 21)
        self.assertEqual(by_name["dp"]["executed"], 10)
        self.assertEqual(by_name["dp"]["cached"], 11)
        html = html_renderer.render_html(data)
        self.assertIn("btnToggleCached", html)
        self.assertIn("Recursion Summary by Function", html)


if __name__ == "__main__":
    unittest.main(verbosity=2)
