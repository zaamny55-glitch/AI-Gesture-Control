# Gesture Recognition Evaluation Harness (Phase 1)

Instrumentation-only folder. It is **separate from the production application** and
**does not modify it**.

Purpose: collect *real*, operator-labelled webcam data from the existing V3
perception/intent pipeline, and compute classification metrics from that data.

Nothing in this folder contains experimental results. No number may appear in the
manuscript unless it was produced by `analyze_gesture_results.py` from a real CSV
in `evaluation/data/<experiment_id>/`.

---

## 1. What the experiment measures

For every video frame, the harness records:

* the **ground-truth label** chosen by the operator (guided schedule or manual keys)
* the **predicted state** produced by the *existing* production classifier
* supporting signals: confidence, pinch distance, scroll direction, hand/landmark
  presence, fingertip position, cursor position, cursor velocity, loop `dt` and FPS

From those frames the analysis script computes:

| Metric | Definition used here |
|---|---|
| Confusion matrix | rows = ground truth, columns = predicted, fixed label order |
| Accuracy | `accuracy_score(y_true, y_pred)` |
| Precision / Recall / F1 | per class, `zero_division=0` |
| Macro / weighted averages | `precision_recall_fscore_support(average=...)` |
| False activations | frames whose ground truth is `IDLE` but whose prediction is a command state (`MOVE`, `CLICK_LEFT`, `CLICK_RIGHT`, `SCROLL`, `FIST`); a stricter sub-count uses only the two click states |
| False activations / minute | false activations divided by the observed IDLE duration (`sum(dt_ms)`), ×60 |

Metrics are computed only over rows with `trial_phase == "record"`, `paused == 0`
and a non-empty `true_label`.

---

## 2. Label set — taken from the production code, not invented

Source: `gesture_v3/intent/classifier.py` (`GestureClassifier.process`).

The classifier returns exactly these state strings:

| Key | Ground-truth label | Production state | Operator action |
|---|---|---|---|
| `0` | `IDLE` | `IDLE` | No gesture (hands relaxed or out of frame) |
| `1` | `MOVE` | `MOVE` | Open palm (this is the "MOVE/HOVER" class) |
| `2` | `CLICK_LEFT` | `CLICK_LEFT` | Pinch thumb + index |
| `3` | `CLICK_RIGHT` | `CLICK_RIGHT` | Pinch thumb + middle |
| `4` | `SCROLL` | `SCROLL` | Index + middle up, ring + pinky down |
| `5` | `FIST` | `FIST` | Closed fist (the DRAG trigger) |

Notes:

* The classifier docstring also mentions `HOVER`, `CLICK_PENDING`, `CLICK`, `DRAG`;
  `process()` never returns those strings, so they are **not** used as labels.
  (`ui/hud.py` draws `CLICK_PENDING` / `DRAG_ACTIVE`, but nothing ever produces them.)
* **There is no `DRAG` state.** In production, entering `FIST` sets `drag_active = True`
  (`gesture_v3/core/system.py:180-185`). The class is therefore labelled `FIST`, and the
  CSV column `drag_active` records the mirrored drag flag.
* When no hand is active, production defaults to `IDLE` with confidence `0.0`
  (`system.py:126-127`). The harness reproduces exactly that default.

---

## 3. Hardware / environment required

* Windows machine with a webcam (default index `0`)
* Display (the harness opens one OpenCV preview window)
* Python 3.11 with the project dependencies installed
  (`opencv-python`, `mediapipe`, `numpy`, `pyautogui`, `pygetwindow`)
  plus `scikit-learn` for the analysis step:
  `pip install -r evaluation/requirements.txt`
* `hand_landmarker.task` present in the project root (already part of the project)

The harness **cannot** read the camera's hardware model. Only what the OpenCV
driver reports (`reported_width`, `reported_height`, `reported_fps`) is stored, plus
an optional operator-supplied description passed with `--camera-description`.

---

## 4. Folder layout

```
evaluation/
├── README.md                      this file
├── requirements.txt               extra dependency for analysis (scikit-learn)
├── configs/
│   └── default_protocol.json      class order + timing (protocol parameters)
├── scripts/
│   ├── eval_lib.py                labels, CSV schema, metadata, paths
│   ├── run_gesture_evaluation.py  data collection runner
│   └── analyze_gesture_results.py metrics
├── data/                          <experiment_id>/frames.csv + metadata.json
└── results/                       <experiment_id>/metrics.json + report.txt
```

Every run gets a unique `experiment_id` (`EXP_YYYYmmdd_HHMMSS_xxxx`). The runner
refuses to reuse an existing directory, so **previous runs are never overwritten**.

---

## 5. How to start an experiment

