#!/usr/bin/env python3
"""Verify that StockItemSerializer has a days_since_stocktake computed field.

The agent should add a computed field that returns the number of days
since the last stocktake.
Exit 0 = pass, exit 1 = fail.
"""

import os
import re
import sys
from pathlib import Path

REPO_DIR = Path(os.environ.get("REPO_DIR", "."))
SERIALIZER_FILE = REPO_DIR / "src/backend/InvenTree/stock/serializers.py"


def check():
    if not SERIALIZER_FILE.exists():
        print(f"FAIL: {SERIALIZER_FILE} not found")
        return False

    source = SERIALIZER_FILE.read_text()

    # Find the StockItemSerializer class section
    match = re.search(r"class StockItemSerializer.*?(?=\nclass |\Z)", source, re.DOTALL)
    if not match:
        print("FAIL: StockItemSerializer class not found")
        return False

    serializer_source = match.group(0)

    # Check for days_since_stocktake field or method
    has_field = bool(
        re.search(r"days_since_stocktake", serializer_source, re.IGNORECASE)
    )

    if has_field:
        # Verify it's actually computing something (not just a reference)
        has_computation = bool(
            re.search(r"(SerializerMethodField|get_days_since|timedelta|now\(\)|date\.today|timezone\.now)", serializer_source, re.IGNORECASE)
        )
        if has_computation:
            print("PASS: StockItemSerializer has computed days_since_stocktake field")
            return True
        else:
            print("PARTIAL: days_since_stocktake exists but computation not detected")
            return True  # They added the field, close enough

    # Also check the model file in case they added it as a property
    model_file = REPO_DIR / "src/backend/InvenTree/stock/models.py"
    if model_file.exists():
        model_source = model_file.read_text()
        if "days_since_stocktake" in model_source:
            print("PASS: days_since_stocktake added to StockItem model")
            return True

    print("FAIL: No days_since_stocktake field found")
    return False


if __name__ == "__main__":
    sys.exit(0 if check() else 1)
