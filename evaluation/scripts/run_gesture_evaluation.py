#!/usr/bin/env python3
"""
Phase 1 gesture-recognition evaluation runner.

Collects REAL webcam frames through the EXISTING V3 perception + intent
pipeline and writes per-frame ground-truth / prediction rows to CSV.

Design rules:
  * The production pipeline is imported, never re-implemented:
        gesture_v3.perception.tracker.HandTracker        (MediaPipe wrapper)
        gesture_v3.perception.hand_manager.HandManager   (two-hand + classifier)
  * No production file is modified.
  * No PyAutoGUI action is ever performed: the evaluator never imports
    gesture_v3.core.system (the event/action loop) or mouse_physics.
  * No value is fabricated. Fields that cannot be obtained from the existing
    implementation are left empty in the CSV.

Usage:
    python run_gesture_evaluation.py --repetitions 20
    python run_gesture_evaluation.py --manual
    python run_gesture_evaluation.py --dry-run --repetitions 3
    python run_gesture_evaluation.py --startup-test
"""

import argparse
import csv
import os
import sys
import time

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
EVAL_ROOT = os.path.dirname(SCRIPTS_DIR)
PROJECT_ROOT = os.path.dirname(EVAL_ROOT)
for _p in (SCRIPTS_DIR, PROJECT_ROOT):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import eval_lib as lib  # noqa: E402


# ---------------------------------------------------------------------------
# Protocol / schedule
# ---------------------------------------------------------------------------

def load_protocol(path):
    protocol = lib.read_json(path)
    unknown = [c for c in protocol["class_order"] if c not in lib.LABEL_STATES]
    if unknown:
        raise ValueError(
            "Protocol class(es) not produced by the production classifier: "
            + ", ".join(unknown)
            + " | allowed: " + ", ".join(lib.LABEL_STATES)
        )
    timing = protocol["timing_seconds"]
    for key in ("prepare", "record", "rest"):
        if float(timing[key]) < 0:
            raise ValueError("timing_seconds.{0} must be >= 0".format(key))
    return protocol


def build_schedule(protocol, repetitions, randomize, seed,
                   prepare_s=None, record_s=None, rest_s=None):
    """Expand the protocol into an explicit, reproducible trial list."""
    import random

    timing = dict(protocol["timing_seconds"])
    if prepare_s is not None:
        timing["prepare"] = prepare_s
    if record_s is not None:
        timing["record"] = record_s
    if rest_s is not None:
        timing["rest"] = rest_s

    classes = list(protocol["class_order"])
    rng = random.Random(seed) if randomize else None

    trials = []
    index = 0
    for rep in range(1, repetitions + 1):
        order = list(classes)
        if rng is not None:
            rng.shuffle(order)
        for cls in order:
            trials.append(
                {
                    "index": index,
                    "repetition": rep,
                    "class": cls,
                    "prepare": float(timing["prepare"]),
                    "record": float(timing["record"]),
                    "rest": float(timing["rest"]),
                }
            )
            index += 1
    return trials, timing


