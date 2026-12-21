"""CI-only Python index. Never import or execute the code being indexed."""

import ast
import json
import os
from pathlib import Path
import re
import subprocess

APPROVED = ("api", "render", "campaign_os", "brand", "intelligence")
REPO = "DanielPierre2023/adpilot"


def files(root):
    for folder in APPROVED:
        path = root / "adpilot" / folder
        if path.is_symlink() or path.resolve().parent != root.resolve() / "adpilot":
            continue
        for file in sorted(path.glob("*.py")):
            if not file.is_symlink() and file.is_file() and file.name != "__init__.py":
                yield file


def index(root, sha, run):
    if not re.fullmatch("[0-9a-f]{40}", sha):
        raise ValueError("Full revision required")
    symbols = {}
    calls = {}
    for file in files(root):
        path = file.relative_to(root).as_posix()
        module = path[:-3].replace("/", ".")
        tree = ast.parse(file.read_text(encoding="utf-8"))
        aliases = {}
        for node in tree.body:
            if isinstance(node, ast.ImportFrom):
                prefix = module.split(".")[: -node.level] if node.level else []
                for item in node.names:
                    aliases[item.asname or item.name] = ".".join(
                        filter(None, [*prefix, node.module, item.name])
                    )
            if isinstance(node, ast.Import):
                for item in node.names:
                    if item.asname:
                        aliases[item.asname] = item.name

        def add(node, parent=""):
            if not isinstance(
                node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
            ):
                return
            name = ".".join(filter(None, [module, parent, node.name]))
            symbols[name] = dict(
                symbol=name,
                path=path,
                start=node.lineno,
                end=node.end_lineno,
                kind=type(node).__name__,
                callers=[],
                calls=[],
            )
            calls[name] = set()
            if isinstance(node, ast.ClassDef):
                for child in node.body:
                    add(child, node.name)
                return
            # Deliberately omit dynamic dispatch and calls in nested definitions.
            stack = list(node.body)
            while stack:
                child = stack.pop()
                if isinstance(
                    child,
                    (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef),
                ):
                    continue
                if isinstance(child, ast.Call):
                    if isinstance(child.func, ast.Name):
                        bare = child.func.id
                        calls[name].add(aliases.get(bare, module + "." + bare))
                    elif isinstance(child.func, ast.Attribute) and isinstance(
                        child.func.value, ast.Name
                    ):
                        obj = child.func.value.id
                        if obj == "self" and parent:
                            calls[name].add(
                                module + "." + parent + "." + child.func.attr
                            )
                        elif obj in aliases:
                            calls[name].add(aliases[obj] + "." + child.func.attr)
                stack.extend(ast.iter_child_nodes(child))

        for node in tree.body:
            add(node)
    for symbol in sorted(symbols):
        for target in sorted(calls[symbol].intersection(symbols)):
            symbols[symbol]["calls"].append(target)
            symbols[target]["callers"].append(symbol)
    if not symbols:
        raise ValueError("No approved symbols found")
    return dict(repository=REPO, commit=sha, run=run, symbols=symbols)


if __name__ == "__main__":
    if os.getenv("GITHUB_ACTIONS") != "true" or os.getenv("GITHUB_REPOSITORY") != REPO:
        raise SystemExit("Index generation is restricted to this repository's CI job")
    root = Path(__file__).resolve().parents[1]
    revision = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=root, text=True
    ).strip()
    out = root / "adpilot" / "intelligence" / "symbols.json"
    out.write_text(
        json.dumps(index(root, revision, os.environ["GITHUB_RUN_ID"]), sort_keys=True),
        encoding="utf-8",
    )
