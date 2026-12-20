#!/usr/bin/env python3
"""Lychnos: turn one restored border band into a border KIT.

Every border in Lychnos is stored as a kit, never as one long picture:
  raport.png   one rapport (a whole number of pattern periods) that repeats
               without a seam;
  nachalo.png  the band's own beginning (corner square, end of the frame);
  konec.png    its end (by default the mirror image of the beginning, as
               Byzantine bands are usually symmetric about their middle);
  kit.json     sizes and data for build_border.py;
  preview.png  beginning + 4 rapports + end, to check the joins by eye.

Why: a hand-painted band copied end to end shows its corner squares in the
middle, and the copies differ in height and tone. A rapport cut at the same
point of the design, with its last columns cross-faded into its first ones,
repeats invisibly.

usage: python make_border_kit.py band.png KITDIR [--rows y0 y1] [--no-caps]
       [--periods K] [--id ID] [--source "text"]
  band.png   restored band with transparent background (PNG RGBA), horizontal,
             straightened (deskewed). Vertical bands: rotate them first.
  --rows     keep only these rows (gold edge to gold edge)
  --no-caps  the band has no distinct ends; kit is rapport only
  --periods  pattern periods per rapport (default: about 3, at least 200 px;
             use 1 for wide motifs such as medallions or vine circles)
  --cap-min  shortest beginning/end in px (default ~6 % of the band)
"""
import argparse
import json
import os

import cv2
import numpy as np


def ncc(a, b):
    a = a - a.mean()
    b = b - b.mean()
    return float((a * b).sum() / np.sqrt((a * a).sum() * (b * b).sum() + 1e-6))


def straighten(band):
    """Level the band: fit a straight line to its top edge and shift columns
    by that line (a linear deskew; local wobble of the gold edge is kept)."""
    a = band[..., 3] > 128
    h, w = a.shape
    has = a.any(0)
    xs = np.arange(w)[has]
    top = a.argmax(0)[has].astype(np.float32)
    if len(xs) < 10:
        return band
    m = (xs > w * 0.1) & (xs < w * 0.9)
    k, b = np.polyfit(xs[m], top[m], 1)
    shift = np.round(k * (np.arange(w) - w / 2)).astype(int)
    out = np.zeros_like(band)
    for x in range(w):
        d = shift[x]
        if d > 0:
            out[:h - d, x] = band[d:, x]
        elif d < 0:
            out[-d:, x] = band[:h + d, x]
        else:
            out[:, x] = band[:, x]
    return out


def shift_rows(img, dy):
    out = np.zeros_like(img)
    h = img.shape[0]
    if dy > 0:
        out[dy:] = img[:h - dy]
    elif dy < 0:
        out[:h + dy] = img[-dy:]
    else:
        out[:] = img
    return out


