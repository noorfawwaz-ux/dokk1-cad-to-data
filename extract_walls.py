"""Extract columns and wall centerlines from a flattened DXF (everything on one layer).
Usage: python extract_walls.py Ground_Floor_Plan.dxf out_prefix
Output: <prefix>_columns.csv, <prefix>_walls.csv  (units: mm, same coordinates as the linked CAD in Revit)
"""
import sys, csv, math
import numpy as np
import ezdxf

LW_STRUCT = 25     # thick lines: columns, cores, structural walls
LW_PARTITION = 13  # thinner lines: partitions / inner walls
T_MIN, T_MAX = 60, 600      # accepted wall thickness (mm) = distance between the 2 parallel lines
MIN_OVERLAP = 300           # minimum wall length (mm)
ANGLE_TOL = math.radians(1.0)
COL_MAX = 1500              # a closed shape smaller than this is a column

def load(path):
    doc = ezdxf.readfile(path)
    ins = [e for e in doc.modelspace() if e.dxftype() == "INSERT"][0]
    ox, oy = ins.dxf.insert.x, ins.dxf.insert.y          # block insertion offset (mm)
    sc = ins.dxf.xscale                                   # some floors are inserted with a scale factor
    return doc.blocks[ins.dxf.name], ox, oy, sc

def polys(blk, lw, sc=1.0, ox=0.0, oy=0.0):
    """Polylines of a given lineweight, already transformed to CAD model coordinates (mm)."""
    for e in blk:
        if e.dxftype() == "POLYLINE" and e.dxf.lineweight == lw:
            pts = [(v.dxf.location.x * sc + ox, v.dxf.location.y * sc + oy) for v in e.vertices]
            if len(pts) >= 2:
                yield pts, e.is_closed

def is_column(pts, closed):
    xs, ys = zip(*pts)
    w, h = max(xs) - min(xs), max(ys) - min(ys)
    shut = closed or math.dist(pts[0], pts[-1]) < 1
    return shut and 100 < w < COL_MAX and 100 < h < COL_MAX and len(pts) <= 6, w, h

def segments(plist):
    out = []
    for pts, closed in plist:
        if closed: pts = pts + [pts[0]]
        out += [(a[0], a[1], b[0], b[1]) for a, b in zip(pts, pts[1:])
                if math.dist(a, b) >= MIN_OVERLAP]
    return np.array(out, float).reshape(-1, 4)

def pair_lines(seg):
    """Find pairs of parallel segments that form a double-line wall -> centerline + thickness."""
    if len(seg) < 2: return []
    d = seg[:, 2:] - seg[:, :2]
    L = np.hypot(d[:, 0], d[:, 1]); u = d / L[:, None]
    ang = np.arctan2(u[:, 1], u[:, 0]) % math.pi
    res = []
    for i in range(len(seg)):
        da = np.abs(ang - ang[i]); da = np.minimum(da, math.pi - da)
        cand = np.where((da < ANGLE_TOL) & (np.arange(len(seg)) > i))[0]
        if not len(cand): continue
        n = np.array([-u[i, 1], u[i, 0]])
        p0 = seg[i, :2]
        a = seg[cand, :2] - p0; b = seg[cand, 2:] - p0
        dist = (a @ n + b @ n) / 2                      # signed distance of each candidate from line i
        keep = (np.abs(dist) >= T_MIN) & (np.abs(dist) <= T_MAX)
        for k, dd in zip(cand[keep], dist[keep]):
            t1, t2 = sorted([(seg[k, :2] - p0) @ u[i], (seg[k, 2:] - p0) @ u[i]])
            s, e = max(0, t1), min(L[i], t2)
            if e - s >= MIN_OVERLAP:
                c0 = p0 + u[i] * s + n * dd / 2; c1 = p0 + u[i] * e + n * dd / 2
                res.append((c0[0], c0[1], c1[0], c1[1], abs(dd)))
    return res

def dedupe(items, tol=30):
    seen, out = set(), []
    for it in items:
        key = tuple(round(v / tol) for v in it[:4])
        key2 = (key[2], key[3], key[0], key[1])
        if key in seen or key2 in seen: continue
        seen.add(key); out.append(it)
    return out

def main(path, prefix):
    blk, ox, oy, sc = load(path)
    cols, struct_polys = [], []
    for pts, closed in polys(blk, LW_STRUCT, sc, ox, oy):
        ok, w, h = is_column(pts, closed)
        if ok:
            xs, ys = zip(*pts)
            cols.append(((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, w, h))
        else:
            struct_polys.append((pts, closed))
    walls = []
    for kind, pl in (("structural", struct_polys), ("partition", list(polys(blk, LW_PARTITION, sc, ox, oy)))):
        for x1, y1, x2, y2, t in dedupe(pair_lines(segments(pl))):
            walls.append((kind, x1, y1, x2, y2, round(t)))
    with open(prefix + "_columns.csv", "w", newline="") as f:
        w_ = csv.writer(f); w_.writerow(["cx_mm", "cy_mm", "width_mm", "depth_mm"])
        w_.writerows([[round(v, 1) for v in c] for c in cols])
    with open(prefix + "_walls.csv", "w", newline="") as f:
        w_ = csv.writer(f); w_.writerow(["kind", "x1_mm", "y1_mm", "x2_mm", "y2_mm", "thickness_mm"])
        w_.writerows([[k] + [round(v, 1) for v in r[:4]] + [r[4]] for k, *r in
                      [(wl[0], *wl[1:5], wl[5]) for wl in walls]])
    print(f"{path}: {len(cols)} columns, {len(walls)} walls "
          f"({sum(w[0]=='structural' for w in walls)} structural, {sum(w[0]=='partition' for w in walls)} partition)")

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