```bash
cd "HAND GESTURE CONTROL"

# 1) sanity checks (writes nothing)
python evaluation/scripts/run_gesture_evaluation.py --startup-test
python evaluation/scripts/run_gesture_evaluation.py --dry-run --repetitions 3

# 2) the real collection run (N is your choice; it is recorded in metadata)
python evaluation/scripts/run_gesture_evaluation.py --repetitions 20

# useful variants
python evaluation/scripts/run_gesture_evaluation.py --repetitions 20 --participant-id P01
python evaluation/scripts/run_gesture_evaluation.py --repetitions 20 --randomize --seed 42
python evaluation/scripts/run_gesture_evaluation.py --manual          # self-paced labelling
python evaluation/scripts/run_gesture_evaluation.py --repetitions 20 --record-s 8
```

`--repetitions` is a **protocol parameter**, not a result. Whatever value you use is
written into that run's `metadata.json`; report the value that was actually used.

### Exact protocol (guided mode, default config)

1. The runner opens the camera and shows a preview. State is `ARMED`.
2. Press **SPACE** to start the schedule.
3. The schedule expands `--repetitions` × `class_order`
   (`IDLE, MOVE, CLICK_LEFT, CLICK_RIGHT, SCROLL, FIST`).
4. For each trial the runner walks through:
   * **prepare** (default 3 s) — get ready; frames are logged but excluded from metrics
   * **record** (default 5 s) — perform the class; frames carry the ground-truth label
   * **rest** (default 2 s) — relax; logged, excluded from metrics
5. `IDLE` trials are explicit no-gesture periods: do nothing during them.
6. The run ends automatically after the last trial (or when you press `Q`), and
   `frames.csv` + `metadata.json` are written.

Timing comes from `configs/default_protocol.json` and can be overridden with
`--prepare-s`, `--record-s`, `--rest-s`.

### Manual mode (`--manual`)

No schedule. You press `0`–`5` to set the ground truth, perform the gesture, then
press another key to switch label. Press `Q` to finish. Manual rows are marked
`label_source = manual`; frames captured before the first keypress are unlabelled
and excluded from metrics.

---

## 6. Keyboard controls

| Key | Action |
|---|---|
| `SPACE` | start the schedule (when `ARMED`); pause / resume afterwards |
| `0` | set ground truth = `IDLE` |
| `1` | set ground truth = `MOVE` |
| `2` | set ground truth = `CLICK_LEFT` |
| `3` | set ground truth = `CLICK_RIGHT` |
| `4` | set ground truth = `SCROLL` |
| `5` | set ground truth = `FIST` |
| `G` | clear a manual override and return to guided labelling |
| `N` | skip the current phase (prepare / record / rest) |
| `P` | pause / resume |
| `Q` or `ESC` | finish the experiment and save |

Keys are read through `msvcrt` (so they work even if the preview window is not
focused) and through `cv2.waitKey` as a fallback.

---

## 7. How data is saved

```
evaluation/data/<experiment_id>/frames.csv        raw per-frame rows
evaluation/data/<experiment_id>/metadata.json     run metadata (written at start and finalized at the end)
```

### CSV columns (31)

`experiment_id, wall_time_iso, timestamp, frame_index, trial_index, trial_phase,
trial_class, label_source, true_label, true_label_code, predicted_state, confidence,
pinch_confidence, pinch_dist_norm, scroll_direction, drag_active, hand_detected,
num_hands_detected, active_hand_label, landmarks_detected, landmark_count,
index_tip_x, index_tip_y, smoothed_x, smoothed_y, cursor_kx, cursor_ky,
cursor_velocity_norm_per_s, dt_ms, fps, paused`

* `trial_phase` ∈ {`prepare`, `record`, `rest`, `manual`-as-`record`, ``} — only
  `record` rows are used for metrics.
* `true_label_code` is `-1` when there is no label.
* Fields that cannot be obtained are written as **empty strings**, never as
  substitutes (see §10).

### Metadata fields

```
experiment_id, status (in_progress | completed | aborted_by_operator),
created_utc, completed_utc,
harness{name, schema_version, csv_columns},
software{app_version, git_commit, python_version, python_executable, platform,
         machine, hostname, opencv_version, mediapipe_version, numpy_version,
         source_sha256},
camera{requested_index, requested_width, requested_height, requested_fps,
       reported_width, reported_height, reported_fps, hardware_model,
       hardware_model_source, operator_supplied_description, note},
protocol{...from configs/default_protocol.json},
schedule{mode, repetitions, timing_seconds, trial_count, trials[]},
gesture_config{...every UPPER_CASE value of gesture_v3.config, read at runtime},
one_euro_config{ONE_EURO_MIN_CUTOFF, ONE_EURO_BETA, ONE_EURO_D_CUTOFF},
detection_limits{max_num_hands, mediapipe_option_source},
labels[], operator{participant_id, operator_name, notes, manual_mode,
                   randomize_order, random_seed},
safety{safe_mode, action_modules_imported, statement},
summary{rows_written, frames_read, failed_frame_reads, paused_seconds,
        trials_total, hands_detected_max, frames_with_hand, csv_file, csv_sha256}
```

