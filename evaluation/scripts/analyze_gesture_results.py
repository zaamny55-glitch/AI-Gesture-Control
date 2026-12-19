#!/usr/bin/env python3
"""
Analysis script for the Phase 1 gesture-recognition evaluation.

Reads a CSV produced by run_gesture_evaluation.py and computes:
  * confusion matrix
  * accuracy
  * per-class precision / recall / F1
  * macro and weighted averages
  * false activations observed during IDLE / no-gesture ground truth

It NEVER fabricates input: if a run contains no labelled frames it reports
that fact and computes nothing.

Usage:
    python analyze_gesture_results.py --input ../../data/<experiment_id>
    python analyze_gesture_results.py --input ../../data/<experiment_id>/frames.csv
    python analyze_gesture_results.py --data-dir ../../data
    python analyze_gesture_results.py --self-test
"""

import argparse
import csv
import os
import sys
from collections import Counter, OrderedDict

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
EVAL_ROOT = os.path.dirname(SCRIPTS_DIR)
PROJECT_ROOT = os.path.dirname(EVAL_ROOT)
for _p in (SCRIPTS_DIR, PROJECT_ROOT):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import eval_lib as lib  # noqa: E402

SELF_TEST_BANNER = (
    "!!! SELF-TEST - INTERNAL CODE CHECK ONLY - NOT EXPERIMENTAL DATA !!!"
)


def require_sklearn():
    try:
        import sklearn  # noqa: F401
    except ImportError:
        raise SystemExit(
            "scikit-learn is required for metric computation.\n"
            "Install it with:  pip install -r evaluation/requirements.txt"
        )
    from sklearn import metrics as skm
    return skm


# ---------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------

def resolve_csv_path(path):
    if os.path.isdir(path):
        candidate = os.path.join(path, "frames.csv")
        if os.path.exists(candidate):
            return candidate
        raise SystemExit("No frames.csv inside {0}".format(path))
    if os.path.exists(path):
        return path
    raise SystemExit("Input not found: {0}".format(path))


