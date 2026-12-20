#!/usr/bin/env python3
"""Lychnos: build a border of any length from a border kit.

The border = beginning + N whole rapports + end. N is chosen so the border is
as close as possible to the requested length; the rapports are then scaled
along the band by at most a few per cent so the length is exact. Nothing is
ever cut through the middle of a motif.

usage: python build_border.py KITDIR OUT.png (--length-mm L --height-mm H [--dpi 300]
                                              | --length-px L --height-px H)
                              [--no-caps] [--vertical]
In Python: from build_border import build_border
"""
import argparse
import json
import os

import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cv2
import numpy as np


def _load(kit):
    with open(os.path.join(kit, "kit.json"), encoding="utf-8") as fh:
        info = json.load(fh)
    f = info["files"]
    try:  # slim skill: full-size kit files live on GitHub, fetch them if missing
        from fetch_assets import ORN, ensure
        rel = os.path.relpath(os.path.abspath(kit), ORN).replace(os.sep, "/")
        if not rel.startswith(".."):
            ensure([f"{rel}/{n}" for n in f.values() if n], quiet=True)
    except ImportError:
        pass
    rd = lambda n: cv2.imread(os.path.join(kit, n), cv2.IMREAD_UNCHANGED) if n else None
    return info, rd(f["rapport"]), rd(f.get("start")), rd(f.get("end"))


def build_border(kit, length_px, height_px, caps=True, vertical=False):
    info, tile, cap_l, cap_r = _load(kit)
    if not caps:
        cap_l = cap_r = None
    s = height_px / tile.shape[0]                       # scale to the height
    rs = lambda im, w: cv2.resize(im, (max(1, int(round(w))), height_px),
                                  interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC)
    cl = rs(cap_l, cap_l.shape[1] * s) if cap_l is not None else None
    cr = rs(cap_r, cap_r.shape[1] * s) if cap_r is not None else None
    caps_w = (cl.shape[1] if cl is not None else 0) + (cr.shape[1] if cr is not None else 0)
    if caps_w > length_px:                              # too short for ends
        cl = cr = None
        caps_w = 0
    rap_w = tile.shape[1] * s
    n = max(1, round((length_px - caps_w) / rap_w))
    mid_w = length_px - caps_w
    stretch = mid_w / (n * rap_w)
    # draw n rapports at natural scale, then fit the strip to mid_w exactly
    mid = np.hstack([rs(tile, rap_w)] * n)
    mid = cv2.resize(mid, (mid_w, height_px), interpolation=cv2.INTER_CUBIC)
    parts = [p for p in (cl, mid, cr) if p is not None]
    out = np.hstack(parts)
    if vertical:
        out = cv2.rotate(out, cv2.ROTATE_90_CLOCKWISE)
    return out, {"rapports": n, "stretch_pct": round((stretch - 1) * 100, 1),
                 "caps": cl is not None}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("kit")
    ap.add_argument("out")
    ap.add_argument("--length-mm", type=float)
    ap.add_argument("--height-mm", type=float)
    ap.add_argument("--dpi", type=float, default=300)
    ap.add_argument("--length-px", type=int)
    ap.add_argument("--height-px", type=int)
    ap.add_argument("--no-caps", action="store_true")
    ap.add_argument("--vertical", action="store_true")
    a = ap.parse_args()
    mm = a.dpi / 25.4
    L = a.length_px or int(round(a.length_mm * mm))
    H = a.height_px or int(round(a.height_mm * mm))
    img, rep = build_border(a.kit, L, H, not a.no_caps, a.vertical)
    cv2.imwrite(a.out, img)
    print(f"{a.out}: {img.shape[1]}x{img.shape[0]} px, {rep}")
    if abs(rep["stretch_pct"]) > 6:
        print("WARNING: rapports stretched more than 6 %; choose another length or height")


if __name__ == "__main__":
    main()
