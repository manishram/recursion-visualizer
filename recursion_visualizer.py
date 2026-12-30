"""CLI and Python API for visualizing complex and LeetCode-Hard Python recursion."""

from __future__ import annotations

import argparse
import os
import re
import sys
from typing import Any, Callable, Dict, Optional

# Support running both as a standalone script and as a package module
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from examples_leetcode_hard import EXAMPLES
from html_renderer import render_html, visualize_to_html
from tracer import trace_call, trace_code, trace_file


def visualize_code(
    source: str,
    call_expr: Optional[str] = None,
    *,
    output: str = "outputs/recursion_trace.html",
    open_browser: bool = True,
    max_frames: int = 250,
    max_steps: int = 4000,
    title: Optional[str] = None,
) -> Dict[str, Any]:
    """Trace Python recursion code and render an interactive browser HTML file."""
    data = trace_code(
        source,
        call_expr=call_expr,
        max_frames=max_frames,
        max_steps=max_steps,
        title=title,
    )
    out_path = visualize_to_html(data, output_path=output, open_browser=open_browser)
    data["output_path"] = out_path
    return data


def visualize_file(
    file_path: str,
    call_expr: Optional[str] = None,
    *,
    output: Optional[str] = None,
    open_browser: bool = True,
    max_frames: int = 250,
    max_steps: int = 4000,
    title: Optional[str] = None,
) -> Dict[str, Any]:
    """Trace a Python file and render its interactive browser HTML visualization."""
    base = os.path.splitext(os.path.basename(file_path))[0]
    out = output or os.path.join(_HERE, "outputs", f"{base}_trace.html")
    data = trace_file(
        file_path,
        call_expr=call_expr,
        max_frames=max_frames,
        max_steps=max_steps,
        title=title or os.path.basename(file_path),
    )
    out_path = visualize_to_html(data, output_path=out, open_browser=open_browser)
    data["output_path"] = out_path
    return data


def visualize_call(
    func: Callable[..., Any],
    *args: Any,
    output: Optional[str] = None,
    open_browser: bool = True,
    max_frames: int = 250,
    max_steps: int = 4000,
    title: Optional[str] = None,
    **kwargs: Any,
) -> Dict[str, Any]:
    """Trace a live Python function call and open the browser visualizer."""
    out = output or os.path.join(_HERE, "outputs", f"{func.__name__}_trace.html")
    data = trace_call(
        func,
        *args,
        max_frames=max_frames,
        max_steps=max_steps,
        title=title,
        **kwargs,
    )
    out_path = visualize_to_html(data, output_path=out, open_browser=open_browser)
    data["output_path"] = out_path
    return data


def _read_pasted_code() -> str:
    print("Paste your Python recursion code below. Type END on a new line (or press Ctrl+Z then Enter) when done:")
    lines = []
    while True:
        try:
            line = input()
        except EOFError:
            break
        if line.strip() == "END":
            break
        lines.append(line)
    return "\n".join(lines)


