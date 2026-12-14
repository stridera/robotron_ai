#!/usr/bin/env python3
"""herd_validate.py - validate engine/herd_model.py against lab traces (LAB_TRACE=1 .jsonl.trace files).

  python3 tools/mamelab/herd_validate.py DIR [DIR ...] [--first N] [--hz 10 20 30 40] [--starts 0 10 20 ...]

For every episode (first life only) and start tick s: take the grunts at s, run the model along the bot's ACTUAL
player path for h ticks and compare with the tracked grunts at s+h (survivors only: grunts the bot shot are not a
motion error). Reports per start phase and horizon: median / p90 position error, centroid error, and how well
"a grunt within R_COL px of the player at tick s+h" is predicted (min predicted distance vs the real label; also the
no-motion baseline). Needs numpy.
"""
import argparse
import glob
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from engine import herd_model as hm  # noqa: E402

R_COL = 30.0


def load_life(path):
    ticks = []
    for ln in open(path):
        r = json.loads(ln)
        k = r.get("k")
        if k == "t":
            ticks.append(r)
        elif k == "d" or (k == "g" and ticks):
            break
    return ticks


def track(ticks):
    """Per tick: (positions (N,2), ids (N,)) with nearest-neighbour association between consecutive ticks."""
    out = []
    nid = 0
    prev_g = prev_id = None
    for r in ticks:
        g = np.array([[e[1], e[2]] for e in r["e"] if e[0] == "Grunt"], np.float32).reshape(-1, 2)
        if prev_g is None or not len(prev_g):
            ids = np.arange(nid, nid + len(g)); nid += len(g)
        else:
            ids = -np.ones(len(g), int)
            if len(g):
                d = np.hypot(prev_g[:, None, 0] - g[None, :, 0], prev_g[:, None, 1] - g[None, :, 1])
                order = np.dstack(np.unravel_index(np.argsort(d, axis=None), d.shape))[0]
                used_p = set(); used_c = set()
                for a, b in order:
                    if d[a, b] > 16.0:
                        break
                    if a in used_p or b in used_c:
                        continue
                    ids[b] = prev_id[a]; used_p.add(a); used_c.add(b)
                for b in np.where(ids < 0)[0]:
                    ids[b] = nid; nid += 1
        out.append((g, ids, (r["v"][2], r["v"][3])))
        prev_g, prev_id = g, ids
    return out