class Schedule:
    """Time-driven prepare -> record -> rest state machine over the trials."""

    ORDER = (lib.PHASE_PREPARE, lib.PHASE_RECORD, lib.PHASE_REST)

    def __init__(self, trials):
        self.trials = trials
        self.trial_pos = 0
        self.phase_pos = 0
        self.phase_elapsed = 0.0
        self.finished = len(trials) == 0

    @property
    def current(self):
        if self.finished:
            return None
        return self.trials[self.trial_pos]

    @property
    def phase(self):
        if self.finished:
            return lib.PHASE_NONE
        return self.ORDER[self.phase_pos]

    @property
    def phase_duration(self):
        trial = self.current
        if trial is None:
            return 0.0
        return float(trial[self.phase])

    def tick(self, dt):
        """Advance the schedule by dt seconds of un-paused wall time."""
        if self.finished:
            return
        self.phase_elapsed += dt
        guard = 0
        while not self.finished and self.phase_elapsed >= self.phase_duration:
            self.phase_elapsed -= self.phase_duration
            self._advance()
            guard += 1
            if guard > 10000:  # zero-length phases: never spin forever
                break

    def _advance(self):
        if self.phase_pos < len(self.ORDER) - 1:
            self.phase_pos += 1
            return
        self.phase_pos = 0
        self.trial_pos += 1
        if self.trial_pos >= len(self.trials):
            self.finished = True
            self.phase_elapsed = 0.0

    def skip_phase(self):
        """Jump straight to the end of the current phase (operator key 'N')."""
        if self.finished:
            return
        self.phase_elapsed = self.phase_duration

    @property
    def remaining_in_phase(self):
        return max(0.0, self.phase_duration - self.phase_elapsed)

    @property
    def trial_number(self):
        return self.trial_pos + 1 if not self.finished else len(self.trials)

    @property
    def total_trials(self):
        return len(self.trials)


# ---------------------------------------------------------------------------
# Input
# ---------------------------------------------------------------------------

class KeyReader:
    """Non-blocking keyboard.

    On Windows msvcrt is used so keys are captured even when the OpenCV
    preview window does not have focus; cv2.waitKey is still called every
    frame to keep the GUI responsive.
    """

    def __init__(self):
        self._msvcrt = None
        try:
            import msvcrt
            self._msvcrt = msvcrt
        except ImportError:
            self._msvcrt = None

    def read(self, cv2):
        key = cv2.waitKey(1)
        if key is not None and key >= 0:
            code = key & 0xFF
            if code == 27:
                return "ESC"
            if code in (8, 127):
                return "BACKSPACE"
            if 32 <= code < 127:
                return chr(code)
        if self._msvcrt is not None and self._msvcrt.kbhit():
            ch = self._msvcrt.getwch()
            if ch in ("\x00", "\xe0"):          # extended key prefix
                if self._msvcrt.kbhit():
                    self._msvcrt.getwch()
                return None
            if ch == "\x1b":
                return "ESC"
            if ch == "\r":
                return "ENTER"
            if ch == " ":
                return "SPACE"
            return ch
        return None


# ---------------------------------------------------------------------------
# Per-frame collection
# ---------------------------------------------------------------------------

