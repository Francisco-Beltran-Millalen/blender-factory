import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image


def group_consecutive(values, max_gap=1):
    groups = []
    for value in values:
        if groups and value - groups[-1][-1] <= max_gap:
            groups[-1].append(int(value))
        else:
            groups.append([int(value)])
    return groups


def figure_columns(dark, min_rows):
    counts = dark.sum(axis=0)
    columns = np.where(counts > min_rows)[0]
    runs = [run for run in group_consecutive(columns, max_gap=5) if run[-1] - run[0] >= 100]
    runs.sort(key=lambda run: run[0])
    return [(run[0], run[-1]) for run in runs[:2]]


def guide_lines(dark, front, side, coverage):
    band = dark[:, front[1] + 10 : side[0] - 10]
    rows = np.where(band.mean(axis=1) > coverage)[0]
    return [group[0] for group in group_consecutive(rows)], set(int(row) for row in rows)


def view_extent(dark, columns, line_rows):
    counts = dark[:, columns[0] : columns[1] + 1].sum(axis=1)
    rows = [row for row in np.where(counts > 3)[0] if row not in line_rows]
    blocks = group_consecutive(rows, max_gap=3)
    biggest = max(blocks, key=len)
    return biggest[0], biggest[-1]


def clean_row(row, line_rows):
    offset = 0
    while True:
        for candidate in (row - offset, row + offset):
            if candidate not in line_rows:
                return candidate
        offset += 1


def crotch_row(dark, center, start_row, stop_row, line_rows):
    column = int(round(center))
    for row in range(start_row, stop_row, -1):
        if row in line_rows:
            continue
        if dark[row, column - 1 : column + 2].any():
            return row
    return None


def front_interval(dark, front, center, row):
    xs = np.where(dark[row, front[0] : front[1] + 1])[0] + front[0]
    xs = xs[xs >= center]
    if len(xs) == 0:
        return None
    return int(xs.min()), int(xs.max()) + 1


def side_interval(dark, side, row):
    xs = np.where(dark[row, side[0] : side[1] + 1])[0] + side[0]
    if len(xs) == 0:
        return None
    return int(xs.min()), int(xs.max()) + 1


def analyse(case, root, out_dir):
    image_path = root / case["reference"]
    image = Image.open(image_path).convert("L")
    gray = np.asarray(image).astype(int)
    height, width = gray.shape
    dark = gray < case["dark_threshold"]
    checks = []

    columns = figure_columns(dark, case["figure_min_dark_rows"])
    checks.append({"name": "two_views_found", "passed": len(columns) == 2, "detail": str(columns)})
    if len(columns) != 2:
        return {"passed": False, "checks": checks}
    front, side = columns

    lines, line_rows = guide_lines(dark, front, side, case["guide_line_coverage"])
    labels = case["labels_top_to_bottom"]
    checks.append({"name": "guide_lines_match_labels", "passed": len(lines) == len(labels), "detail": f"found {len(lines)} lines for {len(labels)} labels: {lines}"})
    if len(lines) != len(labels):
        return {"passed": False, "checks": checks}
    line_by_label = dict(zip(labels, lines))

    front_top, front_bottom = view_extent(dark, front, line_rows)
    side_top, side_bottom = view_extent(dark, side, line_rows)
    tolerance = case["view_height_tolerance_px"]
    top_delta = abs(front_top - side_top)
    bottom_delta = abs(front_bottom - side_bottom)
    checks.append({"name": "views_same_height", "passed": top_delta <= tolerance and bottom_delta <= tolerance, "detail": f"front {front_top}-{front_bottom}, side {side_top}-{side_bottom}, tolerance {tolerance}px"})

    front_center = (front[0] + front[1] + 1) / 2
    ankle_row = line_by_label["ankle"]
    crotch = crotch_row(dark, front_center, line_by_label["mid_thigh"], line_by_label["groin"], line_rows)
    crotch_ok = crotch is not None and line_by_label["groin"] < crotch < line_by_label["mid_thigh"]
    checks.append({"name": "crotch_between_groin_and_mid_thigh", "passed": crotch_ok, "detail": f"crotch row {crotch}"})
    if not crotch_ok:
        return {"passed": False, "checks": checks}
    top_row = crotch + case["crotch_margin_px"]

    ankle_clean = clean_row(ankle_row - 3, line_rows)
    side_at_ankle = side_interval(dark, side, ankle_clean)
    side_center = (side_at_ankle[0] + side_at_ankle[1]) / 2
    meters_per_px = case["leg_length_m"] / (ankle_row - line_by_label["groin"])

    def z_of(row):
        return (ankle_row - row) * meters_per_px

    front_profile = []
    side_profile = []
    missing = []
    for row in range(ankle_row, min(top_row, line_by_label["upper_thigh"]) - 1, -1):
        source = clean_row(row, line_rows)
        f = front_interval(dark, front, front_center, source)
        s = side_interval(dark, side, source)
        if f is None or s is None:
            missing.append(row)
            continue
        front_profile.append([z_of(row), (f[0] - front_center) * meters_per_px, (f[1] - front_center) * meters_per_px])
        side_profile.append([z_of(row), (s[0] - side_center) * meters_per_px, (s[1] - side_center) * meters_per_px])
    checks.append({"name": "profiles_continuous", "passed": not missing, "detail": f"{len(front_profile)} rows, missing {missing[:10]}"})

    pad = 20
    out_dir.mkdir(parents=True, exist_ok=True)
    front_crop = (max(front[0] - pad, 0), min(front[1] + pad, width - 1))
    side_crop = (max(side[0] - pad, 0), min(side[1] + pad, width - 1))
    image.convert("RGB").crop((front_crop[0], 0, front_crop[1] + 1, height)).save(out_dir / "ref_front.png")
    image.convert("RGB").crop((side_crop[0], 0, side_crop[1] + 1, height)).save(out_dir / "ref_side.png")

    landmarks = {label: z_of(row) for label, row in line_by_label.items()}
    landmarks["crotch"] = z_of(top_row)
    return {
        "passed": all(check["passed"] for check in checks),
        "checks": checks,
        "image": str(image_path),
        "image_size": [width, height],
        "front_columns": list(front),
        "side_columns": list(side),
        "front_center_px": front_center,
        "side_center_px": side_center,
        "ankle_row": ankle_row,
        "meters_per_px": meters_per_px,
        "lines_px": line_by_label,
        "crotch_row": crotch,
        "top_row": top_row,
        "landmarks_m": landmarks,
        "front_profile": front_profile,
        "side_profile": side_profile,
        "front_crop": {"file": "ref_front.png", "x0": front_crop[0], "width": front_crop[1] - front_crop[0] + 1, "height": height},
        "side_crop": {"file": "ref_side.png", "x0": side_crop[0], "width": side_crop[1] - side_crop[0] + 1, "height": height},
    }


def main():
    case_path = Path(sys.argv[1]).resolve()
    out_dir = Path(sys.argv[2]).resolve()
    root = case_path.parents[1]
    case = json.loads(case_path.read_text())
    result = analyse(case, root, out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "reference.json").write_text(json.dumps(result, indent=1))
    results_dir = out_dir / "results"
    results_dir.mkdir(exist_ok=True)
    (results_dir / "R00.json").write_text(json.dumps({"id": "R00", "passed": result["passed"], "checks": result["checks"]}, indent=1))
    raise SystemExit(0 if result["passed"] else 1)


if __name__ == "__main__":
    main()
