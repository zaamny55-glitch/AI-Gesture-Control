"""
Shared definitions for the gesture-recognition evaluation harness.

IMPORTANT (scientific integrity):
This module only defines *labels*, *schemas* and *file layout*.
It contains no experimental results and computes no metrics.

Label definitions are taken directly from the production V3 classifier
(gesture_v3/intent/classifier.py). The classifier emits exactly these
state strings:

    "IDLE", "MOVE", "CLICK_LEFT", "CLICK_RIGHT", "SCROLL", "FIST"

The class docstring of GestureClassifier also mentions HOVER / CLICK_PENDING /
CLICK / DRAG, but those strings are never returned by process(), so they are
NOT used as evaluation labels.
"""

import hashlib
import json
import os
import platform
import subprocess
import sys
from datetime import datetime, timezone

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
EVAL_ROOT = os.path.dirname(SCRIPTS_DIR)
PROJECT_ROOT = os.path.dirname(EVAL_ROOT)

DATA_DIR = os.path.join(EVAL_ROOT, "data")
RESULTS_DIR = os.path.join(EVAL_ROOT, "results")
CONFIGS_DIR = os.path.join(EVAL_ROOT, "configs")

# ---------------------------------------------------------------------------
# Label set - mirrors the production classifier output, nothing invented
# ---------------------------------------------------------------------------
# code -> production state string
LABELS = [
    {
        "code": 0,
        "state": "IDLE",
        "operator_label": "IDLE / NO-GESTURE",
        "source": "classifier default / hand not active (system.py default state)",
        "description": "No controlled gesture. Hand relaxed or out of frame.",
    },
    {
        "code": 1,
        "state": "MOVE",
        "operator_label": "MOVE / HOVER",
        "source": "classifier: open palm -> MOVE",
        "description": "Open palm, used by the system as cursor move/hover.",
    },
    {
        "code": 2,
        "state": "CLICK_LEFT",
        "operator_label": "LEFT CLICK",
        "source": "classifier: thumb+index pinch -> CLICK_LEFT",
        "description": "Pinch thumb and index fingertip together.",
    },
    {
        "code": 3,
        "state": "CLICK_RIGHT",
        "operator_label": "RIGHT CLICK",
        "source": "classifier: thumb+middle pinch -> CLICK_RIGHT",
        "description": "Pinch thumb and middle fingertip together.",
    },
    {
        "code": 4,
        "state": "SCROLL",
        "operator_label": "SCROLL",
        "source": "classifier: index+middle up, ring+pinky down -> SCROLL",
        "description": "Peace sign. System reports scroll direction from wrist motion.",
    },
    {
        "code": 5,
        "state": "FIST",
        "operator_label": "FIST (DRAG trigger)",
        "source": "classifier: all four fingers curled -> FIST",
        "description": (
            "There is no 'DRAG' state in the classifier. In production "
            "(gesture_v3/core/system.py:180-185) entering FIST sets "
            "drag_active=True, so FIST is the state that triggers drag. "
            "FIST is used as the ground-truth label so that true and "
            "predicted labels share one consistent label space."
        ),
    },
]

KEY_TO_STATE = {str(item["code"]): item["state"] for item in LABELS}
STATE_TO_CODE = {item["state"]: item["code"] for item in LABELS}
LABEL_STATES = [item["state"] for item in LABELS]

# States considered a "command" (used for false-activation accounting during IDLE)
COMMAND_STATES = ("MOVE", "CLICK_LEFT", "CLICK_RIGHT", "SCROLL", "FIST")
# Stricter subset: unintended clicks
CLICK_STATES = ("CLICK_LEFT", "CLICK_RIGHT")

IDLE_STATE = "IDLE"

# Trial phases written to CSV
PHASE_ARMED = "armed"          # before the schedule starts (not logged)
PHASE_PREPARE = "prepare"      # operator is getting ready, excluded from metrics
PHASE_RECORD = "record"        # labelled measurement window, used for metrics
PHASE_REST = "rest"            # inter-trial rest, excluded from metrics
PHASE_NONE = ""                # unlabelled / outside schedule

# ---------------------------------------------------------------------------
# CSV schema
# ---------------------------------------------------------------------------
CSV_COLUMNS = [
    "experiment_id",
    "wall_time_iso",
    "timestamp",
    "frame_index",
    "trial_index",
    "trial_phase",
    "trial_class",
    "label_source",
    "true_label",
    "true_label_code",
    "predicted_state",
    "confidence",
    "pinch_confidence",
    "pinch_dist_norm",
    "scroll_direction",
    "drag_active",
    "hand_detected",
    "num_hands_detected",
    "active_hand_label",
    "landmarks_detected",
    "landmark_count",
    "index_tip_x",
    "index_tip_y",
    "smoothed_x",
    "smoothed_y",
    "cursor_kx",
    "cursor_ky",
    "cursor_velocity_norm_per_s",
    "dt_ms",
    "fps",
    "paused",
]

# Columns that are intentionally left empty when the value cannot be obtained
# from the existing implementation (documented in evaluation/README.md).
CONDITIONAL_COLUMNS = [
    "pinch_dist_norm",
    "scroll_direction",
    "index_tip_x",
    "index_tip_y",
    "smoothed_x",
    "smoothed_y",
    "cursor_kx",
    "cursor_ky",
    "cursor_velocity_norm_per_s",
]

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def utc_now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def new_experiment_id(prefix="EXP"):
    """Unique, sortable, never reused run identifier."""
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    rand4 = os.urandom(2).hex()
    return "{0}_{1}_{2}".format(prefix, stamp, rand4)