class FrameCollector:
    """Builds one CSV row per frame from live production-pipeline state.

    The state assembly below mirrors gesture_v3/core/system.py lines 117-147
    and 180-185 (default state when no active hand; drag flag driven by FIST).
    It is deliberately kept in one small class and commented so it can be
    re-synchronised if the production loop changes.
    """

    def __init__(self, hand_manager, experiment_id):
        self.hand_manager = hand_manager
        self.experiment_id = experiment_id
        self.prev_state = "IDLE"     # mirrors SystemController.prev_state
        self.drag_active = False     # mirrors SystemController.drag_active
        self.prev_time = None
        self.prev_smoothed = None
        self.frame_index = 0

    def collect(self, detection_result, now):
        dt_ms = ""
        fps = ""
        velocity = ""
        if self.prev_time is not None:
            delta = (now - self.prev_time) * 1000.0
            if delta > 0:
                dt_ms = round(delta, 3)
                fps = round(1000.0 / delta, 3)
        self.prev_time = now

        hand_state = self.hand_manager.update(detection_result, now)
        active = self.hand_manager.get_active_hand()

        # --- defaults identical to system.py when there is no active hand ---
        state = "IDLE"
        confidence = 0.0
        landmarks = None
        cursor_kx, cursor_ky = 0.5, 0.5
        pinch_confidence = ""
        pinch_dist = ""
        scroll_dir = ""
        index_x = index_y = smooth_x = smooth_y = ""

        if active is not None:
            landmarks = active.landmarks
            cursor_kx, cursor_ky = self.hand_manager.get_active_cursor_kxy()
            state = active.gesture
            confidence = active.gesture_confidence
            meta = active.gesture_meta or {}
            pinch_dist = meta.get("pinch_dist", "")
            scroll_dir = meta.get("scroll_direction", "")
            pinch_confidence = active.classifier.pinch_confidence
            if landmarks:
                index_x = round(active.index_tip_x, 6)
                index_y = round(active.index_tip_y, 6)
                smooth_x = round(active.smoothed_x, 6)
                smooth_y = round(active.smoothed_y, 6)
            # production consumes the delta every frame; do the same so the
            # hand state evolves exactly as it does in the real application
            delta_x, delta_y = active.get_delta()
            active.store_prev_position()

        # --- drag flag: mirrors system.py:180-185 ---
        if self.prev_state != "FIST" and state == "FIST":
            self.drag_active = True
        elif self.prev_state == "FIST" and state != "FIST":
            self.drag_active = False
        self.prev_state = state

        # --- cursor velocity: derived from consecutive smoothed positions ---
        if isinstance(smooth_x, float) and self.prev_smoothed is not None:
            if dt_ms:
                px, py = self.prev_smoothed
                seconds = float(dt_ms) / 1000.0
                if seconds > 0:
                    velocity = round(
                        ((smooth_x - px) ** 2 + (smooth_y - py) ** 2) ** 0.5
                        / seconds,
                        6,
                    )
        if isinstance(smooth_x, float):
            self.prev_smoothed = (smooth_x, smooth_y)

        num_hands = len(detection_result.hand_landmarks)
        row = {
            "experiment_id": self.experiment_id,
            "wall_time_iso": lib.utc_now_iso(),
            "timestamp": round(now, 6),
            "frame_index": self.frame_index,
            "predicted_state": state,
            "confidence": confidence,
            "pinch_confidence": pinch_confidence,
            "pinch_dist_norm": pinch_dist,
            "scroll_direction": scroll_dir,
            "drag_active": int(self.drag_active),
            "hand_detected": int(num_hands > 0),
            "num_hands_detected": num_hands,
            "active_hand_label": hand_state.get("active_label", "NONE"),
            "landmarks_detected": int(landmarks is not None),
            "landmark_count": len(landmarks) if landmarks else 0,
            "index_tip_x": index_x,
            "index_tip_y": index_y,
            "smoothed_x": smooth_x,
            "smoothed_y": smooth_y,
            "cursor_kx": round(cursor_kx, 6),
            "cursor_ky": round(cursor_ky, 6),
            "cursor_velocity_norm_per_s": velocity,
            "dt_ms": dt_ms,
            "fps": fps,
        }
        self.frame_index += 1
        return row


# ---------------------------------------------------------------------------
# Overlay
# ---------------------------------------------------------------------------

def draw_overlay(cv2, img, info):
    lines = [
        "EVALUATION - SAFE MODE (no mouse/keyboard actions are sent)",
        "experiment: {0}".format(info["experiment_id"]),
        "frame: {0}   fps: {1}".format(info["frame_index"], info["fps"]),
        "",
        "TRUE  : {0}{1}".format(
            info["true_label"] or "(unlabelled)",
            "   [MANUAL]" if info["manual"] else "",
        ),
        "PRED  : {0}   conf={1}".format(info["predicted"], info["confidence"]),
        "hand  : {0}  hands={1}  landmarks={2}".format(
            info["active"], info["num_hands"], info["landmarks"]
        ),
        "",
    ]
    if info["state"] == "ARMED":
        lines += [
            "PRESS SPACE TO START THE SCHEDULE",
            "",
            "keys: 0=IDLE 1=MOVE 2=LEFT 3=RIGHT 4=SCROLL 5=FIST",
            "      SPACE=pause/resume   G=guided label   N=skip phase   Q=quit",
        ]
    elif info["state"] == "RUNNING":
        lines += [
            "trial {0}/{1}  rep {2}  class {3}".format(
                info["trial_no"], info["total"], info["rep"], info["trial_class"]
            ),
            "phase: {0}  {1:.1f}s left  {2}".format(
                info["phase"], info["remaining"], info["paused_str"]
            ),
        ]
    else:
        lines.append(info["state"])

    y = 22
    for line in lines:
        cv2.putText(img, line, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                    (0, 255, 255) if line.startswith(("TRUE", "PRESS")) else (230, 230, 230),
                    1, cv2.LINE_AA)
        y += 20
    return img


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------