def pct(a, q):
    return float(np.percentile(a, q)) if len(a) else float("nan")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dirs", nargs="+")
    ap.add_argument("--first", type=int, default=100)
    ap.add_argument("--hz", type=int, nargs="+", default=[10, 20, 30, 40])
    ap.add_argument("--starts", type=int, nargs="+", default=[0, 10, 20, 30, 45, 60, 90])
    ap.add_argument("--no-online-p", action="store_true")
    ap.add_argument("--kp", action="store_true", help="move probability by grunts killed so far (observed along the path) instead of the wave age")
    ap.add_argument("--rcol", type=float, default=R_COL)
    a = ap.parse_args()
    err = {}      # (s, h) -> list of per-grunt errors (model)
    err0 = {}     # same for the static-grunt baseline
    cen = {}
    dens = {}
    col = {}      # (s,h) -> list of (label, min pred dist, min static dist)
    nep = 0
    for d in a.dirs:
        for f in sorted(glob.glob(os.path.join(d, "*.jsonl.trace")))[: a.first]:
            ticks = load_life(f)
            if len(ticks) < 20:
                continue
            nep += 1
            tr = track(ticks)
            trk = hm.Tracker()
            ps = []
            for g, ids, pl in tr:
                trk.update(g)
                ps.append(trk.p_steady())
            path = np.array([t[2] for t in tr], np.float32)
            nk = np.array([len(tr[0][0]) - len(t[0]) for t in tr], np.float32)
            for s in a.starts:
                if s >= len(tr):
                    continue
                g0, id0, _ = tr[s]
                if len(g0) < 8:
                    continue
                pss = hm.P_SS if a.no_online_p or s < 40 else ps[s]
                for h in a.hz:
                    if s + h >= len(tr):
                        continue
                    kl = (nk[s + 1: s + h + 1] if a.kp else None)
                    pred = hm.predict(g0, path[s + 1: s + h + 1], age0=s, p_ss=pss, kills=kl)[-1]
                    g1, id1, plh = tr[s + h]
                    pos1 = {int(i): k for k, i in enumerate(id1)}
                    sel = [(k, pos1[int(i)]) for k, i in enumerate(id0) if int(i) in pos1]
                    if len(sel) < 5:
                        continue
                    k0 = np.array([x[0] for x in sel]); k1 = np.array([x[1] for x in sel])
                    e = np.hypot(pred[k0, 0] - g1[k1, 0], pred[k0, 1] - g1[k1, 1])
                    e0 = np.hypot(g0[k0, 0] - g1[k1, 0], g0[k0, 1] - g1[k1, 1])
                    err.setdefault((s, h), []).extend(e.tolist())
                    err0.setdefault((s, h), []).extend(e0.tolist())
                    cen.setdefault((s, h), []).append(float(np.hypot(*(pred[k0].mean(0) - g1[k1].mean(0)))))
                    pl_ = np.array(plh, np.float32)
                    dact = np.hypot(g1[k1, 0] - pl_[0], g1[k1, 1] - pl_[1])
                    dprd = np.hypot(pred[k0, 0] - pl_[0], pred[k0, 1] - pl_[1])
                    dsta = np.hypot(g0[k0, 0] - pl_[0], g0[k0, 1] - pl_[1])
                    lab = bool((dact < a.rcol).any())
                    col.setdefault((s, h), []).append((lab, float(dprd.min()), float(dsta.min())))
                    dens.setdefault((s, h), []).append((int((dact < 80).sum()), float((dprd < 80).sum()), int((dsta < 80).sum())))
    print(f"episodes {nep}  (first life, model p_ss online for start >= 40)")
    print("start  h | n grunts | err med / p90 (model) | static baseline med / p90 | centroid err med / p90")
    for s in a.starts:
        for h in a.hz:
            k = (s, h)
            if k not in err:
                continue
            e, e0, c = np.array(err[k]), np.array(err0[k]), np.array(cen[k])
            print(f"{s:5d} {h:3d} | {len(e):7d} | {pct(e, 50):6.1f} / {pct(e, 90):6.1f} | {pct(e0, 50):6.1f} / {pct(e0, 90):6.1f} | {pct(c, 50):6.1f} / {pct(c, 90):6.1f}")
    allk = [k for k in col if True]
    print("collision prediction, SURVIVING grunts only (label: any tracked grunt < %d px of the player at s+h; pred: min model distance < T)" % a.rcol)
    print("start  h |  n  base rate | T=30 sens/spec | T=45 sens/spec | T=60 sens/spec | AUC model / static")
    for s in a.starts:
        for h in a.hz:
            k = (s, h)
            if k not in col:
                continue
            L = np.array([x[0] for x in col[k]]); M = np.array([x[1] for x in col[k]]); S = np.array([x[2] for x in col[k]])
            cells = []
            for T in (30, 45, 60):
                pr = M < T
                sens = (pr & L).sum() / max(L.sum(), 1); spec = (~pr & ~L).sum() / max((~L).sum(), 1)
                cells.append(f"{sens:4.2f}/{spec:4.2f}")
            # AUC of -distance as the score
            def auc(score):
                pos = score[L]; neg = score[~L]
                if not len(pos) or not len(neg):
                    return float("nan")
                return float(((pos[:, None] < neg[None, :]).mean() + 0.5 * (pos[:, None] == neg[None, :]).mean()))
            print(f"{s:5d} {h:3d} | {len(L):4d}  {L.mean():5.2f}    | {cells[0]}      | {cells[1]}      | {cells[2]}      | {auc(M):.3f} / {auc(S):.3f}")
    print("grunts within 80 px of the player at s+h (survivors): actual mean, model mean, static mean, corr(model, actual), MAE model / static")
    for s in a.starts:
        for h in a.hz:
            k = (s, h)
            if k not in dens:
                continue
            D = np.array(dens[k], float)
            if D[:, 0].std() == 0 or D[:, 1].std() == 0:
                cr = float("nan")
            else:
                cr = float(np.corrcoef(D[:, 0], D[:, 1])[0, 1])
            print(f"{s:5d} {h:3d} | n {len(D):4d}  {D[:,0].mean():5.2f} {D[:,1].mean():5.2f} {D[:,2].mean():5.2f}  corr {cr:5.2f}  MAE {np.abs(D[:,0]-D[:,1]).mean():4.2f} / {np.abs(D[:,0]-D[:,2]).mean():4.2f}")


if __name__ == "__main__":
    main()