def ensure_run_dir(experiment_id):
    """Create a fresh run directory. Refuses to reuse an existing one."""
    path = os.path.join(DATA_DIR, experiment_id)
    if os.path.exists(path):
        raise FileExistsError(
            "Run directory already exists: {0}. Refusing to overwrite a "
            "previous experimental run.".format(path)
        )
    os.makedirs(path)
    return path


def sha256_of(path):
    try:
        h = hashlib.sha256()
        with open(path, "rb") as handle:
            for chunk in iter(lambda: handle.read(65536), b""):
                h.update(chunk)
        return h.hexdigest()
    except OSError:
        return None


def source_fingerprints():
    """SHA-256 of the production modules the harness depends on.

    There is no version file and no git repository in this project, so the
    hashes are the reproducible stand-in for a software version.
    """
    rel_paths = [
        "gesture_v3/config.py",
        "gesture_v3/intent/classifier.py",
        "gesture_v3/perception/hand_manager.py",
        "gesture_v3/perception/tracker.py",
        "gesture_v3/perception/smoothing.py",
        "gesture_v3/core/system.py",
        "hand_landmarker.task",
    ]
    out = {}
    for rel in rel_paths:
        out[rel] = sha256_of(os.path.join(PROJECT_ROOT, rel))
    return out


def git_commit():
    """Return git commit hash, or None when the project is not a git repo."""
    try:
        proc = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
            timeout=10,
        )
        if proc.returncode == 0:
            return proc.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def load_gesture_config_snapshot():
    """Snapshot every tunable value of the production gesture config.

    Values are read from gesture_v3.config at runtime, never copied by hand.
    """
    from gesture_v3 import config as gconfig

    snapshot = {}
    for name in dir(gconfig):
        if name.startswith("_"):
            continue
        if not name.isupper():
            continue
        value = getattr(gconfig, name)
        if callable(value):
            continue
        if isinstance(value, (str, int, float, bool, list, tuple)) or value is None:
            snapshot[name] = list(value) if isinstance(value, tuple) else value
    return snapshot


def base_metadata(experiment_id, cli_args, protocol):
    """Metadata written for every run (before any frame is captured)."""
    gest_cfg = load_gesture_config_snapshot()
    one_euro = {
        key: gest_cfg.get(key)
        for key in (
            "ONE_EURO_MIN_CUTOFF",
            "ONE_EURO_BETA",
            "ONE_EURO_D_CUTOFF",
        )
    }
    return {
        "experiment_id": experiment_id,
        "status": "in_progress",
        "created_utc": utc_now_iso(),
        "completed_utc": None,
        "harness": {
            "name": "evaluation/run_gesture_evaluation.py",
            "schema_version": 1,
            "csv_columns": list(CSV_COLUMNS),
        },
        "software": {
            "app_version": None,  # project defines no version number
            "git_commit": git_commit(),
            "python_version": sys.version,
            "python_executable": sys.executable,
            "platform": platform.platform(),
            "machine": platform.machine(),
            "hostname": platform.node(),
            "opencv_version": _module_version("cv2"),
            "mediapipe_version": _module_version("mediapipe"),
            "numpy_version": _module_version("numpy"),
            "source_sha256": source_fingerprints(),
        },
        "camera": {
            "requested_index": cli_args.get("camera"),
            "requested_width": cli_args.get("width"),
            "requested_height": cli_args.get("height"),
            "requested_fps": cli_args.get("fps"),
            "reported_width": None,   # filled from cap.get() after open
            "reported_height": None,
            "reported_fps": None,
            "hardware_model": None,   # not readable from OpenCV
            "hardware_model_source": None,
            "operator_supplied_description": cli_args.get("camera_description"),
            "note": (
                "reported_* values are what the OpenCV driver reports back; "
                "they are not a verified hardware specification."
            ),
        },
        "protocol": protocol,
        "gesture_config": gest_cfg,
        "one_euro_config": one_euro,
        "detection_limits": {
            "max_num_hands": gest_cfg.get("MAX_DETECTED_HANDS"),
            "mediapipe_option_source": (
                "gesture_v3/perception/tracker.py (thresholds are hard-coded "
                "literals in that file; see source_sha256 to detect drift)"
            ),
        },
        "labels": LABELS,
        "operator": {
            "participant_id": cli_args.get("participant_id"),
            "operator_name": cli_args.get("operator"),
            "notes": cli_args.get("notes"),
            "manual_mode": bool(cli_args.get("manual")),
            "randomize_order": bool(cli_args.get("randomize")),
            "random_seed": cli_args.get("seed"),
        },
        "safety": {
            "safe_mode": True,
            "action_modules_imported": [],
            "statement": (
                "Evaluation imports only gesture_v3.perception.tracker, "
                "gesture_v3.perception.hand_manager and gesture_v3.config. "
                "No PyAutoGUI action is ever invoked by this harness."
            ),
        },
        "summary": None,
    }


def _module_version(name):
    try:
        module = __import__(name)
        return getattr(module, "__version__", None)
    except Exception:
        return None


def write_json(path, payload):
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, sort_keys=False)
        handle.write("\n")


def read_json(path):
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def assert_no_action_modules():
    """Safety guard: fail loudly if a production action module got imported.

    gesture_v3.config does import pyautogui (only to read pyautogui.size() for
    WINDOW_WIDTH/HEIGHT). That import is unavoidable without editing production
    code, so pyautogui is tolerated here - but the evaluator never calls it.
    """
    forbidden = (
        "gesture_v3.core.system",
        "gesture_v3.control.mouse_physics",
        "mouse_control",
        "hand_tracking",
        "gesture_recognition",
    )
    loaded = [name for name in forbidden if name in sys.modules]
    if loaded:
        raise RuntimeError(
            "Safety violation: action module(s) imported by the evaluator: "
            + ", ".join(loaded)
        )
