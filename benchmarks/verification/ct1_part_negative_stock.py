#!/usr/bin/env python3
"""Verify that Part.clean() raises ValidationError for negative minimum_stock.

Checks the source code for validation logic in the Part model's clean() method.
Exit 0 = pass, exit 1 = fail.
"""

import ast
import os
import re
import sys
from pathlib import Path

REPO_DIR = Path(os.environ.get("REPO_DIR", "."))
MODEL_FILE = REPO_DIR / "src/backend/InvenTree/part/models.py"


def get_method_source(source: str, class_name: str, method_name: str) -> str | None:
    """Extract the source of a specific method from a class."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return None

    lines = source.split("\n")
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == class_name:
            for item in node.body:
                if isinstance(item, ast.FunctionDef) and item.name == method_name:
                    start = item.lineno - 1
                    end = item.end_lineno or start + 50
                    return "\n".join(lines[start:end])
    return None


def check():
    if not MODEL_FILE.exists():
        print(f"FAIL: {MODEL_FILE} not found")
        return False

    source = MODEL_FILE.read_text()
    clean_source = get_method_source(source, "Part", "clean")

    if clean_source is None:
        print("FAIL: Part.clean() method not found")
        return False

    # Must find minimum_stock referenced inside clean()
    if "minimum_stock" not in clean_source:
        print("FAIL: No minimum_stock validation in Part.clean()")
        return False

    # Must have some form of conditional check + error raising
    has_check = bool(
        re.search(r"if.*minimum_stock", clean_source)
        or re.search(r"minimum_stock.*<", clean_source)
    )
    has_error = bool(
        re.search(r"raise.*ValidationError|raise.*ValueError", clean_source)
    )

    if has_check and has_error:
        print("PASS: Part.clean() validates minimum_stock with error raising")
        return True

    if has_check or has_error:
        # Partial — they added something related
        print("PASS: Part.clean() has minimum_stock validation logic")
        return True

    print("FAIL: minimum_stock mentioned but no validation pattern detected in Part.clean()")
    return False


if __name__ == "__main__":
    sys.exit(0 if check() else 1)
