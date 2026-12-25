import csv
import math
import os
import shutil
from collections import defaultdict
from datetime import datetime
from pathlib import Path
import numpy as np

BASE_DIR = Path(r"d:\Fall_Alert\Fall_Alert_Sys")
NEW_DATASET_DIR = BASE_DIR / "New_dataset"
OUT_DIR = BASE_DIR / "dataset_new"

UMAFALL_DIR = NEW_DATASET_DIR / "UMAFall_Dataset_corrected_version"
UPFALL_CSV = NEW_DATASET_DIR / "CompleteDataSet.csv"
KAGGLE_CSV = NEW_DATASET_DIR / "fall_detection.csv"

G_TO_MS2 = 9.80665
DEG_TO_RAD = math.pi / 180.0
STEP_MS = 20.0
MIN_SAMPLES = 100  # 2.0 seconds at 50 Hz
HEADER = "timestamp,accX,accY,accZ,gyroX,gyroY,gyroZ\n"


def dedup_and_sort(t_list, xyz_list):
    """Sort by timestamp and average duplicate timestamps."""
    t = np.asarray(t_list, dtype=np.float64)
    xyz = np.asarray(xyz_list, dtype=np.float64)
    order = np.argsort(t, kind="mergesort")
    t = t[order]
    xyz = xyz[order]
    unique_t, inv, counts = np.unique(t, return_inverse=True, return_counts=True)
    if len(unique_t) == len(t):
        return t, xyz
    out = np.zeros((len(unique_t), xyz.shape[1]), dtype=np.float64)
    np.add.at(out, inv, xyz)
    out /= counts[:, None]
    return unique_t, out


def write_ei_csv(path: Path, acc: np.ndarray, gyro: np.ndarray):
    """Write Edge Impulse CSV with 20ms integer timestamps."""
    n = len(acc)
    with path.open("w", newline="", encoding="utf-8") as f:
        f.write(HEADER)
        for i in range(n):
            ts = i * 20
            f.write(
                f"{ts},{acc[i,0]:.6f},{acc[i,1]:.6f},{acc[i,2]:.6f},"
                f"{gyro[i,0]:.6f},{gyro[i,1]:.6f},{gyro[i,2]:.6f}\n"
            )


