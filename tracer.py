"""Execution tracer and AST analyzer for complex Python recursion.

Uses Python's ``sys.settrace`` combined with AST static analysis to capture:
- Full function source copy per recursive call frame
- Exact parameter inputs, local state, closure/nonlocal state, and ``self`` attributes
- Fine-grained state diffs (including nested 2D grids, sets, dicts, lists, trees)
- Base-case and conditional evaluations with substituted values
- Call-site to child-frame mapping and return-value arrows back to the exact line
- ``@functools.lru_cache`` / ``@functools.cache`` cache-hit leaf frames
"""

from __future__ import annotations

import ast
import builtins
import collections
import dataclasses
import dis
import functools
import heapq
import bisect
import inspect
import io
import itertools
import math
import sys
import textwrap
import types
from contextlib import redirect_stdout
from typing import Any, Callable, Dict, Iterable, List, Optional, Set, Tuple, Union


USER_FILENAME = "<traced_recursion>"
_SKIP_NAMES = {"<module>", "<genexpr>", "<listcomp>", "<dictcomp>", "<setcomp>"}
_PROXY_COMP_NAMES = {"<genexpr>", "<listcomp>", "<dictcomp>", "<setcomp>"}
_SKIP_DUNDERS = {
    "__init__",
    "__new__",
    "__repr__",
    "__str__",
    "__eq__",
    "__ne__",
    "__lt__",
    "__le__",
    "__gt__",
    "__ge__",
    "__hash__",
    "__len__",
    "__bool__",
    "__iter__",
    "__next__",
}
_PURE_BUILTINS = {
    "len",
    "abs",
    "min",
    "max",
    "sum",
    "all",
    "any",
    "ord",
    "chr",
    "int",
    "float",
    "str",
    "bool",
    "isinstance",
    "round",
    "pow",
}


class TraceLimitReached(BaseException):
    """Raised internally to cleanly stop execution when trace limits are exceeded."""


# ---------------------------------------------------------------------------
# Standard LeetCode data structures & builders
# ---------------------------------------------------------------------------


class TreeNode:
    """Standard LeetCode binary tree node."""

    def __init__(
        self,
        val: int = 0,
        left: Optional["TreeNode"] = None,
        right: Optional["TreeNode"] = None,
    ) -> None:
        self.val = val
        self.left = left
        self.right = right

    def __repr__(self) -> str:
        return f"TreeNode({self.val})"


class ListNode:
    """Standard LeetCode singly-linked list node."""

    def __init__(self, val: int = 0, next: Optional["ListNode"] = None) -> None:
        self.val = val
        self.next = next

    def __repr__(self) -> str:
        return f"ListNode({self.val})"


class Node:
    """Standard LeetCode graph / n-ary node."""

    def __init__(self, val: int = 0, neighbors: Optional[List["Node"]] = None) -> None:
        self.val = val
        self.neighbors = neighbors if neighbors is not None else []

    def __repr__(self) -> str:
        return f"Node({self.val})"


def build_tree(values: List[Any]) -> Optional[TreeNode]:
    """Build a ``TreeNode`` tree from a LeetCode level-order list."""
    if not values or values[0] is None:
        return None
    root = TreeNode(values[0])
    q: collections.deque[TreeNode] = collections.deque([root])
    i = 1
    while q and i < len(values):
        node = q.popleft()
        if i < len(values) and values[i] is not None:
            node.left = TreeNode(values[i])
            q.append(node.left)
        i += 1
        if i < len(values) and values[i] is not None:
            node.right = TreeNode(values[i])
            q.append(node.right)
        i += 1
    return root


def build_list(values: List[Any]) -> Optional[ListNode]:
    """Build a ``ListNode`` chain from a Python list."""
    dummy = ListNode(0)
    curr = dummy
    for v in values:
        curr.next = ListNode(v)
        curr = curr.next
    return dummy.next


def build_graph(adj: List[List[int]]) -> Optional[Node]:
    """Build a graph of ``Node`` instances from a 1-indexed adjacency list."""
    if not adj:
        return None
    nodes = [Node(i + 1) for i in range(len(adj))]
    for i, nbrs in enumerate(adj):
        nodes[i].neighbors = [nodes[j - 1] for j in nbrs]
    return nodes[0]


# ---------------------------------------------------------------------------
# Safe snapshotting, formatting, and diffing
# ---------------------------------------------------------------------------


def _is_skipped_value(val: Any) -> bool:
    return isinstance(
        val,
        (
            types.FunctionType,
            types.MethodType,
            types.BuiltinFunctionType,
            types.BuiltinMethodType,
            types.ModuleType,
            types.CodeType,
            types.FrameType,
            type,
        ),
    )


def _is_scalar(val: Any) -> bool:
    return val is None or isinstance(val, (bool, int, float, str))


def _is_2d_grid(items: list) -> bool:
    if not items or len(items) > 20 or not all(isinstance(row, list) for row in items):
        return False
    row_lens = {len(row) for row in items}
    if len(row_lens) != 1:
        return False
    col_len = next(iter(row_lens))
    if col_len == 0 or col_len > 20:
        return False
    return all(_is_scalar(cell) for row in items for cell in row)