def parse_args(argv=None):
    p = argparse.ArgumentParser(
        description="Collect real labelled gesture frames from the existing V3 pipeline."
    )
    p.add_argument("--repetitions", type=int, default=None,
                   help="N repetitions of every class in the protocol (required "
                        "for a real run; N is a protocol parameter, not a result).")
    p.add_argument("--protocol", default=os.path.join(lib.CONFIGS_DIR,
                                                      "default_protocol.json"))
    p.add_argument("--experiment-id", default=None,
                   help="Override the generated unique run id.")
    p.add_argument("--camera", type=int, default=0)
    p.add_argument("--width", type=int, default=640)
    p.add_argument("--height", type=int, default=480)
    p.add_argument("--fps", type=int, default=30)
    p.add_argument("--camera-description", default=None,
                   help="Operator-supplied camera description (the only place a "
                        "hardware model may be claimed).")
    p.add_argument("--participant-id", default=None)
    p.add_argument("--operator", default=None)
    p.add_argument("--notes", default=None)
    p.add_argument("--manual", action="store_true",
                   help="No schedule; operator sets the label with keys 0-5.")
    p.add_argument("--randomize", action="store_true",
                   help="Shuffle class order per repetition (seeded).")
    p.add_argument("--seed", type=int, default=None)
    p.add_argument("--prepare-s", type=float, default=None)
    p.add_argument("--record-s", type=float, default=None)
    p.add_argument("--rest-s", type=float, default=None)
    p.add_argument("--dry-run", action="store_true",
                   help="Print the schedule and metadata; write nothing.")
    p.add_argument("--startup-test", action="store_true",
                   help="Open the camera, run a few frames through the real "
                        "pipeline, print diagnostics, write nothing.")
    p.add_argument("--startup-frames", type=int, default=10)
    return p.parse_args(argv)


def cli_args_dict(args):
    return {k: v for k, v in vars(args).items()}


def make_protocol(args):
    protocol = load_protocol(args.protocol)
    protocol = dict(protocol)
    timing = dict(protocol["timing_seconds"])
    if args.prepare_s is not None:
        timing["prepare"] = args.prepare_s
    if args.record_s is not None:
        timing["record"] = args.record_s
    if args.rest_s is not None:
        timing["rest"] = args.rest_s
    protocol["timing_seconds"] = timing
    protocol["timing_overridden_from_cli"] = any(
        v is not None for v in (args.prepare_s, args.record_s, args.rest_s)
    )
    return protocol


def validate(args, protocol):
    if args.manual or args.startup_test:
        return
    if args.repetitions is None:
        raise SystemExit(
            "error: --repetitions N is required (or pass --manual / --startup-test). "
            "N is chosen by the experimenter and recorded in metadata.json."
        )
    if args.repetitions < 1:
        raise SystemExit("error: --repetitions must be >= 1")


def open_camera(args):
    import cv2

    cap = cv2.VideoCapture(args.camera)
    if not cap.isOpened():
        raise SystemExit(
            "error: could not open camera index {0}".format(args.camera)
        )
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, args.width)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, args.height)
    cap.set(cv2.CAP_PROP_FPS, args.fps)
    try:
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    except Exception:
        pass
    return cap


