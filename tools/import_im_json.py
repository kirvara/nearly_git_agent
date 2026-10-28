# tools/import_im_json.py
"""Import instructions from IM JSON export into import/im/."""

import json
import os
import re
import sys

# Путь к экспорту IM (относительно корня проекта)
JSON_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "..", "instruction_manager_v2", "2810.json"
)
# Куда выгружаем
OUT_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "import", "im"
)

EXT_MAP = {"markdown": ".md", "md": ".md"}


def safe_filename(text, max_len=60):
    """Make a filesystem-safe slug from title."""
    if not text:
        return "untitled"
    slug = re.sub(r"[^\w\s-]", "", text, flags=re.UNICODE)
    slug = re.sub(r"\s+", "_", slug.strip())
    slug = slug[:max_len]
    return slug or "untitled"


def build_yaml(rec):
    lines = ["---"]
    for key in ("id", "title", "content_type", "imported_from", "imported_at", "modified"):
        val = (rec.get(key) or "")
        val = str(val).replace("\n", " ").replace('"', "'")
        lines.append(f'{key}: "{val}"')
    lines.append("---")
    return "\n".join(lines) + "\n"


def main():
    path = os.path.normpath(JSON_PATH)
    if not os.path.exists(path):
        print(f"ERROR: JSON not found: {path}")
        sys.exit(1)

    with open(path, "r", encoding="utf-8") as f:
        records = json.load(f)

    os.makedirs(OUT_DIR, exist_ok=True)

    written = 0
    skipped_deleted = 0
    skipped_empty = 0
    collisions = {}

    for rec in records:
        if rec.get("deleted", 0):
            skipped_deleted += 1
            continue

        content = (rec.get("content") or "").strip()
        if not content:
            skipped_empty += 1
            print(f"SKIP (empty content): {rec.get('id')} | {rec.get('title')}")
            continue

        ctype = (rec.get("content_type") or "text").lower()
        ext = EXT_MAP.get(ctype, ".txt")
        base = f"{rec.get('id', 'noid')}_{safe_filename(rec.get('title'))}"
        fname = base + ext

        # Защита от коллизий
        n = 1
        while os.path.exists(os.path.join(OUT_DIR, fname)):
            n += 1
            fname = f"{base}_{n}{ext}"
        if n > 1:
            collisions[rec.get("id")] = fname

        with open(os.path.join(OUT_DIR, fname), "w", encoding="utf-8", newline="\n") as f:
            f.write(build_yaml(rec))
            f.write("\n")
            f.write(content)
            if not content.endswith("\n"):
                f.write("\n")

        written += 1

    print(f"\nDone.")
    print(f"  Total in JSON: {len(records)}")
    print(f"  Written:       {written}")
    print(f"  Skipped (deleted): {skipped_deleted}")
    print(f"  Skipped (empty):   {skipped_empty}")
    if collisions:
        print(f"  Collisions resolved: {len(collisions)}")
    print(f"  Output: {OUT_DIR}")


if __name__ == "__main__":
    main()