def _format_ps_quoting_hint(top_error: str, call_expr: Optional[str]) -> Optional[str]:
    if not call_expr or not top_error.startswith("NameError: name '"):
        return None
    missing = top_error.split("NameError: name '", 1)[1].split("'", 1)[0]
    if not missing:
        return None
    # Only suggest PowerShell quote-fix if `missing` appears as an argument/value, not the callee before `(`
    pattern = rf"(?<=[(,=:\[\s]){re.escape(missing)}(?=[,)\]\s]|$)"
    if re.search(pattern, call_expr):
        fixed = re.sub(pattern, f"'{missing}'", call_expr)
        return (
            "Hint: Windows PowerShell strips inner double quotes inside '...'.\n"
            "Wrap --call in double quotes with single quotes inside:\n"
            f'  --call "{fixed}"\n'
            "Or run without --call to type the call interactively."
        )
    return None


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Visualize Python recursion with per-frame code copies, state diffs, base cases, and return arrows.",
        epilog=(
            "PowerShell tip: wrap --call in double quotes with single quotes inside, e.g. "
            '--call "Solution().longestPalindrome(\'babad\')"'
        ),
    )
    parser.add_argument("file", nargs="?", help="Path to a Python file containing recursive code")
    parser.add_argument("--call", "-c", help='Call expression to trace, e.g. "Solution().solveNQueens(4)"')
    parser.add_argument("--code", help="Inline Python source code string to trace")
    parser.add_argument("--paste", action="store_true", help="Interactively paste Python code in terminal")
    parser.add_argument("--example", "-e", help="Run a built-in LeetCode Hard preset")
    parser.add_argument("--list-examples", action="store_true", help="List available LeetCode Hard presets")
    parser.add_argument("--output", "-o", help="Output HTML file path")
    parser.add_argument("--no-open", action="store_true", help="Generate HTML without opening browser")
    parser.add_argument("--max-frames", type=int, default=250, help="Max call frames to trace (default: 250)")
    parser.add_argument("--max-steps", type=int, default=4000, help="Max execution steps to trace (default: 4000)")
    parser.add_argument("--title", help="Custom title for the visualization page")

    args = parser.parse_args(argv)

    if args.list_examples:
        print("Available LeetCode Hard presets:")
        for key, item in EXAMPLES.items():
            print(f"  {key:<20} {item['title']} -- {item['description']}")
        return 0

    if args.example:
        if args.example not in EXAMPLES:
            print(f"Unknown example '{args.example}'. Use --list-examples to see options.", file=sys.stderr)
            return 2
        ex = EXAMPLES[args.example]
        out = args.output or os.path.join(_HERE, "outputs", f"{args.example}.html")
        data = visualize_code(
            ex["code"],
            call_expr=args.call or ex["call"],
            output=out,
            open_browser=not args.no_open,
            max_frames=args.max_frames,
            max_steps=args.max_steps,
            title=args.title or ex["title"],
        )
    elif args.paste:
        pasted = _read_pasted_code()
        call_expr = args.call
        if not call_expr:
            call_expr = input("Enter call expression (or leave empty if code already calls it): ").strip() or None
        out = args.output or os.path.join(_HERE, "outputs", "pasted_trace.html")
        data = visualize_code(
            pasted,
            call_expr=call_expr,
            output=out,
            open_browser=not args.no_open,
            max_frames=args.max_frames,
            max_steps=args.max_steps,
            title=args.title,
        )
    elif args.code:
        out = args.output or os.path.join(_HERE, "outputs", "inline_trace.html")
        data = visualize_code(
            args.code,
            call_expr=args.call,
            output=out,
            open_browser=not args.no_open,
            max_frames=args.max_frames,
            max_steps=args.max_steps,
            title=args.title,
        )
    elif args.file:
        call_expr = args.call
        if not call_expr:
            probe = trace_file(
                args.file,
                call_expr=None,
                max_frames=args.max_frames,
                max_steps=args.max_steps,
                title=args.title or os.path.basename(args.file),
            )
            if probe["stats"]["total_frames"] == 0 and not probe.get("top_error") and sys.stdin.isatty():
                fn_names = [fn["qualname"] for fn in probe["functions"].values() if ".<locals>." not in fn["qualname"]]
                if fn_names:
                    print(f"No top-level calls ran in {args.file}. Found definitions: {', '.join(fn_names)}")
                entered = input('Enter call expression to trace (e.g. Solution().longestPalindrome("babad")): ').strip()
                call_expr = entered or None
            if call_expr:
                data = visualize_file(
                    args.file,
                    call_expr=call_expr,
                    output=args.output,
                    open_browser=not args.no_open,
                    max_frames=args.max_frames,
                    max_steps=args.max_steps,
                    title=args.title,
                )
            else:
                base = os.path.splitext(os.path.basename(args.file))[0]
                out = args.output or os.path.join(_HERE, "outputs", f"{base}_trace.html")
                out_path = visualize_to_html(probe, output_path=out, open_browser=not args.no_open)
                probe["output_path"] = out_path
                data = probe
        else:
            data = visualize_file(
                args.file,
                call_expr=call_expr,
                output=args.output,
                open_browser=not args.no_open,
                max_frames=args.max_frames,
                max_steps=args.max_steps,
                title=args.title,
            )
    else:
        parser.print_help()
        print("\nTip: Try `python recursion_visualizer.py --example burst_balloons` or `--list-examples`.")
        return 0

    st = data["stats"]
    print(f"HTML generated: {data['output_path']}")
    print(
        f"Trace summary: {st['total_frames']} total calls ({st.get('executed_calls', st['total_frames'])} executed, "
        f"{st['cache_hits']} cached) | {st.get('unique_states', st['total_frames'])} unique states | "
        f"{st['total_steps']} steps | depth {st['max_depth']} | base cases {st['base_cases']}"
    )
    if data.get("final_result") is not None:
        print(f"Final result: {data['final_result']['repr']}")
    if data.get("truncated"):
        print(f"Warning: {data['truncation_reason']}")
    if data.get("top_error"):
        print(f"Runtime error captured: {data['top_error']}")
        hint = _format_ps_quoting_hint(data["top_error"], data.get("call_expr"))
        if hint:
            print(hint)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
