#!/usr/bin/env python3
"""Verify that PartFilter has a min_stock range filter (gte/lte).

The agent should add filter fields that allow filtering parts by their
minimum_stock level with range queries (e.g. minimum_stock_gte, minimum_stock_lte).
Exit 0 = pass, exit 1 = fail.
"""

import os
import re
import sys
from pathlib import Path

REPO_DIR = Path(os.environ.get("REPO_DIR", "."))
API_FILE = REPO_DIR / "src/backend/InvenTree/part/api.py"


def check():
    if not API_FILE.exists():
        print(f"FAIL: {API_FILE} not found")
        return False

    source = API_FILE.read_text()

    # Find the PartFilter class section
    match = re.search(r"class PartFilter.*?(?=\nclass |\Z)", source, re.DOTALL)
    if not match:
        print("FAIL: PartFilter class not found")
        return False

    filter_source = match.group(0)

    # Check for range filter patterns on minimum_stock
    # Look for: minimum_stock_gte, minimum_stock_lte, min_stock_gte, min_stock_lte
    # Or NumberFilter / RangeFilter targeting minimum_stock
    has_range_filter = bool(
        re.search(r"minimum_stock_(gte|lte|min|max)\s*=", filter_source)
        or re.search(r"min_stock_(gte|lte)\s*=", filter_source)
        or re.search(r"(NumberFilter|RangeFilter).*minimum_stock.*lookup_expr.*['\"]gte['\"]", filter_source, re.DOTALL)
        or re.search(r"minimum_stock.*NumberFilter.*gte", filter_source, re.DOTALL)
        or re.search(r"filter_minimum_stock.*(gte|lte|range|greater|less)", filter_source, re.IGNORECASE)
    )

    if has_range_filter:
        print("PASS: PartFilter has minimum_stock range filter")
        return True

    # Also accept if they added minimum_stock to Meta.fields with range lookups
    has_meta_field = bool(
        re.search(r"fields\s*=.*minimum_stock", filter_source)
        and re.search(r"minimum_stock.*\[.*gte.*lte", filter_source, re.DOTALL)
    )
    if has_meta_field:
        print("PASS: PartFilter has minimum_stock in Meta.fields with range lookups")
        return True

    # Check if they added a custom filter method
    has_custom_filter = bool(
        re.search(r"def filter_min_stock|def filter_minimum_stock_range", filter_source)
    )
    if has_custom_filter:
        print("PASS: PartFilter has custom minimum_stock filter method")
        return True

    print("FAIL: No minimum_stock range filter (gte/lte) found in PartFilter")
    return False


if __name__ == "__main__":
    sys.exit(0 if check() else 1)
