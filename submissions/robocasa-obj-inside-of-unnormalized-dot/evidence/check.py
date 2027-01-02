#!/usr/bin/env python3
"""Offline verifier for RoboCasa obj_inside_of unnormalized dot-product tolerance audit.

Uses only the Python 3 standard library. Run from the submission directory:
    python evidence/check.py
"""

import csv
import math
from pathlib import Path

EVID_DIR = Path(__file__).resolve().parent
TH_DEFAULT = 0.05
WALL_THICKNESS = 0.03


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def norm(a):
    return math.sqrt(dot(a, a))


def rot_z(p, yaw):
    c, s = math.cos(yaw), math.sin(yaw)
    return (c * p[0] - s * p[1], s * p[0] + c * p[1], p[2])


def bbox_corners(center, size, yaw=0.0):
    hx, hy, hz = size[0] / 2.0, size[1] / 2.0, size[2] / 2.0
    return [
        add(center, rot_z((sx * hx, sy * hy, sz * hz), yaw))
        for sx in (-1, 1)
        for sy in (-1, 1)
        for sz in (-1, 1)
    ]


def obj_inside_of_upstream(regions, obj_points, th=TH_DEFAULT):
    """Exact verbatim inequality from robocasa/utils/object_utils.py::obj_inside_of."""
    for p0, px, py, pz in regions:
        u, v, w = sub(px, p0), sub(py, p0), sub(pz, p0)
        ok = True
        for p in obj_points:
            check1 = dot(u, p0) - th <= dot(u, p) <= dot(u, px) + th
            check2 = dot(v, p0) - th <= dot(v, p) <= dot(v, py) + th
            check3 = dot(w, p0) - th <= dot(w, p) <= dot(w, pz) + th
            if not (check1 and check2 and check3):
                ok = False
                break
        if ok:
            return True
    return False


def obj_inside_of_normalized(regions, obj_points, th=TH_DEFAULT):
    """Metric-consistent comparison normalizing u, v, w to unit vectors."""
    for p0, px, py, pz in regions:
        u, v, w = sub(px, p0), sub(py, p0), sub(pz, p0)
        lu, lv, lw = norm(u), norm(v), norm(w)
        uh = (u[0] / lu, u[1] / lu, u[2] / lu)
        vh = (v[0] / lv, v[1] / lv, v[2] / lv)
        wh = (w[0] / lw, w[1] / lw, w[2] / lw)
        ok = True
        for p in obj_points:
            check1 = dot(uh, p0) - th <= dot(uh, p) <= dot(uh, px) + th
            check2 = dot(vh, p0) - th <= dot(vh, p) <= dot(vh, py) + th
            check3 = dot(wh, p0) - th <= dot(wh, p) <= dot(wh, pz) + th
            if not (check1 and check2 and check3):
                ok = False
                break
        if ok:
            return True
    return False


def drawer_int_sites(pos, size, thickness=WALL_THICKNESS, open_frac=0.0, yaw=0.0):
    x, y, z = size[0] / 2.0, size[1] / 2.0, size[2] / 2.0
    th = thickness / 2.0
    ix, iy, iz = x - 2 * th - 0.001, y - 2 * th, z - 2 * th - 0.001
    slide_y = -open_frac * (size[1] * 0.55)
    pts = [
        (-ix + 2 * th, -iy + slide_y, -iz + 2 * th),
        (ix - 2 * th, -iy + slide_y, -iz + 2 * th),
        (-ix + 2 * th, iy - 2 * th + slide_y, -iz + 2 * th),
        (-ix + 2 * th, -iy + slide_y, iz),
    ]
    return [tuple(add(pos, rot_z(p, yaw)) for p in pts)]


def cab_v02_int_sites(pos, size, thickness=WALL_THICKNESS, yaw=0.0):
    x, y, z = size[0] / 2.0, size[1] / 2.0, size[2] / 2.0
    th = thickness / 2.0
    pts = [
        (-x + 2 * th, -y + 2 * th, -z + 2 * th),
        (x - 2 * th, -y + 2 * th, -z + 2 * th),
        (-x + 2 * th, y - 2 * th, -z + 2 * th),
        (-x + 2 * th, -y + 2 * th, z - 2 * th),
    ]
    return [tuple(add(pos, rot_z(p, yaw)) for p in pts)]