def snapshot_value(
    val: Any,
    active_ids: Optional[Set[int]] = None,
    depth: int = 0,
    max_depth: int = 6,
    max_items: int = 40,
) -> Any:
    """Create a JSON-safe structural snapshot of ``val`` without mutating it."""
    if val is None or isinstance(val, (bool, int)):
        return val
    if isinstance(val, float):
        if math.isnan(val):
            return {"_t": "float", "v": "nan"}
        if math.isinf(val):
            return {"_t": "float", "v": "inf" if val > 0 else "-inf"}
        return val
    if isinstance(val, str):
        if len(val) > 120:
            return val[:117] + "..."
        return val

    if depth >= max_depth:
        return {"_t": "opaque", "r": _safe_repr(val, 60)}

    if active_ids is None:
        active_ids = set()

    obj_id = id(val)
    if obj_id in active_ids:
        return {"_t": "cycle", "r": f"<cycle {type(val).__name__}>"}

    active_ids.add(obj_id)
    try:
        if isinstance(val, TreeNode):
            return {
                "_t": "treenode",
                "val": snapshot_value(val.val, active_ids, depth + 1, max_depth, max_items),
                "left": (
                    snapshot_value(val.left, active_ids, depth + 1, min(max_depth, depth + 4), max_items)
                    if val.left is not None
                    else None
                ),
                "right": (
                    snapshot_value(val.right, active_ids, depth + 1, min(max_depth, depth + 4), max_items)
                    if val.right is not None
                    else None
                ),
            }

        if isinstance(val, ListNode):
            vals = []
            curr: Optional[ListNode] = val
            seen_nodes: Set[int] = set()
            truncated = False
            while curr is not None:
                if id(curr) in seen_nodes or len(vals) >= 15:
                    truncated = True
                    break
                seen_nodes.add(id(curr))
                vals.append(snapshot_value(curr.val, active_ids, depth + 1, max_depth, max_items))
                curr = curr.next
            return {"_t": "listnode", "vals": vals, "truncated": truncated}

        if isinstance(val, Node):
            nbr_vals = [
                snapshot_value(n.val, active_ids, depth + 1, max_depth, max_items)
                for n in (val.neighbors or [])[:12]
            ]
            return {
                "_t": "graphnode",
                "val": snapshot_value(val.val, active_ids, depth + 1, max_depth, max_items),
                "neighbors": nbr_vals,
            }

        if isinstance(val, list):
            if _is_2d_grid(val):
                rows = [
                    [snapshot_value(c, active_ids, depth + 1, max_depth, max_items) for c in row]
                    for row in val
                ]
                return {"_t": "grid", "rows": rows}
            items = [
                snapshot_value(x, active_ids, depth + 1, max_depth, max_items)
                for x in val[:max_items]
            ]
            return {
                "_t": "list",
                "items": items,
                "more": max(0, len(val) - max_items),
            }

        if isinstance(val, tuple):
            items = [
                snapshot_value(x, active_ids, depth + 1, max_depth, max_items)
                for x in val[:max_items]
            ]
            return {
                "_t": "tuple",
                "items": items,
                "more": max(0, len(val) - max_items),
            }

        if isinstance(val, collections.deque):
            items = [
                snapshot_value(x, active_ids, depth + 1, max_depth, max_items)
                for x in list(val)[:max_items]
            ]
            return {
                "_t": "deque",
                "items": items,
                "more": max(0, len(val) - max_items),
            }

        if isinstance(val, (set, frozenset)):
            raw_items = list(val)
            try:
                raw_items.sort(key=lambda x: (type(x).__name__, str(x)))
            except Exception:
                pass
            items = [
                snapshot_value(x, active_ids, depth + 1, max_depth, max_items)
                for x in raw_items[:max_items]
            ]
            return {
                "_t": "set" if isinstance(val, set) else "frozenset",
                "items": items,
                "more": max(0, len(val) - max_items),
            }

        if isinstance(val, dict):
            entries = []
            for idx, (k, v) in enumerate(val.items()):
                if idx >= max_items:
                    break
                k_snap = snapshot_value(k, active_ids, depth + 1, max_depth, max_items)
                v_snap = snapshot_value(v, active_ids, depth + 1, max_depth, max_items)
                entries.append([format_snap(k_snap, 28), k_snap, v_snap])
            return {
                "_t": "dict",
                "cls": type(val).__name__ if type(val) is not dict else "dict",
                "entries": entries,
                "more": max(0, len(val) - max_items),
            }

        if dataclasses.is_dataclass(val) and not isinstance(val, type):
            fields = {
                f.name: snapshot_value(getattr(val, f.name), active_ids, depth + 1, max_depth, max_items)
                for f in dataclasses.fields(val)
            }
            return {"_t": "obj", "cls": type(val).__name__, "attrs": fields}

        if hasattr(val, "__dict__"):
            attrs = {}
            for k, v in list(vars(val).items())[:20]:
                if not k.startswith("_") and not _is_skipped_value(v):
                    attrs[k] = snapshot_value(v, active_ids, depth + 1, max_depth, max_items)
            return {"_t": "obj", "cls": type(val).__name__, "attrs": attrs}

        return {"_t": "opaque", "r": _safe_repr(val, 80)}
    finally:
        active_ids.discard(obj_id)


def _safe_repr(val: Any, max_len: int = 80) -> str:
    try:
        r = repr(val)
    except Exception:
        r = f"<{type(val).__name__}>"
    if len(r) > max_len:
        return r[: max_len - 3] + "..."
    return r


def format_snap(snap: Any, max_len: int = 72) -> str:
    """Format a structured snapshot into a concise single-line Python-like string."""
    out = _format_snap_inner(snap)
    if len(out) > max_len:
        return out[: max_len - 3] + "..."
    return out


def _format_snap_inner(snap: Any) -> str:
    if snap is None:
        return "None"
    if isinstance(snap, bool):
        return "True" if snap else "False"
    if isinstance(snap, (int, float)):
        return str(snap)
    if isinstance(snap, str):
        return repr(snap)
    if not isinstance(snap, dict):
        return str(snap)

    tag = snap.get("_t")
    if tag == "float":
        return str(snap["v"])
    if tag in ("opaque", "cycle"):
        return str(snap["r"])
    if tag == "treenode":
        val_s = _format_snap_inner(snap["val"])
        parts = []
        if snap.get("left") is not None:
            parts.append(f"L={_format_snap_inner(snap['left'])}")
        if snap.get("right") is not None:
            parts.append(f"R={_format_snap_inner(snap['right'])}")
        suffix = f" ({', '.join(parts)})" if parts else ""
        return f"Tree({val_s}){suffix}"
    if tag == "listnode":
        vals = "->".join(_format_snap_inner(v) for v in snap["vals"])
        if snap.get("truncated"):
            vals += "->..."
        return f"List({vals})"
    if tag == "graphnode":
        nbrs = ",".join(_format_snap_inner(v) for v in snap["neighbors"])
        return f"Node({_format_snap_inner(snap['val'])} -> [{nbrs}])"
    if tag == "grid":
        rows = snap["rows"]
        if len(rows) <= 4 and len(rows[0]) <= 6:
            rendered = [
                "[" + ",".join(_format_snap_inner(c) for c in row) + "]"
                for row in rows
            ]
            return "[" + ", ".join(rendered) + "]"
        return f"Grid({len(rows)}x{len(rows[0])})"
    if tag == "list":
        body = ", ".join(_format_snap_inner(x) for x in snap["items"])
        if snap.get("more"):
            body += f", ...+{snap['more']}"
        return f"[{body}]"
    if tag == "tuple":
        items = [_format_snap_inner(x) for x in snap["items"]]
        if len(items) == 1 and not snap.get("more"):
            return f"({items[0]},)"
        body = ", ".join(items)
        if snap.get("more"):
            body += f", ...+{snap['more']}"
        return f"({body})"
    if tag == "deque":
        body = ", ".join(_format_snap_inner(x) for x in snap["items"])
        if snap.get("more"):
            body += f", ...+{snap['more']}"
        return f"deque([{body}])"
    if tag in ("set", "frozenset"):
        if not snap["items"] and not snap.get("more"):
            return "set()" if tag == "set" else "frozenset()"
        body = ", ".join(_format_snap_inner(x) for x in snap["items"])
        if snap.get("more"):
            body += f", ...+{snap['more']}"
        return f"{{{body}}}"
    if tag == "dict":
        pairs = [f"{k}: {_format_snap_inner(v)}" for k, _, v in snap["entries"]]
        if snap.get("more"):
            pairs.append(f"...+{snap['more']}")
        return "{" + ", ".join(pairs) + "}"
    if tag == "obj":
        attrs = ", ".join(f"{k}={_format_snap_inner(v)}" for k, v in snap["attrs"].items())
        return f"{snap['cls']}({attrs})"
    return str(snap)


