#!/usr/bin/env python3
"""Lychnos: download full-size ornament files from the public library on GitHub.

The skill itself stays small (Claude accepts skills up to 30 MB): it holds the
catalog, scripts, fonts and 640 px previews (gallery/thumbs/<id>.webp). The
full-size PNG/WebP files and their layers live in the GitHub repository
REPO and are fetched on demand into assets/ornaments/, keeping the same paths.

usage:
  python fetch_assets.py ID [ID ...]        main file of each element (border: whole kit)
  python fetch_assets.py --layers ID ...    plus layers (chistyj, kraski, bez-fona)
  python fetch_assets.py --style petal      all elements of a style (petal, interlace, vine, mosaic)
  python fetch_assets.py --role initial     all elements of a role
  python fetch_assets.py --all [--layers]   the whole library
  python fetch_assets.py --list             ids with role, style and whether present locally

From other scripts:  from fetch_assets import ensure, ensure_ids
Files already present are never downloaded again.

Download order: raw.githubusercontent.com, then github.com/.../raw/..., then a
sparse `git clone` from github.com (works under Claude's default
"standard download sites" network setting). If all fail, the network of the
code sandbox is closed: in Claude, Settings > Capabilities, allow
"standard download sites" (or add github.com and raw.githubusercontent.com).
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request

REPO = os.environ.get("LYCHNOS_REPO", "lychnos-project/lychnos-byzantine-ornament")
BRANCH = os.environ.get("LYCHNOS_BRANCH", "main")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORN = os.path.join(ROOT, "assets", "ornaments")
PREFIX = "assets/ornaments/"


def catalog():
    with open(os.path.join(ORN, "catalog.json"), encoding="utf-8") as fh:
        return json.load(fh)


def files_for(o, layers=False):
    """Paths (relative to assets/ornaments) that element o needs."""
    out = []
    if o.get("file"):
        out.append(o["file"])
    if layers and o.get("layers"):
        out += [p for p in o["layers"].values() if p]
    if o.get("kit"):
        kj = os.path.join(ORN, o["kit"], "kit.json")
        with open(kj, encoding="utf-8") as fh:
            kit = json.load(fh)
        out += [f"{o['kit']}/{n}" for n in kit.get("files", {}).values() if n]
        out.append(f"{o['kit']}/preview.png")
    seen, res = set(), []
    for p in out:
        if p not in seen:
            seen.add(p)
            res.append(p)
    return res


def _missing(rel):
    return [p for p in rel if not os.path.exists(os.path.join(ORN, p))]


def _http(rel):
    """Try plain HTTPS downloads; return the paths that are still missing."""
    left = []
    bases = [f"https://raw.githubusercontent.com/{REPO}/{BRANCH}/",
             f"https://github.com/{REPO}/raw/{BRANCH}/"]
    for p in rel:
        dst = os.path.join(ORN, p)
        ok = False
        for b in bases:
            try:
                with urllib.request.urlopen(b + PREFIX + p, timeout=60) as r:
                    data = r.read()
                if not data:
                    continue
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                with open(dst + ".part", "wb") as fh:
                    fh.write(data)
                os.replace(dst + ".part", dst)
                ok = True
                break
            except Exception:
                continue
        if not ok:
            if p == rel[0]:
                return list(rel)      # the very first file failed: HTTP is blocked, use git
            left.append(p)
    return left


def _git(rel):
    """Sparse partial clone of just the needed files; return still-missing paths."""
    if not shutil.which("git"):
        return rel
    tmp = tempfile.mkdtemp(prefix="lychnos-")
    try:
        url = os.environ.get("LYCHNOS_GIT_URL", f"https://github.com/{REPO}.git")
        run = lambda *a: subprocess.run(["git", *a], cwd=tmp, check=True,
                                        capture_output=True, timeout=600)
        run("clone", "--depth", "1", "--filter=blob:none", "--no-checkout",
            "--branch", BRANCH, url, "r")
        tmp_r = os.path.join(tmp, "r")
        subprocess.run(["git", "sparse-checkout", "set", "--no-cone", *[PREFIX + p for p in rel]],
                       cwd=tmp_r, check=True, capture_output=True, timeout=600)
        subprocess.run(["git", "checkout", BRANCH], cwd=tmp_r, check=True,
                       capture_output=True, timeout=1800)
        left = []
        for p in rel:
            src = os.path.join(tmp_r, PREFIX + p)
            if os.path.exists(src):
                dst = os.path.join(ORN, p)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copyfile(src, dst)
            else:
                left.append(p)
        return left
    except Exception:
        return rel
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def ensure(rel, quiet=False):
    """Make sure the given paths (relative to assets/ornaments) exist locally."""
    need = _missing(list(rel))
    if not need:
        return []
    if not quiet:
        print(f"lychnos: downloading {len(need)} file(s) from github.com/{REPO}", file=sys.stderr)
    left = _http(need)
    if left:
        left = _git(left)
    if left:
        print("lychnos: could not download:\n  " + "\n  ".join(left) +
              "\nThe sandbox has no access to GitHub. In Claude: Settings > Capabilities >"
              " allow standard download sites (or add github.com, raw.githubusercontent.com)."
              f"\nOr download the repository https://github.com/{REPO} and copy its"
              " assets/ornaments folder into the skill.", file=sys.stderr)
    return left


def ensure_ids(ids, layers=False, quiet=False):
    cat = {o["id"]: o for o in catalog()["ornaments"]}
    rel = []
    for i in ids:
        if i not in cat:
            raise SystemExit(f"lychnos: unknown element id {i!r} (see --list)")
        rel += files_for(cat[i], layers)
    return ensure(rel, quiet)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--layers", action="store_true")
    ap.add_argument("--style")
    ap.add_argument("--role")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    els = catalog()["ornaments"]
    if a.list:
        for o in els:
            here = not _missing(files_for(o))
            print(f"{o['id']:34} {o.get('role',''):10} {o.get('style',''):9} {'yes' if here else '-'}")
        return
    ids = list(a.ids)
    for o in els:
        roles = [o.get("role")] + o.get("also_roles", [])
        if a.all or (a.style and o.get("style") == a.style) or (a.role and a.role in roles):
            ids.append(o["id"])
    if not ids:
        ap.error("give element ids, --style, --role or --all")
    left = ensure_ids(dict.fromkeys(ids), a.layers)
    sys.exit(1 if left else 0)


if __name__ == "__main__":
    main()