def process_umafall(out_fall: Path, out_adl: Path):
    stats = {
        "fall_files": 0,
        "adl_files": 0,
        "fall_samples": 0,
        "adl_samples": 0,
        "skipped_no_wrist": 0,
        "skipped_short": 0,
        "skipped_label": 0,
        "acc_mag_means": [],
        "acc_min": float("inf"),
        "acc_max": float("-inf"),
        "gyro_min": float("inf"),
        "gyro_max": float("-inf"),
    }

    csv_files = sorted(UMAFALL_DIR.glob("*.csv"))
    for csv_path in csv_files:
        name_lower = csv_path.name.lower()
        if "_fall_" in name_lower:
            cls = "fall"
        elif "_adl_" in name_lower:
            cls = "adl"
        else:
            stats["skipped_label"] += 1
            continue

        wrist_id = None
        acc_t, acc_xyz = [], []
        gyro_t, gyro_xyz = [], []

        with csv_path.open("r", encoding="utf-8", errors="replace") as f:
            for line in f:
                s = line.strip()
                if not s:
                    continue
                if s.startswith("%"):
                    # Parse sensor table: %MAC; Sensor_ID; Position; Device Model
                    parts = [p.strip() for p in s.lstrip("%").split(";")]
                    if len(parts) >= 3 and parts[2].upper() == "WRIST":
                        try:
                            wrist_id = int(parts[1])
                        except ValueError:
                            pass
                    continue

                if wrist_id is None:
                    wrist_id = 3  # Default WRIST Sensor ID in UMAFall

                parts = s.split(";")
                if len(parts) < 7:
                    continue
                try:
                    sid = int(parts[6].strip())
                    if sid != wrist_id:
                        continue
                    stype = int(parts[5].strip())
                    if stype not in (0, 1):
                        continue
                    ts = float(parts[0].strip())
                    x = float(parts[2].strip())
                    y = float(parts[3].strip())
                    z = float(parts[4].strip())
                except ValueError:
                    continue

                if stype == 0:
                    acc_t.append(ts)
                    acc_xyz.append((x, y, z))
                else:
                    gyro_t.append(ts)
                    gyro_xyz.append((x, y, z))

        if len(acc_t) < 2 or len(gyro_t) < 2:
            stats["skipped_no_wrist"] += 1
            continue

        acc_t_u, acc_xyz_u = dedup_and_sort(acc_t, acc_xyz)
        gyro_t_u, gyro_xyz_u = dedup_and_sort(gyro_t, gyro_xyz)

        t_start = max(acc_t_u[0], gyro_t_u[0])
        t_end = min(acc_t_u[-1], gyro_t_u[-1])
        if t_end - t_start < (MIN_SAMPLES - 1) * STEP_MS:
            stats["skipped_short"] += 1
            continue

        t_grid = np.arange(t_start, t_end + 1e-6, STEP_MS)
        if len(t_grid) < MIN_SAMPLES:
            stats["skipped_short"] += 1
            continue

        acc_interp = np.column_stack(
            [np.interp(t_grid, acc_t_u, acc_xyz_u[:, i]) * G_TO_MS2 for i in range(3)]
        )
        gyro_interp = np.column_stack(
            [np.interp(t_grid, gyro_t_u, gyro_xyz_u[:, i]) * DEG_TO_RAD for i in range(3)]
        )

        # Clean stem
        stem = csv_path.stem.replace("UMAFall_", "")
        out_dir = out_fall if cls == "fall" else out_adl
        out_file = out_dir / f"{cls}.umafall_{stem}.csv"
        write_ei_csv(out_file, acc_interp, gyro_interp)

        n = len(t_grid)
        if cls == "fall":
            stats["fall_files"] += 1
            stats["fall_samples"] += n
        else:
            stats["adl_files"] += 1
            stats["adl_samples"] += n

        mags = np.linalg.norm(acc_interp, axis=1)
        stats["acc_mag_means"].append(float(np.mean(mags)))
        stats["acc_min"] = min(stats["acc_min"], float(np.min(acc_interp)))
        stats["acc_max"] = max(stats["acc_max"], float(np.max(acc_interp)))
        stats["gyro_min"] = min(stats["gyro_min"], float(np.min(gyro_interp)))
        stats["gyro_max"] = max(stats["gyro_max"], float(np.max(gyro_interp)))

    return stats