def diff_snap_pair(name: str, old: Any, new: Any) -> str:
    """Return a concise human-readable diff between two snapshots of ``name``."""
    if isinstance(old, dict) and isinstance(new, dict) and old.get("_t") == new.get("_t"):
        tag = old.get("_t")
        if tag == "set":
            old_map = {format_snap(x, 40): x for x in old["items"]}
            new_map = {format_snap(x, 40): x for x in new["items"]}
            added = [k for k in new_map if k not in old_map]
            removed = [k for k in old_map if k not in new_map]
            parts = []
            if added:
                parts.append("+" + ",+".join(added[:4]))
            if removed:
                parts.append("-" + ",-".join(removed[:4]))
            if parts:
                return f"{name}: {' '.join(parts)}"
        elif tag == "grid":
            old_rows = old["rows"]
            new_rows = new["rows"]
            if len(old_rows) == len(new_rows) and len(old_rows[0]) == len(new_rows[0]):
                diffs = []
                for r in range(len(new_rows)):
                    for c in range(len(new_rows[r])):
                        if old_rows[r][c] != new_rows[r][c]:
                            diffs.append(
                                f"[{r}][{c}]: {format_snap(old_rows[r][c], 16)} -> {format_snap(new_rows[r][c], 16)}"
                            )
                if 1 <= len(diffs) <= 3:
                    return f"{name}{', '.join(diffs)}"
                if diffs:
                    return f"{name}: {len(diffs)} cells updated"
        elif tag == "list":
            old_items = old["items"]
            new_items = new["items"]
            if len(new_items) == len(old_items) + 1 and new_items[:-1] == old_items:
                return f"{name}: append {format_snap(new_items[-1], 32)}"
            if len(old_items) == len(new_items) + 1 and old_items[:-1] == new_items:
                return f"{name}: pop {format_snap(old_items[-1], 32)}"
        elif tag == "dict":
            old_d = {k: v for k, _, v in old["entries"]}
            new_d = {k: v for k, _, v in new["entries"]}
            added = [f"+{k}={format_snap(v, 24)}" for k, v in new_d.items() if k not in old_d]
            changed = [
                f"{k}: {format_snap(old_d[k], 16)}->{format_snap(v, 16)}"
                for k, v in new_d.items()
                if k in old_d and old_d[k] != v
            ]
            removed = [f"-{k}" for k in old_d if k not in new_d]
            combined = added + changed + removed
            if 1 <= len(combined) <= 3:
                return f"{name}: {', '.join(combined)}"

    return f"{name}: {format_snap(old, 28)} -> {format_snap(new, 28)}"


# ---------------------------------------------------------------------------
# AST analysis & pure expression evaluation
# ---------------------------------------------------------------------------


@dataclasses.dataclass
class CallSiteMeta:
    expr: str
    func_name: str
    arg_exprs: List[str]


@dataclasses.dataclass
class CondMeta:
    expr: str
    test_node: ast.AST
    is_pure: bool
    body_lines: Set[int]
    orelse_lines: Set[int]
    kind: str  # "if", "elif", "while"


@dataclasses.dataclass
class FunctionMeta:
    func_id: str
    qualname: str
    name: str
    start_line: int
    def_line: int
    end_line: int
    lines: List[Dict[str, Any]]  # [{"lineno": int, "code": str}]
    conds_by_line: Dict[int, CondMeta]
    for_lines: Dict[int, str]
    return_lines: Dict[int, str]
    calls_by_line: Dict[int, List[CallSiteMeta]]
    referenced_names: Set[str]
    self_attrs: Set[str]
    is_method: bool


def _is_pure_ast(node: ast.AST) -> bool:
    for child in ast.walk(node):
        if isinstance(
            child,
            (
                ast.NamedExpr,
                ast.Lambda,
                ast.Yield,
                ast.YieldFrom,
                ast.Await,
                ast.ListComp,
                ast.SetComp,
                ast.DictComp,
                ast.GeneratorExp,
            ),
        ):
            return False
        if isinstance(child, ast.Call):
            if not (isinstance(child.func, ast.Name) and child.func.id in _PURE_BUILTINS):
                return False
    return True


def _collect_stmt_lines(stmts: List[ast.stmt]) -> Set[int]:
    lines: Set[int] = set()
    for s in stmts:
        start = getattr(s, "lineno", None)
        end = getattr(s, "end_lineno", start)
        if start is not None and end is not None:
            lines.update(range(start, end + 1))
    return lines


def _postorder_calls(node: ast.AST) -> List[ast.Call]:
    calls: List[ast.Call] = []

    def visit(n: ast.AST) -> None:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            return
        for child in ast.iter_child_nodes(n):
            visit(child)
        if isinstance(n, ast.Call):
            calls.append(n)

    visit(node)
    return calls


def _extract_call_name(call: ast.Call) -> str:
    if isinstance(call.func, ast.Name):
        return call.func.id
    if isinstance(call.func, ast.Attribute):
        return call.func.attr
    return ast.unparse(call.func)