`software.source_sha256` holds SHA-256 hashes of the production modules this
harness depends on. The project is **not** a git repository and defines **no**
version number, so `git_commit` and `app_version` are legitimately `null`, and the
hashes are the reproducible stand-in for a software version.

---

## 8. How metrics are calculated

```bash
# single run
python evaluation/scripts/analyze_gesture_results.py --input evaluation/data/<experiment_id>

# every run
python evaluation/scripts/analyze_gesture_results.py --all

# code check only (writes nothing, prints clearly-marked self-test output)
python evaluation/scripts/analyze_gesture_results.py --self-test
```

Outputs (created only when real data exists):

```
evaluation/results/<experiment_id>/metrics.json
evaluation/results/<experiment_id>/confusion_matrix.csv
evaluation/results/<experiment_id>/report.txt
```

`metrics.json` embeds the exclusion counts, the run's metadata context (protocol,
repetitions, participant, CSV SHA-256) and a provenance disclaimer.

If a CSV contains no usable labelled frames the script prints
`metrics computed: NONE` and writes nothing.

Re-running the analysis on the same CSV reproduces the same metrics (the
computation is deterministic). The CSV itself is never modified or deleted.

---

## 9. Safety / isolation

* The harness imports **only** `gesture_v3.perception.tracker`,
  `gesture_v3.perception.hand_manager` and `gesture_v3.config`.
* It never imports `gesture_v3.core.system` (the action loop) or
  `gesture_v3.control.mouse_physics`, and never calls `pyautogui`.
  `eval_lib.assert_no_action_modules()` is called before the pipeline is built and
  again after the run; it raises if a forbidden module ever appears in `sys.modules`.
* Predicted `CLICK_LEFT` / `CLICK_RIGHT` states are **logged only**. No click,
  scroll, key press or window action is ever dispatched during a run.
* `gesture_v3.config` does import `pyautogui` (it only reads `pyautogui.size()` for
  `WINDOW_WIDTH/HEIGHT`). That import cannot be avoided without editing production
  code; it performs no action.
* No production file was created, modified, renamed or deleted when this folder
  was added.

---

## 10. Limitations / missing instrumentation

These are properties of the **existing** implementation. They are documented here
rather than papered over with invented values.

1. **`confidence` is effectively binary.** `GestureClassifier.process()` returns
   `meta["confidence"] = 1.0` whenever landmarks are present
   (`classifier.py:148`) and `0.0` when they are not. The CSV logs the production
   value unchanged; it is not a calibrated probability. `pinch_confidence`
   (the accumulator in `classifier.py`) is logged separately as a genuinely
   varying value.
2. **The classifier's internal velocity gate is not exposed.** `velocity` is a
   local variable inside `process()` used to block clicks while moving fast; it is
   not returned. The CSV column `cursor_velocity_norm_per_s` is a *separate*,
   honestly-named measurement computed from consecutive OneEuro-smoothed positions,
   not the classifier's internal value.
3. **State assembly is mirrored, not imported.** The loop that builds
   `predicted_state` and the `drag_active` flag mirrors
   `gesture_v3/core/system.py:117-147,180-185`, because that logic lives inline in
   `SystemController.run()`. If the production loop changes, this mirror must be
   re-synchronised (the SHA-256 of `system.py` is recorded in every run).
4. **No latency instrumentation exists.** `dt_ms` / `fps` measure the whole loop
   (capture + MediaPipe + classification), not the end-to-end sensor-to-actuator
   latency of the real application, which is not instrumented anywhere.
5. **No ground truth for pointing error.** Cursor/jitter/pointing-error metrics
   need an external target protocol that does not exist yet; `index_tip_*`,
   `smoothed_*`, `cursor_kx/ky` are logged raw so they can be analysed later.
6. **Manual labelling boundary noise.** In `--manual` mode the label switches at a
   keypress, so a few frames around the switch may be mislabelled. Guided mode
   buffers this with `prepare`/`rest` phases.
7. **One participant at a time.** `--participant-id` exists so runs can be tagged,
   but the harness does not itself enforce or verify participant identity.
8. **No lighting / background control.** Conditions must be recorded by the
   operator (`--notes`, `--camera-description`); the harness cannot sense them.
9. **Single camera index.** Only the camera opened with `--camera` is used.
10. **Frame drops are counted, not repaired.** Failed `cap.read()` calls increment
    `failed_frame_reads` in metadata and produce no row.

---

## 11. Reproducibility checklist for a paper run

1. Record the exact command line (it is not stored automatically — put it in `--notes`).
2. Record `--repetitions`, timing overrides, `--randomize`/`--seed`.
3. Record participant id, room, lighting, background, camera description.
4. Keep `metadata.json` and `frames.csv` (its SHA-256 is in metadata).
5. Report only numbers from `evaluation/results/<experiment_id>/metrics.json`.
6. Re-run the analysis from the archived CSV to reproduce the same numbers.