def process_upfall(out_fall: Path, out_adl: Path):
    stats = {
        "fall_files": 0,
        "adl_files": 0,
        "fall_samples": 0,
        "adl_samples": 0,
        "skipped_short": 0,
        "skipped_nan": 0,
        "skipped_activity": 0,
        "acc_mag_means": [],
        "acc_min": float("inf"),
        "acc_max": float("-inf"),
        "gyro_min": float("inf"),
        "gyro_max": float("-inf"),
    }

    groups = defaultdict(list)

    with UPFALL_CSV.open("r", encoding="utf-8", errors="replace", newline="") as f:
        reader = csv.reader(f)
        header0 = next(reader)
        header1 = next(reader)

        ts_idx = header0.index("TimeStamps")
        acc_idx = header0.index("WristAccelerometer")
        gyro_idx = header0.index("WristAngularVelocity")
        subj_idx = header0.index("Subject")
        act_idx = header0.index("Activity")
        trial_idx = header0.index("Trial")

        for row in reader:
            if len(row) <= max(ts_idx, acc_idx + 2, gyro_idx + 2, subj_idx, act_idx, trial_idx):
                continue
            try:
                subj = int(float(row[subj_idx]))
                act = int(float(row[act_idx]))
                trial = int(float(row[trial_idx]))
            except ValueError:
                continue

            ts_str = row[ts_idx].strip()
            if not ts_str:
                continue
            try:
                ax = float(row[acc_idx])
                ay = float(row[acc_idx + 1])
                az = float(row[acc_idx + 2])
                gx = float(row[gyro_idx])
                gy = float(row[gyro_idx + 1])
                gz = float(row[gyro_idx + 2])
                if any(math.isnan(v) for v in (ax, ay, az, gx, gy, gz)):
                    continue
                t_ms = datetime.fromisoformat(ts_str).timestamp() * 1000.0
            except ValueError:
                continue

            groups[(subj, act, trial)].append((t_ms, ax, ay, az, gx, gy, gz))

    for (subj, act, trial), rows in sorted(groups.items()):
        if 1 <= act <= 5:
            cls = "fall"
        elif 6 <= act <= 11:
            cls = "adl"
        else:
            stats["skipped_activity"] += 1
            continue

        if len(rows) < 2:
            stats["skipped_nan"] += 1
            continue

        arr = np.asarray(rows, dtype=np.float64)
        t_u, vals_u = dedup_and_sort(arr[:, 0], arr[:, 1:])

        t_start = t_u[0]
        t_end = t_u[-1]
        if t_end - t_start < (MIN_SAMPLES - 1) * STEP_MS:
            stats["skipped_short"] += 1
            continue

        t_grid = np.arange(t_start, t_end + 1e-6, STEP_MS)
        if len(t_grid) < MIN_SAMPLES:
            stats["skipped_short"] += 1
            continue

        acc_interp = np.column_stack(
            [np.interp(t_grid, t_u, vals_u[:, i]) * G_TO_MS2 for i in range(3)]
        )
        gyro_interp = np.column_stack(
            [np.interp(t_grid, t_u, vals_u[:, i + 3]) * DEG_TO_RAD for i in range(3)]
        )

        out_dir = out_fall if cls == "fall" else out_adl
        out_file = out_dir / f"{cls}.upfall_S{subj:02d}_A{act:02d}_T{trial:02d}.csv"
        write_ei_csv(out_file, acc_interp, gyro_interp)

        n = len(t_grid)
        if cls == "fall":
            stats["fall_files"] += 1
            stats["fall_samples"] += n
        else:
            stats["adl_files"] += 1
            stats["adl_samples"] += n

        mags = np.linalg.norm(acc_interp, axis=1)
        stats["acc_mag_means"].append(float(np.mean(mags)))
        stats["acc_min"] = min(stats["acc_min"], float(np.min(acc_interp)))
        stats["acc_max"] = max(stats["acc_max"], float(np.max(acc_interp)))
        stats["gyro_min"] = min(stats["gyro_min"], float(np.min(gyro_interp)))
        stats["gyro_max"] = max(stats["gyro_max"], float(np.max(gyro_interp)))

    return stats