class _SourceAnalyzer(ast.NodeVisitor):
    def __init__(self, raw_lines: List[str]) -> None:
        self.raw_lines = raw_lines
        self.scope: List[str] = []
        self.functions: Dict[str, FunctionMeta] = {}
        self.by_def_line: Dict[int, FunctionMeta] = {}
        self.by_qualname: Dict[str, List[FunctionMeta]] = collections.defaultdict(list)

    def visit_ClassDef(self, node: ast.ClassDef) -> Any:
        self.scope.append(node.name)
        self.generic_visit(node)
        self.scope.pop()

    def visit_FunctionDef(self, node: ast.FunctionDef) -> Any:
        self._handle_func(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> Any:
        self._handle_func(node)

    def _handle_func(self, node: Union[ast.FunctionDef, ast.AsyncFunctionDef]) -> None:
        qualname = ".".join([*self.scope, node.name]) if self.scope else node.name
        func_id = f"{qualname}@{node.lineno}"

        dec_lines = [d.lineno for d in node.decorator_list]
        start_line = min(dec_lines) if dec_lines else node.lineno
        end_line = getattr(node, "end_lineno", node.lineno)

        slice_lines = self.raw_lines[start_line - 1 : end_line]
        dedented = textwrap.dedent("\n".join(slice_lines)).splitlines()
        code_lines = [
            {"lineno": start_line + i, "code": dedented[i] if i < len(dedented) else ""}
            for i in range(end_line - start_line + 1)
        ]

        conds_by_line: Dict[int, CondMeta] = {}
        for_lines: Dict[int, str] = {}
        return_lines: Dict[int, str] = {}
        calls_by_line: Dict[int, List[CallSiteMeta]] = collections.defaultdict(list)
        ref_names: Set[str] = set()
        self_attrs: Set[str] = set()

        def walk_body(stmt: ast.AST) -> None:
            if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                return
            if isinstance(stmt, ast.Name):
                ref_names.add(stmt.id)
            elif isinstance(stmt, ast.Attribute) and isinstance(stmt.value, ast.Name) and stmt.value.id == "self":
                self_attrs.add(stmt.attr)
            elif isinstance(stmt, ast.If):
                line_text = self.raw_lines[stmt.lineno - 1].lstrip()
                kind = "elif" if line_text.startswith("elif ") else "if"
                conds_by_line[stmt.lineno] = CondMeta(
                    expr=ast.unparse(stmt.test),
                    test_node=stmt.test,
                    is_pure=_is_pure_ast(stmt.test),
                    body_lines=_collect_stmt_lines(stmt.body),
                    orelse_lines=_collect_stmt_lines(stmt.orelse),
                    kind=kind,
                )
            elif isinstance(stmt, ast.While):
                conds_by_line[stmt.lineno] = CondMeta(
                    expr=ast.unparse(stmt.test),
                    test_node=stmt.test,
                    is_pure=_is_pure_ast(stmt.test),
                    body_lines=_collect_stmt_lines(stmt.body),
                    orelse_lines=_collect_stmt_lines(stmt.orelse),
                    kind="while",
                )
            elif isinstance(stmt, ast.For):
                for_lines[stmt.lineno] = ast.unparse(stmt.target)
            elif isinstance(stmt, ast.Return):
                ret_expr_s = ast.unparse(stmt.value) if stmt.value is not None else "None"
                end_r = getattr(stmt, "end_lineno", stmt.lineno) or stmt.lineno
                for rln in range(stmt.lineno, end_r + 1):
                    return_lines[rln] = ret_expr_s

            if isinstance(stmt, ast.stmt) and not isinstance(stmt, (ast.If, ast.While, ast.For, ast.With, ast.Try)):
                pass
            if isinstance(stmt, ast.stmt):
                # Collect calls per expression statement / header
                for field_name in ("test", "iter", "value", "target", "subject"):
                    sub = getattr(stmt, field_name, None)
                    if isinstance(sub, ast.AST):
                        for c in _postorder_calls(sub):
                            calls_by_line[c.lineno].append(
                                CallSiteMeta(
                                    expr=ast.unparse(c),
                                    func_name=_extract_call_name(c),
                                    arg_exprs=[ast.unparse(a) for a in c.args],
                                )
                            )
                # Also handle standalone Expr/Assign/AugAssign/AnnAssign targets & values
                for field_name in ("targets", "values", "items", "cases"):
                    sub_list = getattr(stmt, field_name, None)
                    if isinstance(sub_list, list):
                        for item in sub_list:
                            if isinstance(item, ast.AST):
                                for c in _postorder_calls(item):
                                    calls_by_line[c.lineno].append(
                                        CallSiteMeta(
                                            expr=ast.unparse(c),
                                            func_name=_extract_call_name(c),
                                            arg_exprs=[ast.unparse(a) for a in c.args],
                                        )
                                    )

            for child in ast.iter_child_nodes(stmt):
                walk_body(child)

        for s in node.body:
            walk_body(s)

        # Deduplicate calls_by_line while keeping order
        dedup_calls: Dict[int, List[CallSiteMeta]] = {}
        for ln, clist in calls_by_line.items():
            seen_exprs: Set[Tuple[str, int]] = set()
            unique: List[CallSiteMeta] = []
            counts: Dict[str, int] = collections.Counter()
            for c in clist:
                counts[c.expr] += 1
                key = (c.expr, counts[c.expr])
                if key not in seen_exprs:
                    seen_exprs.add(key)
                    unique.append(c)
            dedup_calls[ln] = unique

        arg_names = [a.arg for a in node.args.posonlyargs + node.args.args]
        is_method = bool(arg_names and arg_names[0] == "self" and len(self.scope) >= 1)

        meta = FunctionMeta(
            func_id=func_id,
            qualname=qualname,
            name=node.name,
            start_line=start_line,
            def_line=node.lineno,
            end_line=end_line,
            lines=code_lines,
            conds_by_line=conds_by_line,
            for_lines=for_lines,
            return_lines=return_lines,
            calls_by_line=dedup_calls,
            referenced_names=ref_names,
            self_attrs=self_attrs,
            is_method=is_method,
        )
        self.functions[func_id] = meta
        self.by_def_line[node.lineno] = meta
        self.by_def_line[start_line] = meta
        self.by_qualname[qualname].append(meta)

        # Recurse into nested functions
        self.scope.extend([node.name, "<locals>"])
        for s in node.body:
            self.visit(s)
        self.scope.pop()
        self.scope.pop()


def analyze_source(source: str) -> Tuple[Dict[str, FunctionMeta], Dict[int, FunctionMeta], Dict[str, List[FunctionMeta]]]:
    """Parse ``source`` and return function metadata keyed by id, def line, and qualname."""
    tree = ast.parse(source, filename=USER_FILENAME)
    analyzer = _SourceAnalyzer(source.splitlines())
    analyzer.visit(tree)
    return analyzer.functions, analyzer.by_def_line, analyzer.by_qualname


def _eval_pure_expr(node: ast.AST, env: Dict[str, Any]) -> Tuple[bool, Any]:
    try:
        code = compile(ast.Expression(node), "<cond_eval>", "eval")
        safe_globals = {name: getattr(builtins, name) for name in _PURE_BUILTINS if hasattr(builtins, name)}
        safe_globals.update(env)
        val = eval(code, safe_globals, env)
        return True, val
    except Exception:
        return False, None


def _format_cond_subst(test_node: ast.AST, env: Dict[str, Any], outcome: bool) -> str:
    """Produce a concise substituted condition check string like ``3 <= 1 -> False``."""
    outcome_str = "True" if outcome else "False"
    try:
        if isinstance(test_node, ast.Compare) and len(test_node.ops) == 1 and len(test_node.comparators) == 1:
            ok_l, val_l = _eval_pure_expr(test_node.left, env)
            ok_r, val_r = _eval_pure_expr(test_node.comparators[0], env)
            op_map = {
                ast.Eq: "==",
                ast.NotEq: "!=",
                ast.Lt: "<",
                ast.LtE: "<=",
                ast.Gt: ">",
                ast.GtE: ">=",
                ast.Is: "is",
                ast.IsNot: "is not",
                ast.In: "in",
                ast.NotIn: "not in",
            }
            op_str = op_map.get(type(test_node.ops[0]), "?")
            if ok_l and ok_r:
                ls = format_snap(snapshot_value(val_l), 24)
                rs = format_snap(snapshot_value(val_r), 24)
                cand = f"{ls} {op_str} {rs} -> {outcome_str}"
                if len(cand) <= 68:
                    return cand

        if isinstance(test_node, ast.BoolOp):
            joiner = " and " if isinstance(test_node.op, ast.And) else " or "
            parts = []
            for v in test_node.values[:3]:
                ok, val = _eval_pure_expr(v, env)
                parts.append(str(bool(val)) if ok else ast.unparse(v))
            if len(test_node.values) > 3:
                parts.append("...")
            cand = f"{joiner.join(parts)} -> {outcome_str}"
            if len(cand) <= 68:
                return cand

        names = []
        seen = set()
        for sub in ast.walk(test_node):
            if isinstance(sub, ast.Name) and sub.id in env and sub.id not in seen and not _is_skipped_value(env[sub.id]):
                seen.add(sub.id)
                names.append(f"{sub.id}={format_snap(snapshot_value(env[sub.id]), 18)}")
                if len(names) >= 3:
                    break
        expr_s = ast.unparse(test_node)
        if len(expr_s) > 36:
            expr_s = expr_s[:33] + "..."
        if names:
            return f"{expr_s} [{', '.join(names)}] -> {outcome_str}"
        return f"{expr_s} -> {outcome_str}"
    except Exception:
        return f"{ast.unparse(test_node)} -> {outcome_str}"


def _get_explicit_return_offsets(code: types.CodeType) -> Set[int]:
    """Identify bytecode offsets of explicit ``return`` vs implicit trailing ``return None``."""
    instrs = list(dis.get_instructions(code))
    ret_offsets = [ins.offset for ins in instrs if ins.opname in ("RETURN_VALUE", "RETURN_CONST")]
    if len(ret_offsets) <= 1:
        return set(ret_offsets)
    # In Python, the very last RETURN_VALUE/RETURN_CONST returning None at end of code
    # when preceded by implicit fallthrough is the last instruction.
    # Explicit returns appear earlier or return non-None / inside branches.
    return set(ret_offsets[:-1])


# ---------------------------------------------------------------------------
# Trace records & Tracer engine
# ---------------------------------------------------------------------------


@dataclasses.dataclass
class ActiveFrame:
    frame_id: int
    py_frame: types.FrameType
    func_meta: FunctionMeta
    pending_line: Optional[int] = None
    pending_snap_before: Optional[Dict[str, Any]] = None
    pending_env_before: Optional[Dict[str, Any]] = None
    pending_cond_meta: Optional[CondMeta] = None
    pending_child_calls: List[Dict[str, Any]] = dataclasses.field(default_factory=list)
    call_seq_on_line: int = 0
    has_child_calls: bool = False
    hit_base_case: bool = False
    pending_base_conds: List[Dict[str, Any]] = dataclasses.field(default_factory=list)
    last_cond_outcome: Optional[Tuple[int, bool]] = None
    had_unhandled_exc: Optional[str] = None


class RecursionTracer:
    """Traces Python execution and emits frame & step records for visualization."""

    def __init__(
        self,
        source: str,
        max_frames: int = 250,
        max_steps: int = 4000,
    ) -> None:
        self.source = source
        self.max_frames = max_frames
        self.max_steps = max_steps

        self.functions, self.by_def_line, self.by_qualname = analyze_source(source)
        self.frames: List[Dict[str, Any]] = []
        self.events: List[Dict[str, Any]] = []

        self._stack: List[Dict[str, Any]] = []  # [{"kind": "frame", "active": ActiveFrame} | {"kind": "proxy", "target": ActiveFrame}]
        self._explicit_ret_cache: Dict[types.CodeType, Set[int]] = {}
        self._next_frame_id = 0
        self._next_step = 0
        self.truncated = False
        self.truncation_reason: Optional[str] = None
        self._active = False

    def _check_limits(self, extra_frame: bool = False) -> None:
        if extra_frame and len(self.frames) >= self.max_frames:
            self.truncated = True
            self.truncation_reason = f"Reached max frames limit ({self.max_frames})."
            raise TraceLimitReached(self.truncation_reason)
        if len(self.events) >= self.max_steps:
            self.truncated = True
            self.truncation_reason = f"Reached max steps limit ({self.max_steps})."
            raise TraceLimitReached(self.truncation_reason)

    def _emit_event(self, payload: Dict[str, Any]) -> int:
        self._check_limits()
        step_id = self._next_step
        self._next_step += 1
        payload["step"] = step_id
        self.events.append(payload)
        return step_id

    def _resolve_func_meta(self, code: types.CodeType) -> Optional[FunctionMeta]:
        qual = getattr(code, "co_qualname", code.co_name)
        key = f"{qual}@{code.co_firstlineno}"
        if key in self.functions:
            return self.functions[key]
        if code.co_firstlineno in self.by_def_line:
            return self.by_def_line[code.co_firstlineno]
        candidates = self.by_qualname.get(qual, [])
        for fm in candidates:
            if fm.start_line <= code.co_firstlineno <= fm.end_line:
                return fm
        return candidates[0] if len(candidates) == 1 else None

    def _capture_state(self, py_frame: types.FrameType, meta: FunctionMeta) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        """Capture both JSON-safe snapshots and raw env refs for pure condition eval."""
        snaps: Dict[str, Any] = {}
        env: Dict[str, Any] = {}
        locals_map = dict(py_frame.f_locals)

        # 1. Locals & closure freevars
        for k, v in locals_map.items():
            if k.startswith("__") or k == "self" or _is_skipped_value(v):
                continue
            snaps[k] = snapshot_value(v)
            env[k] = v

        # 2. Referenced globals (e.g. module-level memo/grid)
        for name in meta.referenced_names:
            if name not in env and name in py_frame.f_globals:
                v = py_frame.f_globals[name]
                if not _is_skipped_value(v):
                    snaps[name] = snapshot_value(v)
                    env[name] = v

        # 3. Referenced self attributes
        self_obj = locals_map.get("self")
        if self_obj is not None:
            env["self"] = self_obj
            if hasattr(self_obj, "__dict__"):
                for attr in meta.self_attrs:
                    if hasattr(self_obj, attr):
                        v = getattr(self_obj, attr)
                        if not _is_skipped_value(v):
                            snaps[f"self.{attr}"] = snapshot_value(v)

        return snaps, env

    def _extract_args(self, py_frame: types.FrameType, meta: FunctionMeta) -> List[Dict[str, Any]]:
        code = py_frame.f_code
        arg_count = code.co_argcount + code.co_kwonlyargcount
        varnames = list(code.co_varnames[:arg_count])
        if code.co_flags & 0x04:  # CO_VARARGS
            varnames.append(code.co_varnames[arg_count])
            arg_count += 1
        if code.co_flags & 0x08:  # CO_VARKEYWORDS
            varnames.append(code.co_varnames[arg_count])

        locals_map = dict(py_frame.f_locals)
        args: List[Dict[str, Any]] = []
        for idx, name in enumerate(varnames):
            if idx == 0 and name == "self" and meta.is_method:
                continue
            val = locals_map.get(name)
            snap = snapshot_value(val)
            args.append({"name": name, "repr": format_snap(snap, 48), "snap": snap})
        return args

    def _current_user_parent(self) -> Optional[ActiveFrame]:
        for entry in reversed(self._stack):
            if entry["kind"] == "frame":
                return entry["active"]
            if entry["kind"] == "proxy":
                return entry["target"]
        return None

    def _match_call_expr(self, active: ActiveFrame, lineno: int, func_name: str, seq_idx: int) -> Optional[str]:
        candidates = [
            c for c in active.func_meta.calls_by_line.get(lineno, [])
            if c.func_name == func_name
        ]
        if not candidates:
            return None
        if seq_idx < len(candidates):
            return candidates[seq_idx].expr
        return candidates[-1].expr

    def _finalize_pending_line(
        self,
        active: ActiveFrame,
        next_lineno: Optional[int],
        is_returning: bool = False,
        return_arg: Any = None,
        return_f_lasti: Optional[int] = None,
    ) -> None:
        lineno = active.pending_line
        if lineno is None:
            return

        snap_after, _ = self._capture_state(active.py_frame, active.func_meta)
        snap_before = active.pending_snap_before or {}

        diffs: List[Dict[str, str]] = []
        for k, v_after in snap_after.items():
            if k not in snap_before:
                diffs.append({"var": k, "text": f"{k} = {format_snap(v_after, 36)}"})
            elif snap_before[k] != v_after:
                diffs.append({"var": k, "text": diff_snap_pair(k, snap_before[k], v_after)})

        cond_result = None
        cond_meta = active.pending_cond_meta
        if cond_meta is not None:
            outcome: Optional[bool] = None
            if next_lineno is not None and next_lineno != lineno:
                outcome = next_lineno in cond_meta.body_lines
            elif cond_meta.is_pure and active.pending_env_before is not None:
                ok, val = _eval_pure_expr(cond_meta.test_node, active.pending_env_before)
                if ok:
                    outcome = bool(val)
            if outcome is None and is_returning and return_f_lasti is not None:
                explicit_offsets = self._explicit_ret_cache.get(active.py_frame.f_code)
                if explicit_offsets is None:
                    explicit_offsets = _get_explicit_return_offsets(active.py_frame.f_code)
                    self._explicit_ret_cache[active.py_frame.f_code] = explicit_offsets
                outcome = return_f_lasti in explicit_offsets

            if outcome is not None:
                env = active.pending_env_before or {}
                subst = _format_cond_subst(cond_meta.test_node, env, outcome)
                body_has_return = bool(cond_meta.body_lines & set(active.func_meta.return_lines.keys()))
                is_base = bool(
                    outcome
                    and cond_meta.kind in ("if", "elif")
                    and not active.has_child_calls
                    and body_has_return
                    and (
                        is_returning
                        or (next_lineno is not None and next_lineno in cond_meta.body_lines)
                    )
                )
                if is_base:
                    active.hit_base_case = True
                active.last_cond_outcome = (lineno, outcome)
                cond_result = {
                    "expr": cond_meta.expr,
                    "text": subst,
                    "outcome": outcome,
                    "is_base_case": is_base,
                }
                if is_base:
                    active.pending_base_conds.append(cond_result)

        child_calls = list(active.pending_child_calls)
        active.pending_line = None
        active.pending_snap_before = None
        active.pending_env_before = None
        active.pending_cond_meta = None
        active.pending_child_calls = []
        active.call_seq_on_line = 0

        # Skip redundant line_exec on simple leaf `return` if no diffs/conds/child_calls
        if is_returning and lineno in active.func_meta.return_lines and not diffs and not child_calls and cond_result is None:
            return

        self._emit_event(
            {
                "kind": "line_exec",
                "frame_id": active.frame_id,
                "lineno": lineno,
                "state": snap_after,
                "diffs": diffs,
                "cond": cond_result,
                "child_calls": child_calls,
            }
        )

    def _global_trace(self, frame: types.FrameType, event: str, arg: Any) -> Any:
        if not self._active or event != "call":
            return None

        code = frame.f_code
        if code.co_filename != USER_FILENAME:
            return None

        if code.co_name == "<module>":
            return None

        if code.co_name in _PROXY_COMP_NAMES:
            parent = self._current_user_parent()
            if parent is not None:
                self._stack.append({"kind": "proxy", "target": parent, "py_frame": frame})
                return self._proxy_trace
            return None

        if code.co_name in _SKIP_DUNDERS:
            return None

        meta = self._resolve_func_meta(code)
        if meta is None:
            return None

        parent = self._current_user_parent()
        parent_id = parent.frame_id if parent is not None else None
        parent_call_line = parent.pending_line if parent is not None else None

        call_expr: Optional[str] = None
        if parent is not None and parent_call_line is not None:
            parent.has_child_calls = True
            parent.hit_base_case = False
            for c_res in parent.pending_base_conds:
                c_res["is_base_case"] = False
            parent.pending_base_conds.clear()
            call_expr = self._match_call_expr(parent, parent_call_line, meta.name, parent.call_seq_on_line)
            parent.call_seq_on_line += 1

        self._check_limits(extra_frame=True)
        frame_id = self._next_frame_id
        self._next_frame_id += 1

        args_info = self._extract_args(frame, meta)
        args_short = ", ".join(f"{a['name']}={a['repr']}" for a in args_info)
        call_label = f"{meta.name}({args_short})"

        init_state, _ = self._capture_state(frame, meta)
        depth = (self.frames[parent_id]["depth"] + 1) if parent_id is not None else 0

        if parent is not None and parent_call_line is not None:
            self._emit_event(
                {
                    "kind": "call_spawn",
                    "frame_id": parent.frame_id,
                    "lineno": parent_call_line,
                    "child_id": frame_id,
                    "call_expr": call_expr or call_label,
                    "args_short": args_short,
                }
            )

        entry_step = self._emit_event(
            {
                "kind": "enter",
                "frame_id": frame_id,
                "state": init_state,
            }
        )

        frame_rec = {
            "frame_id": frame_id,
            "parent_id": parent_id,
            "parent_call_line": parent_call_line,
            "parent_call_expr": call_expr,
            "func_id": meta.func_id,
            "func_name": meta.name,
            "qualname": meta.qualname,
            "depth": depth,
            "args": args_info,
            "args_short": args_short,
            "call_label": call_label,
            "init_state": init_state,
            "final_state": init_state,
            "entry_step": entry_step,
            "exit_step": None,
            "return_line": None,
            "return_expr": None,
            "return_val": None,
            "is_cache_hit": False,
            "hit_base_case": False,
            "status": "running",
            "error_msg": None,
            "children": [],
        }
        self.frames.append(frame_rec)
        if parent_id is not None:
            self.frames[parent_id]["children"].append(frame_id)

        active = ActiveFrame(frame_id=frame_id, py_frame=frame, func_meta=meta)
        self._stack.append({"kind": "frame", "active": active})
        return self._local_trace

    def _proxy_trace(self, frame: types.FrameType, event: str, arg: Any) -> Any:
        if not self._active:
            return None
        if event == "return":
            if self._stack and self._stack[-1].get("py_frame") is frame:
                self._stack.pop()
        return self._proxy_trace

    def _local_trace(self, frame: types.FrameType, event: str, arg: Any) -> Any:
        if not self._active:
            return None

        active = None
        for entry in reversed(self._stack):
            if entry["kind"] == "frame" and entry["active"].py_frame is frame:
                active = entry["active"]
                break
        if active is None:
            return None

        if event == "line":
            active.had_unhandled_exc = None
            lineno = frame.f_lineno
            if active.pending_line is not None:
                self._finalize_pending_line(active, next_lineno=lineno)

            snap_before, env_before = self._capture_state(frame, active.func_meta)
            active.pending_line = lineno
            active.pending_snap_before = snap_before
            active.pending_env_before = env_before
            active.pending_cond_meta = active.func_meta.conds_by_line.get(lineno)
            active.pending_child_calls = []
            active.call_seq_on_line = 0
            return self._local_trace

        if event == "exception":
            exc_type, exc_val, _ = arg
            if isinstance(exc_val, TraceLimitReached) or exc_type is TraceLimitReached:
                return None
            active.had_unhandled_exc = f"{exc_type.__name__}: {exc_val}"
            return self._local_trace

        if event == "return":
            ret_line = frame.f_lineno
            self._finalize_pending_line(
                active,
                next_lineno=None,
                is_returning=True,
                return_arg=arg,
                return_f_lasti=frame.f_lasti,
            )

            # Pop stack back to this frame
            while self._stack:
                top = self._stack.pop()
                if top["kind"] == "frame" and top["active"] is active:
                    break

            final_state, _ = self._capture_state(frame, active.func_meta)
            frame_rec = self.frames[active.frame_id]
            frame_rec["final_state"] = final_state

            if active.had_unhandled_exc is not None:
                frame_rec["status"] = "error"
                frame_rec["error_msg"] = active.had_unhandled_exc
                frame_rec["return_line"] = ret_line
                exit_step = self._emit_event(
                    {
                        "kind": "error",
                        "frame_id": active.frame_id,
                        "lineno": ret_line,
                        "error_msg": active.had_unhandled_exc,
                        "state": final_state,
                    }
                )
                frame_rec["exit_step"] = exit_step
                return None

            ret_snap = snapshot_value(arg)
            ret_repr = format_snap(ret_snap, 64)
            explicit_ret_no_loop = (
                not active.has_child_calls
                and ret_line in active.func_meta.return_lines
                and not active.func_meta.for_lines
            )
            is_base = (not active.has_child_calls) and (active.hit_base_case or explicit_ret_no_loop)
            is_leaf = not active.has_child_calls
            frame_rec["hit_base_case"] = is_base
            frame_rec["is_leaf"] = is_leaf
            frame_rec["status"] = "returned"
            frame_rec["return_line"] = ret_line
            frame_rec["return_expr"] = active.func_meta.return_lines.get(ret_line)
            frame_rec["return_val"] = {"repr": ret_repr, "snap": ret_snap}

            exit_step = self._emit_event(
                {
                    "kind": "return",
                    "frame_id": active.frame_id,
                    "lineno": ret_line,
                    "return_val": {"repr": ret_repr, "snap": ret_snap},
                    "is_base_case": is_base,
                    "state": final_state,
                }
            )
            frame_rec["exit_step"] = exit_step

            parent = self._current_user_parent()
            if parent is not None and frame_rec["parent_id"] == parent.frame_id:
                call_line = frame_rec["parent_call_line"] or parent.pending_line
                call_info = {
                    "child_id": active.frame_id,
                    "call_expr": frame_rec["parent_call_expr"] or frame_rec["call_label"],
                    "args_short": frame_rec["args_short"],
                    "return_repr": ret_repr,
                    "is_cache_hit": False,
                }
                parent.pending_child_calls.append(call_info)
                self._emit_event(
                    {
                        "kind": "child_return",
                        "frame_id": parent.frame_id,
                        "lineno": call_line,
                        "child_id": active.frame_id,
                        "call_expr": call_info["call_expr"],
                        "return_val": {"repr": ret_repr, "snap": ret_snap},
                        "is_cache_hit": False,
                    }
                )
            return None

        return self._local_trace

    def record_cache_hit(
        self,
        func: Callable[..., Any],
        args: Tuple[Any, ...],
        kwargs: Dict[str, Any],
        cached_val: Any,
    ) -> None:
        """Record a synthetic leaf node when ``@lru_cache`` / ``@cache`` hits."""
        if not self._active:
            return
        code = func.__code__
        meta = self._resolve_func_meta(code)
        if meta is None:
            return

        parent = self._current_user_parent()
        if parent is None:
            return

        parent_call_line = parent.pending_line
        call_expr = None
        if parent_call_line is not None:
            parent.has_child_calls = True
            parent.hit_base_case = False
            for c_res in parent.pending_base_conds:
                c_res["is_base_case"] = False
            parent.pending_base_conds.clear()
            call_expr = self._match_call_expr(parent, parent_call_line, meta.name, parent.call_seq_on_line)
            parent.call_seq_on_line += 1

        self._check_limits(extra_frame=True)
        frame_id = self._next_frame_id
        self._next_frame_id += 1

        # Bind positional/kw args using inspect.signature for readable parameter labels
        args_info: List[Dict[str, Any]] = []
        try:
            sig = inspect.signature(func)
            bound = sig.bind_partial(*args, **kwargs)
            for idx, (k, v) in enumerate(bound.arguments.items()):
                if idx == 0 and k == "self" and meta.is_method:
                    continue
                snap = snapshot_value(v)
                args_info.append({"name": k, "repr": format_snap(snap, 48), "snap": snap})
        except Exception:
            for idx, v in enumerate(args):
                snap = snapshot_value(v)
                args_info.append({"name": f"arg{idx}", "repr": format_snap(snap, 48), "snap": snap})

        args_short = ", ".join(f"{a['name']}={a['repr']}" for a in args_info)
        call_label = f"{meta.name}({args_short})"
        ret_snap = snapshot_value(cached_val)
        ret_repr = format_snap(ret_snap, 64)

        if parent_call_line is not None:
            self._emit_event(
                {
                    "kind": "call_spawn",
                    "frame_id": parent.frame_id,
                    "lineno": parent_call_line,
                    "child_id": frame_id,
                    "call_expr": call_expr or call_label,
                    "args_short": args_short,
                    "is_cache_hit": True,
                }
            )

        entry_step = self._emit_event(
            {
                "kind": "cache_hit",
                "frame_id": frame_id,
                "return_val": {"repr": ret_repr, "snap": ret_snap},
            }
        )

        frame_rec = {
            "frame_id": frame_id,
            "parent_id": parent.frame_id,
            "parent_call_line": parent_call_line,
            "parent_call_expr": call_expr,
            "func_id": meta.func_id,
            "func_name": meta.name,
            "qualname": meta.qualname,
            "depth": self.frames[parent.frame_id]["depth"] + 1,
            "args": args_info,
            "args_short": args_short,
            "call_label": call_label,
            "init_state": {a["name"]: a["snap"] for a in args_info},
            "final_state": {a["name"]: a["snap"] for a in args_info},
            "entry_step": entry_step,
            "exit_step": entry_step,
            "return_line": None,
            "return_expr": None,
            "return_val": {"repr": ret_repr, "snap": ret_snap},
            "is_cache_hit": True,
            "hit_base_case": False,
            "status": "cache_hit",
            "error_msg": None,
            "children": [],
        }
        self.frames.append(frame_rec)
        self.frames[parent.frame_id]["children"].append(frame_id)

        if parent_call_line is not None:
            call_info = {
                "child_id": frame_id,
                "call_expr": call_expr or call_label,
                "args_short": args_short,
                "return_repr": ret_repr,
                "is_cache_hit": True,
            }
            parent.pending_child_calls.append(call_info)
            self._emit_event(
                {
                    "kind": "child_return",
                    "frame_id": parent.frame_id,
                    "lineno": parent_call_line,
                    "child_id": frame_id,
                    "call_expr": call_info["call_expr"],
                    "return_val": {"repr": ret_repr, "snap": ret_snap},
                    "is_cache_hit": True,
                }
            )

    def make_lru_cache(self, maxsize: Optional[int] = 128, typed: bool = False) -> Callable:
        """Trace-aware ``functools.lru_cache`` drop-in replacement."""
        tracer = self

        # Support bare @lru_cache without parentheses
        if callable(maxsize) and isinstance(typed, bool):
            user_fn = maxsize
            return tracer.make_lru_cache(maxsize=128, typed=False)(user_fn)

        def decorator(user_fn: Callable) -> Callable:
            memo: Dict[Any, Any] = {}
            order: collections.deque = collections.deque()
            hits = 0
            misses = 0

            @functools.wraps(user_fn)
            def wrapper(*args: Any, **kwargs: Any) -> Any:
                nonlocal hits, misses
                key = functools._make_key(args, kwargs, typed)
                if key in memo:
                    hits += 1
                    res = memo[key]
                    if maxsize is not None and maxsize > 0 and key in order:
                        order.remove(key)
                        order.append(key)
                    tracer.record_cache_hit(user_fn, args, kwargs, res)
                    return res
                misses += 1
                res = user_fn(*args, **kwargs)
                if maxsize is None or maxsize > 0:
                    memo[key] = res
                    order.append(key)
                    if maxsize is not None and len(order) > maxsize:
                        evicted = order.popleft()
                        memo.pop(evicted, None)
                return res

            def cache_info() -> functools._CacheInfo:
                return functools._CacheInfo(hits, misses, maxsize, len(memo))

            def cache_clear() -> None:
                nonlocal hits, misses
                memo.clear()
                order.clear()
                hits = 0
                misses = 0

            wrapper.cache_info = cache_info  # type: ignore[attr-defined]
            wrapper.cache_clear = cache_clear  # type: ignore[attr-defined]
            wrapper.__wrapped__ = user_fn  # type: ignore[attr-defined]
            return wrapper

        return decorator

    def make_cache(self, user_fn: Callable) -> Callable:
        """Trace-aware ``functools.cache`` drop-in replacement."""
        return self.make_lru_cache(maxsize=None)(user_fn)

    def build_namespace(self, module_name: str = "__main__") -> Dict[str, Any]:
        """Create an execution namespace pre-populated with LeetCode imports and trace hooks."""
        lru = self.make_lru_cache
        cache_fn = self.make_cache

        functools_proxy = types.SimpleNamespace(
            **{k: getattr(functools, k) for k in dir(functools) if not k.startswith("__")}
        )
        functools_proxy.lru_cache = lru
        functools_proxy.cache = cache_fn

        real_import = builtins.__import__

        def custom_import(name: str, globals_: Any = None, locals_: Any = None, fromlist: Any = (), level: int = 0) -> Any:
            if name == "functools":
                return functools_proxy
            return real_import(name, globals_, locals_, fromlist, level)

        safe_builtins = dict(vars(builtins))
        safe_builtins["__import__"] = custom_import

        ns: Dict[str, Any] = {
            "__name__": module_name,
            "__builtins__": safe_builtins,
            # Standard typing
            "List": List,
            "Dict": Dict,
            "Set": Set,
            "Tuple": Tuple,
            "Optional": Optional,
            "Any": Any,
            "Callable": Callable,
            "Union": Union,
            "Iterable": Iterable,
            # Standard DSA helpers
            "collections": collections,
            "defaultdict": collections.defaultdict,
            "Counter": collections.Counter,
            "deque": collections.deque,
            "heapq": heapq,
            "bisect": bisect,
            "itertools": itertools,
            "math": math,
            "inf": math.inf,
            "functools": functools_proxy,
            "lru_cache": lru,
            "cache": cache_fn,
            # LeetCode data structures
            "TreeNode": TreeNode,
            "ListNode": ListNode,
            "Node": Node,
            "build_tree": build_tree,
            "build_list": build_list,
            "build_graph": build_graph,
        }
        return ns

    def run(self, call_expr: Optional[str] = None) -> Dict[str, Any]:
        """Execute ``self.source`` (and optional ``call_expr``) under tracing."""
        compiled_src = compile(self.source, USER_FILENAME, "exec")
        ns = self.build_namespace("__traced__" if call_expr else "__main__")

        stdout_buf = io.StringIO()
        result_val: Any = None
        top_error: Optional[str] = None

        prev_trace = sys.gettrace()
        try:
            with redirect_stdout(stdout_buf):
                if call_expr:
                    exec(compiled_src, ns, ns)
                    compiled_call = compile(call_expr, USER_FILENAME, "eval")
                    self._active = True
                    sys.settrace(self._global_trace)
                    result_val = eval(compiled_call, ns, ns)
                else:
                    self._active = True
                    sys.settrace(self._global_trace)
                    exec(compiled_src, ns, ns)
        except TraceLimitReached:
            # Mark any still-open stack frames as truncated
            while self._stack:
                top = self._stack.pop()
                if top["kind"] == "frame":
                    af: ActiveFrame = top["active"]
                    self.frames[af.frame_id]["status"] = "truncated"
        except Exception as exc:
            top_error = f"{type(exc).__name__}: {exc}"
        finally:
            self._active = False
            sys.settrace(prev_trace)

        functions_payload = {
            fid: {
                "func_id": fm.func_id,
                "qualname": fm.qualname,
                "name": fm.name,
                "start_line": fm.start_line,
                "end_line": fm.end_line,
                "lines": fm.lines,
                "cond_lines": sorted(fm.conds_by_line.keys()),
                "return_lines": sorted(fm.return_lines.keys()),
                "call_lines": sorted(fm.calls_by_line.keys()),
                "for_lines": sorted(fm.for_lines.keys()),
            }
            for fid, fm in self.functions.items()
        }

        roots = [f["frame_id"] for f in self.frames if f["parent_id"] is None]
        final_snap = snapshot_value(result_val)

        total_frames = len(self.frames)
        cache_hits = sum(1 for f in self.frames if f["is_cache_hit"])
        executed_calls = total_frames - cache_hits
        recursive_calls = sum(1 for f in self.frames if f["parent_id"] is not None)
        unique_states = len({(f["func_id"], f["args_short"]) for f in self.frames})

        per_fn_map: Dict[str, Dict[str, Any]] = {}
        for f in self.frames:
            fid = f["func_id"]
            entry = per_fn_map.get(fid)
            if entry is None:
                entry = {
                    "func_id": fid,
                    "name": f["func_name"],
                    "qualname": f["qualname"],
                    "total": 0,
                    "executed": 0,
                    "cached": 0,
                    "base_cases": 0,
                }
                per_fn_map[fid] = entry
            entry["total"] += 1
            if f["is_cache_hit"]:
                entry["cached"] += 1
            else:
                entry["executed"] += 1
            if f["hit_base_case"]:
                entry["base_cases"] += 1

        return {
            "source": self.source,
            "call_expr": call_expr,
            "functions": functions_payload,
            "frames": self.frames,
            "events": self.events,
            "roots": roots,
            "final_result": {
                "repr": format_snap(final_snap, 120),
                "snap": final_snap,
            } if call_expr else None,
            "stdout": stdout_buf.getvalue(),
            "truncated": self.truncated,
            "truncation_reason": self.truncation_reason,
            "top_error": top_error,
            "stats": {
                "total_frames": total_frames,
                "executed_calls": executed_calls,
                "recursive_calls": recursive_calls,
                "unique_states": unique_states,
                "total_steps": len(self.events),
                "max_depth": max((f["depth"] for f in self.frames), default=0),
                "base_cases": sum(1 for f in self.frames if f["hit_base_case"]),
                "cache_hits": cache_hits,
                "per_function": list(per_fn_map.values()),
            },
        }


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def trace_code(
    source: str,
    call_expr: Optional[str] = None,
    *,
    max_frames: int = 250,
    max_steps: int = 4000,
    title: Optional[str] = None,
) -> Dict[str, Any]:
    """Trace Python recursion code (plus an optional ``call_expr``)."""
    clean_src = textwrap.dedent(source).lstrip("\n")
    tracer = RecursionTracer(clean_src, max_frames=max_frames, max_steps=max_steps)
    data = tracer.run(call_expr=call_expr)
    data["title"] = title or call_expr or "Recursion Execution Trace"
    return data


def trace_file(
    path: str,
    call_expr: Optional[str] = None,
    *,
    max_frames: int = 250,
    max_steps: int = 4000,
    title: Optional[str] = None,
) -> Dict[str, Any]:
    """Read a Python file and trace its recursion execution."""
    with open(path, "r", encoding="utf-8") as f:
        source = f.read()
    return trace_code(
        source,
        call_expr=call_expr,
        max_frames=max_frames,
        max_steps=max_steps,
        title=title or path,
    )


def trace_call(
    func: Callable[..., Any],
    *args: Any,
    max_frames: int = 250,
    max_steps: int = 4000,
    title: Optional[str] = None,
    **kwargs: Any,
) -> Dict[str, Any]:
    """Trace an already-defined Python function object called with ``*args, **kwargs``."""
    src_file = inspect.getsourcefile(func)
    if src_file:
        with open(src_file, "r", encoding="utf-8") as f:
            source = f.read()
    else:
        source = textwrap.dedent(inspect.getsource(func))

    # Build a safe call expression if arguments are repr-able, else inject args directly
    arg_parts = [repr(a) for a in args] + [f"{k}={repr(v)}" for k, v in kwargs.items()]
    call_expr = f"{func.__name__}({', '.join(arg_parts)})"
    return trace_code(
        source,
        call_expr=call_expr,
        max_frames=max_frames,
        max_steps=max_steps,
        title=title or call_expr,
    )