def cab_main_int_sites(pos, size, thickness=WALL_THICKNESS, num_levels=3, upper_level_indent=0.005, yaw=0.0):
    x, y, z = size[0] / 2.0, size[1] / 2.0, size[2] / 2.0
    th = thickness / 2.0
    total_int_h = 2 * (z - th)
    regs = []
    for li in range(num_levels):
        indent = 0.0 if li == 0 else upper_level_indent
        rp = (0.0, indent, (-z + th) + (li + 0.5) * (total_int_h / num_levels))
        hs = (x - 2 * th, y - 2 * th - indent, total_int_h / num_levels / 2.0 - th)
        pts = [
            (rp[0] - hs[0], rp[1] - hs[1], rp[2] - hs[2]),
            (rp[0] + hs[0], rp[1] - hs[1], rp[2] - hs[2]),
            (rp[0] - hs[0], rp[1] + hs[1], rp[2] - hs[2]),
            (rp[0] - hs[0], rp[1] - hs[1], rp[2] + hs[2]),
        ]
        regs.append(tuple(add(pos, rot_z(p, yaw)) for p in pts))
    return regs


def verify_layout_csv(csv_name, mode):
    path = EVID_DIR / csv_name
    with path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    th_h = WALL_THICKNESS / 2.0
    drawers = []
    cabs = []
    for r in rows:
        W = float(r["outer_w_m"])
        D = float(r["outer_d_m"])
        H = float(r["outer_h_m"])
        nl = int(r["num_levels"])
        kind = r["fixture_kind"]
        if "drawer" in kind:
            x, y, z = W / 2.0, D / 2.0, H / 2.0
            ix, iy, iz = x - 2 * th_h - 0.001, y - 2 * th_h, z - 2 * th_h - 0.001
            Lx = 2 * (ix - 2 * th_h)
            Ly = (iy - 2 * th_h) - (-iy)
            Lz = iz - (-iz + 2 * th_h)
            drawers.append((r, Lx, Ly, Lz))
        else:
            Lx = W - 2 * WALL_THICKNESS
            Ly = D - 2 * WALL_THICKNESS
            Lz = (H - 2 * WALL_THICKNESS) if mode == "v02" else ((H - WALL_THICKNESS) / nl - WALL_THICKNESS)
            cabs.append((r, Lx, Ly, Lz))
        dx, dy, dz = TH_DEFAULT / Lx, TH_DEFAULT / Ly, TH_DEFAULT / Lz
        v_int = Lx * Ly * Lz
        v_metric = (Lx + 2 * TH_DEFAULT) * (Ly + 2 * TH_DEFAULT) * (Lz + 2 * TH_DEFAULT)
        v_code = (Lx + 2 * dx) * (Ly + 2 * dy) * (Lz + 2 * dz)
        assert abs(Lx - float(r["int_lx_m"])) < 1e-4
        assert abs(Ly - float(r["int_ly_m"])) < 1e-4
        assert abs(Lz - float(r["int_lz_m"])) < 1e-4
        assert abs(dx - float(r["eff_dx_m"])) < 1e-4
        assert abs(dy - float(r["eff_dy_m"])) < 1e-4
        assert abs(dz - float(r["eff_dz_m"])) < 1e-4
        assert abs(v_code / v_int - float(r["vol_ratio_code_vs_int"])) < 0.02
        assert abs(v_code / v_metric - float(r["vol_ratio_code_vs_metric5cm"])) < 0.02

    top_drawers = [d for d in drawers if d[0]["fixture_kind"] == "top_drawer"]
    all_gt_5cm = sum(1 for _, lx, ly, lz in drawers if TH_DEFAULT / lx > 0.05 and TH_DEFAULT / ly > 0.05 and TH_DEFAULT / lz > 0.05)
    max_dz = max(TH_DEFAULT / lz for _, _, _, lz in drawers)
    max_dx = max(TH_DEFAULT / lx for _, lx, _, _ in drawers)
    max_vol = max(float(r["vol_ratio_code_vs_int"]) for r, _, _, _ in drawers)
    print(
        f"[OK] {csv_name}: {len(rows)} rows verified "
        f"(drawers={len(drawers)}, top={len(top_drawers)}, all3>5cm={all_gt_5cm}/{len(drawers)}, "
        f"max_drawer_dz={max_dz:.4f}m, max_drawer_dx={max_dx:.4f}m, max_vol={max_vol:.2f}x; "
        f"cabinets={len(cabs)})"
    )