def camera_reported(cap):
    import cv2

    def _get(prop):
        try:
            value = cap.get(prop)
            return int(value) if value else None
        except Exception:
            return None

    return {
        "reported_width": _get(cv2.CAP_PROP_FRAME_WIDTH),
        "reported_height": _get(cv2.CAP_PROP_FRAME_HEIGHT),
        "reported_fps": _get(cv2.CAP_PROP_FPS),
    }


def make_pipeline(args):
    """Import ONLY the read-only parts of the production system."""
    lib.assert_no_action_modules()
    from gesture_v3.perception.tracker import HandTracker
    from gesture_v3.perception.hand_manager import HandManager

    model_path = os.path.join(PROJECT_ROOT, "hand_landmarker.task")
    tracker = HandTracker(model_path=model_path)
    manager = HandManager()
    lib.assert_no_action_modules()
    return tracker, manager


def startup_test(args):
    """Minimal start-up verification: no files are written."""
    import cv2
    import numpy as np

    tracker, manager = make_pipeline(args)
    cap = open_camera(args)
    reported = camera_reported(cap)
    read_ok = 0
    read_fail = 0
    frames_with_hand = 0
    states = {}
    active_label = "NONE"
    start = time.time()
    for _ in range(max(1, args.startup_frames)):
        ok, img = cap.read()
        if not ok:
            read_fail += 1
            continue
        read_ok += 1
        img = cv2.resize(img, (args.width, args.height))
        rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        det = tracker.process(rgb, (time.time() - start) * 1000.0)
        state = manager.update(det, time.time())
        if det.hand_landmarks:
            frames_with_hand += 1
        active = manager.get_active_hand()
        name = active.gesture if active is not None else "IDLE"
        states[name] = states.get(name, 0) + 1
        active_label = state.get("active_label")
    cap.release()
    cv2.destroyAllWindows()
    lib.assert_no_action_modules()

    print("STARTUP TEST (nothing written to disk)")
    print("  camera opened            : yes (index {0})".format(args.camera))
    print("  camera reported WxH@FPS  : {0}x{1} @{2}".format(
        reported["reported_width"], reported["reported_height"],
        reported["reported_fps"]))
    print("  frames read / failed     : {0} / {1}".format(read_ok, read_fail))
    print("  frames with a hand       : {0}".format(frames_with_hand))
    print("  final active label       : {0}".format(active_label))
    print("  predicted states seen    : {0}".format(states))
    print("  action modules imported  : none")
    return 0 if read_ok > 0 else 2


def dry_run(args, protocol, experiment_id):
    trials, timing = build_schedule(
        protocol,
        args.repetitions or 1,
        args.randomize,
        args.seed if args.seed is not None else 0,
        args.prepare_s, args.record_s, args.rest_s,
    )
    print("DRY RUN - no files will be created")
    print("  would-be experiment id   : {0}".format(experiment_id))
    print("  protocol                 : {0}".format(protocol["protocol_name"]))
    print("  repetitions              : {0}".format(args.repetitions))
    print("  timing (s)               : {0}".format(timing))
    print("  trials                   : {0}".format(len(trials)))
    print("")
    print("  {0:>4} {1:>4} {2:>14} {3:>8} {4:>7} {5:>6}".format(
        "idx", "rep", "class", "prepare", "record", "rest"))
    for t in trials:
        print("  {0:>4} {1:>4} {2:>14} {3:>8} {4:>7} {5:>6}".format(
            t["index"], t["repetition"], t["class"],
            t["prepare"], t["record"], t["rest"]))
    print("")
    print("  schedule total (s): {0:.1f}".format(
        sum(t["prepare"] + t["record"] + t["rest"] for t in trials)))
    return 0


