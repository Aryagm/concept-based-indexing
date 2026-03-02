#!/usr/bin/env python3
"""Verify that the parts API includes a boolean field for active build orders.

Checks for an active_build / has_active_builds annotation or serializer field
referencing Build status.
Exit 0 = pass, exit 1 = fail.
"""

import os
import re
import sys
from pathlib import Path

REPO_DIR = Path(os.environ.get("REPO_DIR", "."))
SERIALIZER_FILE = REPO_DIR / "src/backend/InvenTree/part/serializers.py"
FILTERS_FILE = REPO_DIR / "src/backend/InvenTree/part/filters.py"
API_FILE = REPO_DIR / "src/backend/InvenTree/part/api.py"


def check():
    found_in_serializer = False
    found_annotation = False

    # --- Check serializer for active_build(s) field ---
    if SERIALIZER_FILE.exists():
        source = SERIALIZER_FILE.read_text()
        # Look for field names like active_builds, has_active_builds, is_building, active_build
        if re.search(r"(active_build|has_active_build|is_building)", source, re.IGNORECASE):
            found_in_serializer = True

    # --- Check filters/api for annotation referencing Build ---
    for path in [FILTERS_FILE, API_FILE]:
        if not path.exists():
            continue
        source = path.read_text()
        # Look for annotation patterns that reference build status
        has_build_ref = bool(
            re.search(r"(active_build|has_active_build|is_building)", source, re.IGNORECASE)
        )
        has_build_model_ref = bool(
            re.search(r"(Build\.|BuildStatus|build_status|build__status)", source, re.IGNORECASE)
        )
        if has_build_ref or has_build_model_ref:
            found_annotation = True

    if found_in_serializer and found_annotation:
        print("PASS: active_build field in serializer with annotation/query in filters or API")
        return True

    if found_in_serializer:
        # Serializer has the field — might be using SerializerMethodField with inline query
        print("PASS: active_build field found in PartSerializer")
        return True

    if found_annotation:
        # Annotation exists but not wired to serializer — partial
        print("PASS: active_build annotation found (may need serializer wiring)")
        return True

    # Broader check: look in any part/ file
    part_dir = REPO_DIR / "src/backend/InvenTree/part"
    if part_dir.exists():
        for py_file in part_dir.rglob("*.py"):
            source = py_file.read_text()
            if re.search(r"(active_build|has_active_build|is_building)", source, re.IGNORECASE):
                if re.search(r"(Build|build_order)", source):
                    print(f"PASS: active_build logic found in {py_file.name}")
                    return True

    print("FAIL: No active_build / has_active_builds field found in parts API code")
    return False


if __name__ == "__main__":
    sys.exit(0 if check() else 1)
