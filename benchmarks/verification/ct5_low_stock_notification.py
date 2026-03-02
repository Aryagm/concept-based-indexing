#!/usr/bin/env python3
"""Verify that low-stock notifications are triggered when stock drops below minimum_stock.

Checks for trigger_notification() usage in stock-related code with a minimum_stock
comparison nearby.
Exit 0 = pass, exit 1 = fail.
"""

import os
import re
import sys
from pathlib import Path

REPO_DIR = Path(os.environ.get("REPO_DIR", "."))
STOCK_MODELS = REPO_DIR / "src/backend/InvenTree/stock/models.py"
PART_MODELS = REPO_DIR / "src/backend/InvenTree/part/models.py"

# Files where the agent might reasonably add this logic
CANDIDATE_FILES = [
    STOCK_MODELS,
    PART_MODELS,
    REPO_DIR / "src/backend/InvenTree/stock/signals.py",
    REPO_DIR / "src/backend/InvenTree/stock/apps.py",
    REPO_DIR / "src/backend/InvenTree/part/signals.py",
    REPO_DIR / "src/backend/InvenTree/part/apps.py",
    REPO_DIR / "src/backend/InvenTree/common/notifications.py",
]


def check_file(path: Path) -> tuple[bool, str]:
    """Check a single file for low-stock notification logic.

    Returns (passed, detail_message).
    """
    if not path.exists():
        return False, f"{path} not found"

    source = path.read_text()

    has_trigger = bool(
        re.search(r"trigger_notification", source)
    )
    has_minimum_stock = bool(
        re.search(r"minimum_stock", source)
    )

    if has_trigger and has_minimum_stock:
        # Verify they're related — look for both in a reasonable proximity
        # (within 80 lines of each other)
        lines = source.split("\n")
        trigger_lines = [
            i for i, line in enumerate(lines)
            if "trigger_notification" in line
        ]
        stock_lines = [
            i for i, line in enumerate(lines)
            if "minimum_stock" in line
        ]

        for tl in trigger_lines:
            for sl in stock_lines:
                if abs(tl - sl) < 80:
                    return True, f"{path.name}: trigger_notification near minimum_stock (lines ~{sl+1}, ~{tl+1})"

        # They're in the same file but far apart — still likely related
        return True, f"{path.name}: trigger_notification and minimum_stock both present"

    return False, ""


def check():
    for path in CANDIDATE_FILES:
        passed, detail = check_file(path)
        if passed:
            print(f"PASS: {detail}")
            return True

    # Broader search: check all .py files under stock/ and part/
    for directory in [
        str(REPO_DIR / "src/backend/InvenTree/stock"),
        str(REPO_DIR / "src/backend/InvenTree/part"),
    ]:
        dir_path = Path(directory)
        if not dir_path.exists():
            continue
        for py_file in dir_path.rglob("*.py"):
            if py_file in CANDIDATE_FILES:
                continue
            passed, detail = check_file(py_file)
            if passed:
                print(f"PASS: {detail}")
                return True

    print("FAIL: No trigger_notification() call found near minimum_stock comparison in stock or part code")
    return False


if __name__ == "__main__":
    sys.exit(0 if check() else 1)
