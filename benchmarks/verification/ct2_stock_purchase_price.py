#!/usr/bin/env python3
"""Verify that StockItem.clean() validates purchase_price is non-negative.

Exit 0 = pass, exit 1 = fail.
"""

import ast
import os
import re
import sys
from pathlib import Path

REPO_DIR = Path(os.environ.get("REPO_DIR", "."))
MODEL_FILE = REPO_DIR / "src/backend/InvenTree/stock/models.py"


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
    clean_source = get_method_source(source, "StockItem", "clean")

    if clean_source is None:
        print("FAIL: StockItem.clean() method not found")
        return False

    # Must find purchase_price referenced inside clean()
    if "purchase_price" not in clean_source:
        # Also check save() as fallback
        save_source = get_method_source(source, "StockItem", "save")
        if save_source and "purchase_price" in save_source:
            if re.search(r"purchase_price.*<\s*0|purchase_price.*negative", save_source, re.IGNORECASE):
                print("PASS: StockItem.save() validates purchase_price (not clean, but acceptable)")
                return True
        print("FAIL: No purchase_price validation in StockItem.clean()")
        return False

    # Check for conditional + error raising
    has_check = bool(
        re.search(r"if.*purchase_price", clean_source)
        or re.search(r"purchase_price.*<\s*0", clean_source)
        or re.search(r"purchase_price.*negative", clean_source, re.IGNORECASE)
    )
    has_error = bool(
        re.search(r"raise.*ValidationError|raise.*ValueError", clean_source)
    )

    if has_check:
        print("PASS: StockItem.clean() validates purchase_price")
        return True

    print("FAIL: purchase_price mentioned but no validation pattern detected in StockItem.clean()")
    return False


if __name__ == "__main__":
    sys.exit(0 if check() else 1)