def run(args):
    import cv2

    protocol = make_protocol(args)
    validate(args, protocol)

    experiment_id = args.experiment_id or lib.new_experiment_id()
    lib.assert_no_action_modules()

    if args.dry_run:
        return dry_run(args, protocol, experiment_id)
    if args.startup_test:
        return startup_test(args)

    # ---- schedule -----------------------------------------------------
    if args.manual:
        trials = []
        timing = dict(protocol["timing_seconds"])
    else:
        trials, timing = build_schedule(
            protocol, args.repetitions, args.randomize,
            args.seed if args.seed is not None else 0,
            args.prepare_s, args.record_s, args.rest_s,
        )
    schedule = Schedule(trials)

    # ---- run directory (never reused) ---------------------------------
    run_dir = lib.ensure_run_dir(experiment_id)
    csv_path = os.path.join(run_dir, "frames.csv")
    meta_path = os.path.join(run_dir, "metadata.json")

    meta = lib.base_metadata(experiment_id, cli_args_dict(args), protocol)
    meta["schedule"] = {
        "mode": "manual" if args.manual else "guided",
        "repetitions": args.repetitions,
        "timing_seconds": timing,
        "trial_count": len(trials),
        "trials": trials,
    }
    lib.write_json(meta_path, meta)

    # ---- pipeline + camera -------------------------------------------
    tracker, manager = make_pipeline(args)
    cap = open_camera(args)
    meta["camera"].update(camera_reported(cap))
    lib.write_json(meta_path, meta)

    collector = FrameCollector(manager, experiment_id)
    keys = KeyReader()

    state = "ARMED"
    paused = False
    manual_override = None      # state string set by keys 0-5
    manual_segment = 0
    rows_written = 0
    frames_read = 0
    failed_reads = 0
    hands_seen = []
    paused_total = 0.0
    pause_started = None
    last_tick = time.time()
    start_ts = time.time()
    status = "completed"

    print("SAFE EVALUATION MODE")
    print("  run directory : {0}".format(run_dir))
    print("  no PyAutoGUI action will be performed.")
    print("  keys: SPACE start/pause | 0-5 label | G guided | N skip | Q quit")

    handle = open(csv_path, "w", newline="", encoding="utf-8")
    writer = csv.DictWriter(handle, fieldnames=lib.CSV_COLUMNS,
                            extrasaction="ignore")
    writer.writeheader()
    handle.flush()

    try:
        while True:
            now = time.time()
            loop_dt = now - last_tick
            last_tick = now

            ok, img = cap.read()
            if not ok:
                failed_reads += 1
                if keys.read(cv2) in ("Q", "ESC"):
                    break
                continue
            frames_read += 1

            img = cv2.resize(img, (args.width, args.height))
            rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
            detection = tracker.process(rgb, (now - start_ts) * 1000.0)

            row = collector.collect(detection, now)
            hands_seen.append(row["num_hands_detected"])

            # ---- schedule / labelling --------------------------------
            if state == "RUNNING" and not paused and not args.manual:
                schedule.tick(loop_dt)

            if args.manual:
                if manual_override is None:
                    trial_index, phase, trial_class, source = "", "", "", "none"
                    true_label, true_code = "", -1
                else:
                    trial_index = manual_segment
                    phase = lib.PHASE_RECORD
                    trial_class = manual_override
                    source = "manual"
                    true_label = manual_override
                    true_code = lib.STATE_TO_CODE[manual_override]
            else:
                trial = schedule.current
                if state != "RUNNING" or trial is None:
                    trial_index, phase, trial_class = "", lib.PHASE_NONE, ""
                else:
                    trial_index = trial["index"]
                    phase = schedule.phase
                    trial_class = trial["class"]
                source = "guided" if phase == lib.PHASE_RECORD else "none"
                true_label = trial_class if phase == lib.PHASE_RECORD else ""
                true_code = lib.STATE_TO_CODE.get(true_label, -1)
                if manual_override is not None:
                    true_label = manual_override
                    true_code = lib.STATE_TO_CODE[manual_override]
                    trial_class = manual_override
                    source = "manual"

            row.update(
                trial_index=trial_index,
                trial_phase=phase,
                trial_class=trial_class,
                label_source=source,
                true_label=true_label,
                true_label_code=true_code,
                paused=int(paused),
            )
            writer.writerow({k: row.get(k, "") for k in lib.CSV_COLUMNS})
            rows_written += 1
            if rows_written % 100 == 0:
                handle.flush()

            # ---- keys -------------------------------------------------
            key = keys.read(cv2)
            if key in ("Q", "ESC"):
                break
            if key == "SPACE":
                if state == "ARMED":
                    state = "RUNNING"
                    last_tick = time.time()
                else:
                    paused = not paused
                    if paused:
                        pause_started = time.time()
                    else:
                        if pause_started:
                            paused_total += time.time() - pause_started
                        pause_started = None
                        last_tick = time.time()
            elif key in lib.KEY_TO_STATE:
                manual_override = lib.KEY_TO_STATE[key]
                manual_segment += 1
            elif key in ("G", "g"):
                manual_override = None
            elif key in ("N", "n"):
                if state == "RUNNING":
                    schedule.skip_phase()
            elif key in ("P", "p"):
                if state == "RUNNING":
                    paused = not paused
                    last_tick = time.time()

            if args.manual and state == "ARMED" and manual_override is not None:
                state = "RUNNING"

            if not args.manual and state == "RUNNING" and schedule.finished:
                break

            # ---- preview ---------------------------------------------
            if args.manual:
                disp_trial_no = manual_segment
                disp_total = "manual"
                disp_rep = "-"
                disp_class = manual_override or "-"
                disp_phase = lib.PHASE_RECORD if manual_override else lib.PHASE_NONE
                disp_remaining = 0.0
            else:
                disp_trial_no = schedule.trial_number
                disp_total = schedule.total_trials
                disp_rep = schedule.current["repetition"] if schedule.current else "-"
                disp_class = schedule.current["class"] if schedule.current else "-"
                disp_phase = schedule.phase
                disp_remaining = schedule.remaining_in_phase

            info = {
                "experiment_id": experiment_id,
                "state": state,
                "frame_index": collector.frame_index - 1,
                "fps": row["fps"],
                "true_label": true_label,
                "manual": manual_override is not None,
                "predicted": row["predicted_state"],
                "confidence": row["confidence"],
                "active": row["active_hand_label"],
                "num_hands": row["num_hands_detected"],
                "landmarks": row["landmark_count"],
                "trial_no": disp_trial_no,
                "total": disp_total,
                "rep": disp_rep,
                "trial_class": disp_class,
                "phase": disp_phase,
                "remaining": disp_remaining,
                "paused_str": "[PAUSED]" if paused else "",
            }
            draw_overlay(cv2, img, info)
            cv2.imshow("EVALUATION", img)

    except KeyboardInterrupt:
        status = "aborted_by_operator"
        print("\nInterrupted - saving collected frames.")
    finally:
        handle.flush()
        handle.close()
        cap.release()
        cv2.destroyAllWindows()

        meta["status"] = status
        meta["completed_utc"] = lib.utc_now_iso()
        meta["summary"] = {
            "rows_written": rows_written,
            "frames_read": frames_read,
            "failed_frame_reads": failed_reads,
            "paused_seconds": round(paused_total, 3),
            "trials_total": len(trials),
            "hands_detected_max": max(hands_seen) if hands_seen else 0,
            "frames_with_hand": sum(1 for h in hands_seen if h > 0),
            "csv_file": os.path.basename(csv_path),
            "csv_sha256": lib.sha256_of(csv_path),
        }
        lib.write_json(meta_path, meta)
        lib.assert_no_action_modules()

    print("SAVED")
    print("  frames  : {0}".format(csv_path))
    print("  metadata: {0}".format(meta_path))
    print("  rows    : {0}".format(rows_written))
    print("No metrics were computed. Run analyze_gesture_results.py on this CSV.")
    return 0


def main(argv=None):
    args = parse_args(argv)
    return run(args)


if __name__ == "__main__":
    sys.exit(main())