def process_kaggle(out_fall: Path, out_adl: Path):
    stats = {
        "fall_files": 0,
        "adl_files": 0,
        "fall_samples": 0,
        "adl_samples": 0,
    }

    seqs = defaultdict(list)
    seq_labels = {}

    with KAGGLE_CSV.open("r", encoding="utf-8", errors="replace", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            sid = int(row["sequence_id"])
            step = int(row["timestep"])
            ax = float(row["accel_x"])
            ay = float(row["accel_y"])
            az = float(row["accel_z"])
            gx = float(row["gyro_x"])
            gy = float(row["gyro_y"])
            gz = float(row["gyro_z"])
            lbl = row["label"].strip()
            seqs[sid].append((step, ax, ay, az, gx, gy, gz))
            seq_labels[sid] = lbl

    for sid, rows in sorted(seqs.items()):
        rows.sort(key=lambda r: r[0])
        lbl = seq_labels[sid]
        cls = "fall" if lbl.lower().startswith("fall") else "adl"
        out_dir = out_fall if cls == "fall" else out_adl
        out_file = out_dir / f"{cls}.kaggle_seq{sid:04d}_{lbl}.csv"

        with out_file.open("w", newline="", encoding="utf-8") as f:
            f.write(HEADER)
            for step, ax, ay, az, gx, gy, gz in rows:
                f.write(
                    f"{step * 20},{ax:.6f},{ay:.6f},{az:.6f},"
                    f"{gx:.6f},{gy:.6f},{gz:.6f}\n"
                )

        if cls == "fall":
            stats["fall_files"] += 1
            stats["fall_samples"] += len(rows)
        else:
            stats["adl_files"] += 1
            stats["adl_samples"] += len(rows)

    return stats


def main():
    if OUT_DIR.exists():
        shutil.rmtree(OUT_DIR)

    out_fall = OUT_DIR / "fall"
    out_adl = OUT_DIR / "adl"
    out_kaggle_fall = OUT_DIR / "kaggle_synthetic_ref" / "fall"
    out_kaggle_adl = OUT_DIR / "kaggle_synthetic_ref" / "adl"

    for d in (out_fall, out_adl, out_kaggle_fall, out_kaggle_adl):
        d.mkdir(parents=True, exist_ok=True)

    print("Processing UMAFall (WRIST)...")
    uma = process_umafall(out_fall, out_adl)
    print(
        f"  UMAFall: fall={uma['fall_files']} files ({uma['fall_samples']} samples), "
        f"adl={uma['adl_files']} files ({uma['adl_samples']} samples), "
        f"skipped_no_wrist={uma['skipped_no_wrist']}, skipped_short={uma['skipped_short']}"
    )
    if uma["acc_mag_means"]:
        print(
            f"  UMAFall |acc| mean across files: {np.mean(uma['acc_mag_means']):.3f} m/s^2 "
            f"(min={np.min(uma['acc_mag_means']):.3f}, max={np.max(uma['acc_mag_means']):.3f})"
        )
        print(
            f"  UMAFall ranges: acc=[{uma['acc_min']:.2f}, {uma['acc_max']:.2f}] m/s^2, "
            f"gyro=[{uma['gyro_min']:.2f}, {uma['gyro_max']:.2f}] rad/s"
        )

    print("Processing UP-Fall (WRIST)...")
    upf = process_upfall(out_fall, out_adl)
    print(
        f"  UP-Fall: fall={upf['fall_files']} files ({upf['fall_samples']} samples), "
        f"adl={upf['adl_files']} files ({upf['adl_samples']} samples), "
        f"skipped_nan={upf['skipped_nan']}, skipped_short={upf['skipped_short']}"
    )
    if upf["acc_mag_means"]:
        print(
            f"  UP-Fall |acc| mean across files: {np.mean(upf['acc_mag_means']):.3f} m/s^2 "
            f"(min={np.min(upf['acc_mag_means']):.3f}, max={np.max(upf['acc_mag_means']):.3f})"
        )
        print(
            f"  UP-Fall ranges: acc=[{upf['acc_min']:.2f}, {upf['acc_max']:.2f}] m/s^2, "
            f"gyro=[{upf['gyro_min']:.2f}, {upf['gyro_max']:.2f}] rad/s"
        )

    print("Processing Kaggle fall_detection.csv (separate synthetic reference)...")
    kag = process_kaggle(out_kaggle_fall, out_kaggle_adl)
    print(
        f"  Kaggle ref: fall={kag['fall_files']} files ({kag['fall_samples']} samples), "
        f"adl={kag['adl_files']} files ({kag['adl_samples']} samples)"
    )

    total_real_fall = uma["fall_files"] + upf["fall_files"]
    total_real_adl = uma["adl_files"] + upf["adl_files"]
    total_real_fall_samples = uma["fall_samples"] + upf["fall_samples"]
    total_real_adl_samples = uma["adl_samples"] + upf["adl_samples"]
    print("\n=== SUMMARY (dataset_new/ real wrist) ===")
    print(f"  fall/: {total_real_fall} files, {total_real_fall_samples} samples ({total_real_fall_samples * 0.02:.1f}s)")
    print(f"  adl/:  {total_real_adl} files, {total_real_adl_samples} samples ({total_real_adl_samples * 0.02:.1f}s)")
    print(f"  TOTAL: {total_real_fall + total_real_adl} files, {total_real_fall_samples + total_real_adl_samples} samples")


if __name__ == "__main__":
    main()
