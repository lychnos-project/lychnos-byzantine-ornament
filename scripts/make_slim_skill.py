#!/usr/bin/env python3
"""Lychnos: pack the small, uploadable skill zip from the full library.

Claude accepts a skill only up to 30 MB (all files, uncompressed). The full
library (this repository) is much bigger, so the zip keeps SKILL.md, scripts,
templates, fonts, catalog.json, border kit.json files and the 640 px previews
(gallery/thumbs); full-size images are left out and fetched on demand by
scripts/fetch_assets.py.

usage: python make_slim_skill.py [OUT.zip]   (default: dist/lychnos-byzantine-ornament.zip)
"""
import os
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NAME = "lychnos-byzantine-ornament"
LIMIT_MB, LIMIT_FILES = 30, 200
SKIP_DIRS = {".git", ".github", "dist", "__pycache__"}
SKIP_TOP = {"README.md", "LICENSE.md", ".gitignore", ".gitattributes"}


def keep(rel):
    parts = rel.split("/")
    if parts[0] in SKIP_TOP or any(p in SKIP_DIRS for p in parts):
        return False
    if rel == "gallery/index.html":          # needs the full images; GitHub only
        return False
    if rel.startswith("assets/ornaments/"):  # only metadata, images come from GitHub
        return rel.endswith(".json")
    return True


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "dist", NAME + ".zip")
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    files = []
    for d, dirs, fs in os.walk(ROOT):
        dirs[:] = sorted(x for x in dirs if x not in SKIP_DIRS)
        for f in sorted(fs):
            rel = os.path.relpath(os.path.join(d, f), ROOT).replace(os.sep, "/")
            if keep(rel):
                files.append(rel)
    total = sum(os.path.getsize(os.path.join(ROOT, f)) for f in files)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in files:
            z.write(os.path.join(ROOT, f), f"{NAME}/{f}")
    mb = total / 1e6
    print(f"{out}: {len(files)} files, {mb:.1f} MB uncompressed, "
          f"{os.path.getsize(out) / 1e6:.1f} MB zip")
    if mb >= LIMIT_MB or len(files) > LIMIT_FILES:
        sys.exit(f"over Claude's skill limit ({LIMIT_MB} MB / {LIMIT_FILES} files)")


if __name__ == "__main__":
    main()