def load_rows(csv_path):
    with open(csv_path, "r", newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        missing = [c for c in ("true_label", "predicted_state")
                   if c not in (reader.fieldnames or [])]
        if missing:
            raise SystemExit(
                "CSV is missing required column(s): {0}".format(", ".join(missing))
            )
        return list(reader)


def _as_int(value, default=0):
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def _as_float(value, default=None):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def select_frames(rows, idle_state=lib.IDLE_STATE):
    """Keep only rows that are valid supervised samples.

    A row is used when it is not paused, falls in a 'record' phase, and has a
    non-empty ground-truth label. Everything else is counted and reported.
    """
    used = []
    excluded = Counter()
    for row in rows:
        if _as_int(row.get("paused"), 0):
            excluded["paused"] += 1
            continue
        if (row.get("trial_phase") or "") != lib.PHASE_RECORD:
            excluded["phase_not_record"] += 1
            continue
        if not (row.get("true_label") or "").strip():
            excluded["no_true_label"] += 1
            continue
        true_label = row["true_label"].strip()
        pred = (row.get("predicted_state") or "").strip()
        if true_label not in lib.LABEL_STATES:
            excluded["unknown_true_label"] += 1
            continue
        if not pred:
            excluded["missing_prediction"] += 1
            continue
        used.append((true_label, pred, row))
    return used, excluded


# ---------------------------------------------------------------------------
# Metrics
# ---------------------------------------------------------------------------

def compute_metrics(pairs, labels, idle_state, command_states, click_states):
    """Compute the full metric block. `pairs` = (true, pred, row)."""
    skm = require_sklearn()

    y_true = [p[0] for p in pairs]
    y_pred = [p[1] for p in pairs]

    cm = skm.confusion_matrix(y_true, y_pred, labels=labels)
    accuracy = float(skm.accuracy_score(y_true, y_pred))

    precision, recall, f1, support = skm.precision_recall_fscore_support(
        y_true, y_pred, labels=labels, zero_division=0
    )
    per_class = OrderedDict()
    for i, label in enumerate(labels):
        per_class[label] = {
            "precision": round(float(precision[i]), 6),
            "recall": round(float(recall[i]), 6),
            "f1": round(float(f1[i]), 6),
            "support": int(support[i]),
        }

    macro = skm.precision_recall_fscore_support(
        y_true, y_pred, average="macro", zero_division=0
    )
    weighted = skm.precision_recall_fscore_support(
        y_true, y_pred, average="weighted", zero_division=0
    )

    # ---- false activations during IDLE ground truth --------------------
    idle_rows = [row for true, _, row in pairs if true == idle_state]
    fa_command = Counter()
    for row in idle_rows:
        pred = row["predicted_state"].strip()
        if pred in command_states and pred != idle_state:
            fa_command[pred] += 1
    fa_command_total = sum(fa_command.values())
    fa_click_total = sum(v for k, v in fa_command.items() if k in click_states)

    durations = [
        _as_float(row.get("dt_ms")) for row in idle_rows
    ]
    durations = [d for d in durations if d is not None and d > 0]
    idle_seconds = sum(durations) / 1000.0 if durations else None
    fa_per_min = None
    if idle_seconds and idle_seconds > 0:
        fa_per_min = round(fa_command_total / idle_seconds * 60.0, 6)

    false_activations = {
        "idle_ground_truth_frames": len(idle_rows),
        "idle_frames_without_hand": sum(
            1 for row in idle_rows if _as_int(row.get("hand_detected")) == 0
        ),
        "false_activations_total": fa_command_total,
        "false_activations_by_predicted_state": dict(sorted(fa_command.items())),
        "false_click_activations_total": fa_click_total,
        "false_activation_rate_per_minute": fa_per_min,
        "idle_seconds_observed": round(idle_seconds, 3) if idle_seconds else None,
        "definition": (
            "A false activation is a frame whose ground truth is '{0}' but "
            "whose predicted_state is one of the command states {1}. A "
            "stricter sub-count restricts this to click states {2}."
        ).format(idle_state, list(command_states), list(click_states)),
    }

    return {
        "frames_used": len(y_true),
        "labels": list(labels),
        "confusion_matrix": cm.tolist(),
        "accuracy": round(accuracy, 6),
        "per_class": per_class,
        "averages": {
            "macro": {
                "precision": round(float(macro[0]), 6),
                "recall": round(float(macro[1]), 6),
                "f1": round(float(macro[2]), 6),
            },
            "weighted": {
                "precision": round(float(weighted[0]), 6),
                "recall": round(float(weighted[1]), 6),
                "f1": round(float(weighted[2]), 6),
            },
        },
        "false_activations": false_activations,
    }


def format_report(exp_id, metrics, excluded, extra):
    lines = []
    lines.append("=" * 78)
    lines.append("GESTURE RECOGNITION EVALUATION REPORT")
    lines.append("=" * 78)
    lines.append("experiment_id : {0}".format(exp_id))
    for key, value in extra.items():
        lines.append("{0:13}: {1}".format(key, value))
    lines.append("")
    lines.append("frames used   : {0}".format(metrics["frames_used"]))
    lines.append("frames excluded: {0}".format(
        ", ".join("{0}={1}".format(k, v) for k, v in sorted(excluded.items()))
        or "none"))
    lines.append("")
    lines.append("CONFUSION MATRIX (rows = ground truth, cols = predicted)")
    labels = metrics["labels"]
    width = max(10, max(len(l) for l in labels) + 2)
    lines.append(" " * width + "".join("{0:>{1}}".format(l, width) for l in labels))
    for i, true_label in enumerate(labels):
        row = metrics["confusion_matrix"][i]
        lines.append("{0:>{1}}".format(true_label, width) +
                     "".join("{0:>{1}}".format(v, width) for v in row))
    lines.append("")
    lines.append("PER-CLASS METRICS")
    lines.append("{0:>14} {1:>10} {2:>10} {3:>10} {4:>8}".format(
        "class", "precision", "recall", "f1", "support"))
    for label, m in metrics["per_class"].items():
        lines.append("{0:>14} {1:>10} {2:>10} {3:>10} {4:>8}".format(
            label, m["precision"], m["recall"], m["f1"], m["support"]))
    lines.append("")
    lines.append("accuracy          : {0}".format(metrics["accuracy"]))
    lines.append("macro avg         : p={0} r={1} f1={2}".format(
        metrics["averages"]["macro"]["precision"],
        metrics["averages"]["macro"]["recall"],
        metrics["averages"]["macro"]["f1"]))
    lines.append("weighted avg      : p={0} r={1} f1={2}".format(
        metrics["averages"]["weighted"]["precision"],
        metrics["averages"]["weighted"]["recall"],
        metrics["averages"]["weighted"]["f1"]))
    fa = metrics["false_activations"]
    lines.append("")
    lines.append("FALSE ACTIVATIONS DURING IDLE GROUND TRUTH")
    lines.append("  idle frames                : {0}".format(
        fa["idle_ground_truth_frames"]))
    lines.append("  idle frames without a hand : {0}".format(
        fa["idle_frames_without_hand"]))
    lines.append("  false activations (total)  : {0}".format(
        fa["false_activations_total"]))
    lines.append("  by predicted state         : {0}".format(
        fa["false_activations_by_predicted_state"]))
    lines.append("  false click activations    : {0}".format(
        fa["false_click_activations_total"]))
    lines.append("  idle seconds observed      : {0}".format(
        fa["idle_seconds_observed"]))
    lines.append("  false activations / minute : {0}".format(
        fa["false_activation_rate_per_minute"]))
    lines.append("=" * 78)
    return "\n".join(lines)


def write_outputs(out_dir, exp_id, metrics, excluded, extra, report_text):
    os.makedirs(out_dir, exist_ok=True)
    payload = {
        "experiment_id": exp_id,
        "generated_utc": lib.utc_now_iso(),
        "tool": "evaluation/scripts/analyze_gesture_results.py",
        "frames_excluded": dict(sorted(excluded.items())),
        "context": extra,
        "metrics": metrics,
        "disclaimer": (
            "These numbers are computed only from the CSV of the referenced "
            "experimental run. No value here is simulated or hard-coded."
        ),
    }
    lib.write_json(os.path.join(out_dir, "metrics.json"), payload)

    labels = metrics["labels"]
    cm_path = os.path.join(out_dir, "confusion_matrix.csv")
    with open(cm_path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["true\\predicted"] + labels)
        for i, label in enumerate(labels):
            writer.writerow([label] + metrics["confusion_matrix"][i])

    with open(os.path.join(out_dir, "report.txt"), "w",
              encoding="utf-8") as handle:
        handle.write(report_text + "\n")
    return out_dir


def context_from_run(csv_path):
    """Read sibling metadata.json (if present) for provenance only."""
    run_dir = os.path.dirname(os.path.abspath(csv_path))
    meta_path = os.path.join(run_dir, "metadata.json")
    extra = OrderedDict()
    if not os.path.exists(meta_path):
        extra["metadata"] = "not found"
        return extra, None
    meta = lib.read_json(meta_path)
    extra["status"] = meta.get("status")
    extra["created"] = meta.get("created_utc")
    extra["protocol"] = (meta.get("protocol") or {}).get("protocol_name")
    extra["repetitions"] = (meta.get("schedule") or {}).get("repetitions")
    extra["mode"] = (meta.get("schedule") or {}).get("mode")
    extra["participant"] = (meta.get("operator") or {}).get("participant_id")
    extra["git_commit"] = (meta.get("software") or {}).get("git_commit")
    extra["python"] = (
        (meta.get("software") or {}).get("python_version") or ""
    ).split()[0] or None
    extra["csv_sha256"] = (meta.get("summary") or {}).get("csv_sha256")
    return extra, meta


def analyze_csv(csv_path, out_root):
    rows = load_rows(csv_path)
    pairs, excluded = select_frames(rows)
    extra, _meta = context_from_run(csv_path)

    if not pairs:
        exp_id = os.path.basename(os.path.dirname(os.path.abspath(csv_path)))
        print("NO USABLE FRAMES in {0}".format(csv_path))
        print("  total rows        : {0}".format(len(rows)))
        print("  excluded          : {0}".format(dict(sorted(excluded.items()))))
        print("  metrics computed  : NONE")
        return 1

    exp_id = rows[0].get("experiment_id") or os.path.basename(
        os.path.dirname(os.path.abspath(csv_path))
    )
    metrics = compute_metrics(
        pairs,
        lib.LABEL_STATES,
        lib.IDLE_STATE,
        lib.COMMAND_STATES,
        lib.CLICK_STATES,
    )
    report = format_report(exp_id, metrics, excluded, extra)
    out_dir = os.path.join(out_root, exp_id)
    write_outputs(out_dir, exp_id, metrics, excluded, extra, report)
    print(report)
    print("\nWritten to {0}".format(out_dir))
    return 0


def find_runs(data_dir):
    runs = []
    if not os.path.isdir(data_dir):
        return runs
    for name in sorted(os.listdir(data_dir)):
        csv_path = os.path.join(data_dir, name, "frames.csv")
        if os.path.exists(csv_path):
            runs.append(csv_path)
    return runs


def self_test():
    """Verify the metric code path on an internal fixture.

    Nothing is written to disk. The printed numbers describe this fixture
    only and must never be quoted as experimental results.
    """
    require_sklearn()
    fixture_pairs = [
        ("IDLE", "IDLE"), ("IDLE", "IDLE"), ("IDLE", "MOVE"),
        ("MOVE", "MOVE"), ("MOVE", "IDLE"), ("MOVE", "MOVE"),
        ("CLICK_LEFT", "CLICK_LEFT"), ("CLICK_LEFT", "CLICK_RIGHT"),
        ("CLICK_RIGHT", "CLICK_RIGHT"), ("SCROLL", "SCROLL"),
        ("FIST", "FIST"), ("FIST", "IDLE"),
    ]
    fixture = [
        (true, pred, {"predicted_state": pred, "hand_detected": "1",
                      "dt_ms": "16.6"})
        for true, pred in fixture_pairs
    ]
    metrics = compute_metrics(
        fixture, lib.LABEL_STATES, lib.IDLE_STATE,
        lib.COMMAND_STATES, lib.CLICK_STATES,
    )
    print(SELF_TEST_BANNER)
    print("fixture rows            : {0}".format(len(fixture)))
    print("accuracy computed       : {0}".format(metrics["accuracy"]))
    print("confusion matrix shape  : {0}x{1}".format(
        len(metrics["confusion_matrix"]),
        len(metrics["confusion_matrix"][0])))
    print("per-class keys          : {0}".format(list(metrics["per_class"])))
    print("macro f1 computed       : {0}".format(
        metrics["averages"]["macro"]["f1"]))
    print("false activations (idle): {0}".format(
        metrics["false_activations"]["false_activations_total"]))
    print("files written           : none")
    print(SELF_TEST_BANNER)
    return 0


def parse_args(argv=None):
    p = argparse.ArgumentParser(
        description="Compute gesture-evaluation metrics from a real CSV run."
    )
    p.add_argument("--input", default=None,
                   help="Path to a run directory or to a frames.csv file.")
    p.add_argument("--data-dir", default=os.path.join(lib.DATA_DIR),
                   help="Analyse every run found under this directory.")
    p.add_argument("--out-root", default=os.path.join(lib.RESULTS_DIR),
                   help="Where results/<experiment_id> is created.")
    p.add_argument("--all", action="store_true",
                   help="Analyse every run under --data-dir.")
    p.add_argument("--self-test", action="store_true",
                   help="Check the metric code on an internal fixture; "
                        "writes no files.")
    return p.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    if args.self_test:
        return self_test()

    if args.input:
        return analyze_csv(resolve_csv_path(args.input), args.out_root)

    runs = find_runs(args.data_dir)
    if not runs:
        print("No runs found under {0}".format(args.data_dir))
        print("Collect data first with run_gesture_evaluation.py.")
        print("Metrics computed: NONE")
        return 1
    if len(runs) > 1 and not args.all:
        print("Found {0} runs under {1}:".format(len(runs), args.data_dir))
        for r in runs:
            print("  {0}".format(r))
        print("Pass --input <run> for one run, or --all to analyse every run.")
        return 1
    worst = 0
    for r in runs:
        worst = max(worst, analyze_csv(r, args.out_root))
    return worst


if __name__ == "__main__":
    sys.exit(main())