def regular_columns(core, period):
    """Columns that belong to the regular stretch of the frieze: their
    vertical colour profile (averaged over one period) is close to the
    band's typical one. Corner squares, legs of П-headpieces etc. are not."""
    prof = core.mean(axis=2)                              # rows x cols
    # blur along the band by one period and a little across it, so that the
    # slight bowing of a hand-painted band does not count as a difference
    sm = cv2.blur(prof, (max(3, period), max(3, prof.shape[0] // 8)))
    med = np.median(sm[:, sm.shape[1] // 4: 3 * sm.shape[1] // 4], axis=1)
    d = np.abs(sm - med[:, None]).mean(0)
    return d < 2.0 * np.median(d) + 3


def make_kit(band, periods=None, caps=True, cap_min=None):
    if band.shape[2] == 3:
        band = cv2.cvtColor(band, cv2.COLOR_BGR2BGRA)
    band = straighten(band)
    h, w = band.shape[:2]
    core = band[h // 6: h - h // 6, :, :3].astype(np.float32)
    gray = cv2.cvtColor(band[..., :3], cv2.COLOR_BGR2GRAY).astype(np.float32)
    grad = np.abs(np.diff(gray, axis=1))[h // 6: h - h // 6].mean(0)

    # 1. pattern period: autocorrelation in the first half of the band
    #    (many bands are mirrored about the middle, so stay in one half)
    left = core[:, int(w * 0.08): w // 2]
    period = max(range(16, max(17, left.shape[1] // 3)),
                 key=lambda p: ncc(left[:, :-p], left[:, p:]))

    reg = regular_columns(core, period)

    # 2. rapport of k periods, cut at a quiet column x0 where the design at x0
    #    and at x0+L look most alike
    k = periods or max(1, round(max(200, 3 * period) / period))
    win, fade = 12, max(12, period // 4)
    best = None
    for L in range(k * period - 6, k * period + 7):
        # search the regular stretch of the first half (the ends of a band
        # often hold corner squares or the legs of a П-shaped headpiece)
        lo, hi = int(w * 0.05), w // 2 - L - fade - win
        if hi <= lo:
            hi = w - L - fade - win
        for x0 in range(lo, max(lo + 1, hi)):
            if not reg[x0 - win:x0 + L + fade + win].all():
                continue
            if x0 + L + fade + win > w:
                break
            c = ncc(core[:, x0 - win:x0 + win], core[:, x0 + L - win:x0 + L + win])
            s = c - 0.01 * grad[max(0, x0 - 3):x0 + 3].mean()
            if best is None or s > best[0]:
                best = (s, c, x0, L)
    if best is None:
        raise SystemExit("band too short for a rapport: need at least 2 rapports of pattern")
    _, match, x0, L = best

    # 3. seamless wrap: cross-fade the columns after the rapport into its start
    T = band[:, x0:x0 + L + fade].astype(np.float32)
    tile = T[:, :L].copy()
    t = np.linspace(0, 1, fade, dtype=np.float32)[None, :, None]
    tile[:, :fade] = T[:, L:L + fade] * (1 - t) + T[:, :fade] * t
    tile = tile.astype(np.uint8)

    # 4. end caps: the band's own beginning, cut in the same phase as the
    #    rapport (x0 - j*L) so cap and rapport join, as short as possible but
    #    at least cap_min px (corner square, leg). The end mirrors it.
    cap_l = cap_r = None
    info_dy = 0
    if caps:
        cols = np.where((band[..., 3] > 128).mean(0) > 0.5)[0]
        start = int(cols[0]) if len(cols) else 0
        cap_min = cap_min or max(int(0.6 * period), int(0.06 * w))
        e = x0
        while e - L - start >= cap_min:
            e -= L
        # hand-painted periods drift: fine-tune e so the cap's last columns
        # match the columns just before the rapport
        r = max(3, period // 4)
        ref = core[:, x0 - win:x0]
        cands = [c for c in range(e - r, e + r + 1) if c - win >= start + cap_min // 2]
        if cands:
            e = max(cands, key=lambda c: ncc(core[:, c - win:c], ref))
        cap_l = band[:, start:e]
        # align the cap vertically to the rapport at the join
        # (compare the row profiles: cap's last period vs the whole rapport)
        cp = cap_l[:, -min(period, cap_l.shape[1]):, :3].astype(np.float32).mean(1)
        tp = tile[..., :3].astype(np.float32).mean(1)
        m = max(2, h // 12)
        dy = max(range(-m, m + 1), key=lambda d: ncc(np.roll(cp, d, 0)[m:-m], tp[m:-m]))
        info_dy = dy
        cap_l = shift_rows(cap_l, dy)
        cap_r = np.ascontiguousarray(cap_l[:, ::-1])
    info = {"period_px": int(period), "rapport_px": int(L), "rapport_periods": int(k),
            "height_px": int(h), "match": round(match, 2),
            "cap_px": int(cap_l.shape[1]) if caps else 0,
            "cap_shift_px": int(info_dy) if caps else 0}
    return tile, cap_l, cap_r, info


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("band")
    ap.add_argument("kitdir")
    ap.add_argument("--rows", nargs=2, type=int)
    ap.add_argument("--no-caps", action="store_true")
    ap.add_argument("--periods", type=int)
    ap.add_argument("--cap-min", type=int, help="shortest beginning/end, px")
    ap.add_argument("--id")
    ap.add_argument("--source", default="")
    a = ap.parse_args()
    band = cv2.imread(a.band, cv2.IMREAD_UNCHANGED)
    if a.rows:
        band = band[a.rows[0]:a.rows[1]]
    tile, cap_l, cap_r, info = make_kit(band, a.periods, not a.no_caps, a.cap_min)
    os.makedirs(a.kitdir, exist_ok=True)
    cv2.imwrite(os.path.join(a.kitdir, "raport.png"), tile)
    parts = [tile] * 4
    if cap_l is not None:
        cv2.imwrite(os.path.join(a.kitdir, "nachalo.png"), cap_l)
        cv2.imwrite(os.path.join(a.kitdir, "konec.png"), cap_r)
        parts = [cap_l] + parts + [cap_r]
    cv2.imwrite(os.path.join(a.kitdir, "preview.png"), np.hstack(parts))
    info.update({"id": a.id or os.path.basename(os.path.normpath(a.kitdir)),
                 "format": "lychnos-border-kit/1",
                 "files": {"rapport": "raport.png",
                           "start": "nachalo.png" if cap_l is not None else None,
                           "end": "konec.png" if cap_l is not None else None},
                 "source": a.source})
    with open(os.path.join(a.kitdir, "kit.json"), "w", encoding="utf-8") as fh:
        json.dump(info, fh, ensure_ascii=False, indent=2)
    print(json.dumps(info, ensure_ascii=False))
    if info["match"] < 0.5:
        print("WARNING: weak match; check preview.png, try --periods or a cleaner band")


if __name__ == "__main__":
    main()