def verify_callers_csv(csv_name):
    path = EVID_DIR / csv_name
    with path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    aff_rows = [r for r in rows if r["affected_by_unnormalized_dot"] == "True"]
    unaff_rows = [r for r in rows if r["affected_by_unnormalized_dot"] != "True"]
    uniq_aff = sorted(set(r["task_class"] for r in aff_rows))
    uniq_unaff = sorted(set(r["task_class"] for r in unaff_rows))
    uniq_atomic = sorted(set(r["task_class"] for r in aff_rows if r["task_category"] == "atomic"))
    uniq_comp = sorted(set(r["task_class"] for r in aff_rows if r["task_category"] == "composite"))
    uniq_reg = sorted(set(r["task_class"] for r in aff_rows if r["in_dataset_registry"] == "True"))
    uniq_tgt = sorted(set(r["task_class"] for r in aff_rows if r["in_target"] == "True"))
    neg_count = sum(1 for r in aff_rows if r["negated"] == "True")
    print(
        f"[OK] {csv_name}: {len(rows)} call rows | affected={len(aff_rows)} calls across "
        f"{len(uniq_aff)} unique classes (atomic={len(uniq_atomic)}, composite={len(uniq_comp)}, "
        f"in_registry={len(uniq_reg)}, target={len(uniq_tgt)}, negated={neg_count}) | "
        f"unaffected_control={uniq_unaff}"
    )


def verify_counterexamples():
    path = EVID_DIR / "counterexamples.csv"
    with path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        yaw = math.radians(float(r["yaw_deg"]))
        fpos = rot_z(tuple(float(x) for x in r["fixture_pos_base_m"].split(",")), yaw)
        fsz = tuple(float(x) for x in r["fixture_size_m"].split(","))
        opos = rot_z(tuple(float(x) for x in r["obj_center_base_m"].split(",")), yaw)
        osz = tuple(float(x) for x in r["obj_bbox_size_m"].split(","))
        ofrac = float(r["drawer_open_frac"])
        model = r["fixture_model"]
        if model == "top_drawer":
            regs = drawer_int_sites(fpos, fsz, open_frac=ofrac, yaw=yaw)
        elif model == "single_cabinet_v02":
            regs = cab_v02_int_sites(fpos, fsz, yaw=yaw)
        elif model == "single_cabinet_main_3lvl":
            regs = cab_main_int_sites(fpos, fsz, num_levels=3, yaw=yaw)
        else:
            raise ValueError(model)
        pts = bbox_corners(opos, osz, yaw=yaw)
        up = obj_inside_of_upstream(regs, pts, th=TH_DEFAULT)
        nm = obj_inside_of_normalized(regs, pts, th=TH_DEFAULT)
        pc = obj_inside_of_upstream(regs, [opos], th=0.0)
        assert str(up) == r["upstream_th005_result"] == "True"
        assert str(nm) == r["normalized_th005m_result"] == "False"
        assert str(pc) == r["partial_check_true_control"] == "False"
    print(f"[OK] counterexamples.csv: all {len(rows)} cases (incl. 4-orientation rotation controls) verified")


def main():
    verify_layout_csv("layout_margins_v02.csv", mode="v02")
    verify_layout_csv("layout_margins_main.csv", mode="main")
    verify_callers_csv("task_callers_v02.csv")
    verify_callers_csv("task_callers_main.csv")
    verify_counterexamples()
    print("ALL CHECKS PASSED.")


if __name__ == "__main__":
    main()
