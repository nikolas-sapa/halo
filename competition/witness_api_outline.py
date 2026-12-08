"""Extract public names and parameter names from modules in one unpacked wheel."""

import ast
import json
import sys
from pathlib import Path


def public(name):
    return not name.startswith("_")


def signature(node):
    args = node.args
    positional = [arg.arg for arg in args.posonlyargs + args.args if arg.arg not in {"self", "cls"}]
    variadic = [f"*{args.vararg.arg}"] if args.vararg else []
    keywords = [arg.arg for arg in args.kwonlyargs]
    extra = [f"**{args.kwarg.arg}"] if args.kwarg else []
    return f"{node.name}({', '.join(positional + variadic + keywords + extra)})"


def outline(root, module):
    stem = root.joinpath(*module.split("."))
    package = stem / "__init__.py"
    source = package if package.is_file() else stem.with_suffix(".py")
    tree = ast.parse(source.read_bytes())
    entries = set()
    for node in tree.body:
        if isinstance(node, ast.ImportFrom):
            entries.update(alias.asname or alias.name for alias in node.names if public(alias.asname or alias.name))
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and public(node.name):
            entries.add(signature(node))
        elif isinstance(node, ast.ClassDef) and public(node.name):
            entries.add(node.name)
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and (public(item.name) or item.name == "__init__"):
                    entries.add(f"{node.name}.{signature(item)}")
    return [f"{module}.{entry}" for entry in sorted(entries)]


if __name__ == "__main__":
    wheel, *modules = sys.argv[1:]
    print(json.dumps([line for module in modules for line in outline(Path(wheel), module)]))
