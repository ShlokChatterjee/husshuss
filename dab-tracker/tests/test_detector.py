"""Synthetic wrist tracks at 30 FPS with a 200 px shoulder width."""

import sys
import types
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import config  # noqa: E402
import detector as detector_module  # noqa: E402
from detector import Detector, format_log  # noqa: E402

FPS = 30
DT = 1 / FPS
S = 200.0
# (right arm's shoulder, left arm's shoulder); mirrored, the user's right is screen-right.
SHOULDERS = ((740.0, 300.0, 1.0), (540.0, 300.0, 1.0))
MID_X = 640.0


def make_cfg(**overrides):
    return types.SimpleNamespace(**{**vars(config), **overrides})


# Generic swipe rules (PRD D1-D4) are tested with crossing off; crossing has its own tests.
CLASSIC = make_cfg(REQUIRE_CROSS=False, DAB_MERGE_SAME_DIRECTION=True)
CROSS = make_cfg(REQUIRE_CROSS=True, DAB_MERGE_SAME_DIRECTION=False)


def per_frame(speed_sps):
    """Pixels per frame for a speed in shoulder-widths per second."""
    return speed_sps * S * DT


class Sim:
    def __init__(self, cfg=CLASSIC):
        self.det = Detector(cfg)
        self.t = 0.0
        self.pos = {"right": [800.0, 400.0], "left": [480.0, 400.0]}
        self.triggers, self.logs, self.speed_at_trigger = [], [], []

    def step(self, right=(0, 0), left=(0, 0), vis=None, shoulders=SHOULDERS):
        """Move each wrist by (dx, dy) px this frame, then run the detector."""
        vis = vis or {}
        self.t += DT
        wrists = {}
        for arm, (dx, dy) in (("right", right), ("left", left)):
            self.pos[arm][0] += dx
            self.pos[arm][1] += dy
            wrists[arm] = (*self.pos[arm], vis.get(arm, 1.0))
        res = self.det.update(self.t, shoulders, wrists)
        for trig in res.triggers:
            self.speed_at_trigger.append(self.det.arms[trig.arm].speed)
        self.triggers += res.triggers
        self.logs += res.logs
        return res

    def hold(self, frames, **kw):
        for _ in range(frames):
            self.step(**kw)


def swipe(sim, arm, speed, frames, dy_speed=0.0):
    for _ in range(frames):
        sim.step(**{arm: (per_frame(speed), per_frame(dy_speed))})


def test_detector_imports_no_cv2_or_mediapipe():
    src = Path(detector_module.__file__).read_text()
    assert "cv2" not in src and "mediapipe" not in src


def test_slow_motion_never_fires():
    sim = Sim()
    sim.hold(10)
    for i in range(120):  # 4 s of waving at 2 shoulders/s, back and forth
        sign = 1 if (i // 15) % 2 == 0 else -1
        sim.step(right=(sign * per_frame(2.0), 0), left=(-sign * per_frame(2.0), 0))
    sim.hold(15)
    assert sim.triggers == []
    assert sim.det.halves == 0 and sim.logs == []


def test_fast_swipe_fires_once_with_direction():
    sim = Sim()
    sim.hold(10)
    swipe(sim, "right", 8.0, 6)
    sim.hold(20)
    assert len(sim.triggers) == 1
    trig = sim.triggers[0]
    assert (trig.arm, trig.direction, trig.merged) == ("right", "right", False)
    assert sim.det.halves == 1 and sim.det.dabs == 0
    assert len(sim.logs) == 1 and sim.logs[0].startswith("HALF DAB! right swipe / ")


def test_left_swipe_reports_left_direction():
    sim = Sim()
    sim.hold(10)
    swipe(sim, "left", -8.0, 6)
    sim.hold(20)
    assert [t.direction for t in sim.triggers] == ["left"]


def test_vertical_motion_rejected():
    sim = Sim()
    sim.hold(10)
    swipe(sim, "right", 8.0, 6, dy_speed=12.0)
    sim.hold(20)
    assert sim.triggers == []


def test_short_travel_rejected():
    # 5.5 shoulders/s over a 100 ms window covers 0.55 shoulder-widths, under MIN_TRAVEL (0.6).
    sim = Sim()
    sim.hold(10)
    swipe(sim, "right", 5.5, 6)
    sim.hold(20)
    assert sim.triggers == []


def test_cooldown_blocks_second_fire_then_allows_later():
    sim = Sim()
    sim.hold(10)
    swipe(sim, "right", 8.0, 5)
    sim.hold(4)  # swipe ends, cooldown starts
    swipe(sim, "right", -8.0, 5)  # inside the 0.35 s cooldown
    assert len(sim.triggers) == 1
    sim.hold(15)
    swipe(sim, "right", -8.0, 5)
    sim.hold(20)
    assert [t.direction for t in sim.triggers] == ["right", "left"]
    assert sim.det.halves == 2


def test_peak_speed_reported_not_trigger_speed():
    sim = Sim()
    sim.hold(10)
    for speed in (6.0, 7.0, 9.0, 12.0, 12.0, 9.0, 3.0):
        sim.step(right=(per_frame(speed), 0))
    sim.hold(20)
    assert len(sim.triggers) == 1
    logged = float(sim.logs[0].split(" / ")[1].split()[0])
    assert logged > sim.speed_at_trigger[0] + 1.0
    assert logged == pytest.approx(11.0, abs=0.15)  # best 3-frame window: (9 + 12 + 12) / 3
    assert sim.det.best == pytest.approx(logged, abs=0.05)


def test_best_only_updates_on_faster_swipe():
    sim = Sim()
    sim.hold(10)
    swipe(sim, "right", 9.0, 6)
    sim.hold(20)
    best = sim.det.best
    swipe(sim, "right", -7.0, 6)
    sim.hold(20)
    assert sim.det.halves == 2
    assert sim.det.best == best


def test_two_arms_same_direction_merge_into_one_dab():
    sim = Sim()
    sim.hold(10)
    for i in range(9):
        right = (per_frame(8.0), 0) if i < 6 else (0, 0)
        left = (per_frame(8.0), 0) if i >= 3 else (0, 0)  # 0.1 s later
        sim.step(right=right, left=left)
    sim.hold(20)
    assert [t.merged for t in sim.triggers] == [False, True]
    assert sim.det.dabs == 1 and sim.det.halves == 0
    assert len(sim.logs) == 1 and sim.logs[0].startswith("DAB! right swipe / ")


def test_opposite_directions_do_not_merge():
    sim = Sim()
    sim.hold(10)
    for _ in range(6):
        sim.step(right=(per_frame(8.0), 0), left=(per_frame(-8.0), 0))
    sim.hold(20)
    assert sim.det.dabs == 0 and sim.det.halves == 2
    assert len(sim.logs) == 2 and all(line.startswith("HALF DAB!") for line in sim.logs)


def test_arms_more_than_merge_window_apart_stay_halves():
    sim = Sim()
    sim.hold(10)
    swipe(sim, "right", 8.0, 6)
    sim.hold(10)  # > 0.3 s after the first trigger
    swipe(sim, "left", 8.0, 6)
    sim.hold(20)
    assert sim.det.dabs == 0 and sim.det.halves == 2


def test_low_shoulder_visibility_pauses_detection():
    sim = Sim()
    low = ((740.0, 300.0, 0.3), (540.0, 300.0, 1.0))
    sim.hold(10, shoulders=low)
    for _ in range(6):
        res = sim.step(right=(per_frame(8.0), 0), shoulders=low)
        assert res.paused
    assert sim.triggers == []
    res = sim.step(shoulders=None)
    assert res.paused


def test_visibility_loss_clears_history_and_meter_falls_to_zero():
    sim = Sim()
    sim.hold(10)
    swipe(sim, "right", 4.0, 4)
    assert len(sim.det.arms["right"].history) > 0
    assert sim.det.meter > 0
    sim.step(vis={"right": 0.1, "left": 0.1})
    assert len(sim.det.arms["right"].history) == 0
    assert sim.det.arms["right"].speed == 0.0
    sim.hold(15, vis={"right": 0.1, "left": 0.1})
    assert sim.det.meter == 0.0


def test_meter_follows_visible_wrist():
    sim = Sim()
    sim.hold(10)
    for _ in range(6):
        sim.step(left=(per_frame(3.0), 0), vis={"right": 0.0})
    assert sim.det.meter == pytest.approx(3.0, abs=0.3)


def test_reset_counters():
    sim = Sim()
    sim.hold(10)
    swipe(sim, "right", 8.0, 6)
    sim.hold(20)
    sim.det.reset_counters()
    assert (sim.det.dabs, sim.det.halves, sim.det.best) == (0, 0, 0.0)


def test_threshold_is_adjustable():
    sim = Sim()
    sim.det.threshold = 10.0
    sim.hold(10)
    swipe(sim, "right", 8.0, 6)
    sim.hold(20)
    assert sim.triggers == []


def test_flush_returns_held_lines():
    sim = Sim()
    sim.hold(10)
    swipe(sim, "right", 8.0, 4)
    assert sim.logs == []
    lines = sim.det.flush(sim.t)
    assert len(lines) == 1 and lines[0].startswith("HALF DAB!")


def test_log_format():
    assert format_log(False, "right", 5.2, 0.33) == (
        "HALF DAB! right swipe / 5.2 shoulders/s / ~1.7 m/s"
    )
    assert format_log(True, "left", 9.25, 0.33).startswith("DAB! left swipe / 9.2 shoulders/s")


# Crossing-hands mode (shoulder line at y=300; raised wrists at y=280)


def cross_sim(right_x=820.0, left_x=560.0, y=280.0):
    sim = Sim(CROSS)
    sim.pos = {"right": [right_x, y], "left": [left_x, y]}
    sim.hold(10)
    return sim


def test_default_config_requires_crossing():
    assert config.REQUIRE_CROSS is True


def test_swipe_into_crossed_hands_fires():
    sim = cross_sim()
    swipe(sim, "right", -8.0, 6)  # right wrist sweeps inward past the raised left hand
    sim.hold(20)
    assert [(t.arm, t.direction) for t in sim.triggers] == [("right", "left")]
    assert sim.pos["right"][0] < sim.pos["left"][0]
    assert sim.logs[0].startswith("HALF DAB! left swipe")


def test_left_arm_swipe_into_cross_fires():
    sim = cross_sim(right_x=720.0, left_x=460.0)
    swipe(sim, "left", 8.0, 6)
    sim.hold(20)
    assert [(t.arm, t.direction) for t in sim.triggers] == [("left", "right")]


def test_both_arms_crossing_together_is_one_dab():
    sim = cross_sim(right_x=820.0, left_x=460.0)
    for _ in range(6):
        sim.step(right=(per_frame(-8.0), 0), left=(per_frame(8.0), 0))
    sim.hold(20)
    assert sim.det.dabs == 1 and sim.det.halves == 0
    assert len(sim.logs) == 1 and sim.logs[0].startswith("DAB!")


def test_fast_swipe_out_to_own_side_does_not_fire():
    sim = cross_sim(right_x=700.0)
    swipe(sim, "right", 8.0, 6)
    sim.hold(20)
    assert sim.triggers == []


def test_inward_swipe_that_stops_before_hands_meet_does_not_fire():
    sim = cross_sim(right_x=950.0)
    swipe(sim, "right", -8.0, 4)  # ends near x=737, well short of the left hand at 560
    sim.hold(20)
    assert sim.triggers == []


def test_uncrossing_does_not_fire():
    sim = cross_sim(right_x=450.0)  # already crossed over
    swipe(sim, "right", 8.0, 6)
    sim.hold(20)
    assert sim.triggers == []


def test_slow_crossing_does_not_fire():
    sim = cross_sim()
    swipe(sim, "right", -2.0, 30)
    sim.hold(20)
    assert sim.triggers == []


def test_crossing_low_below_the_waist_does_not_fire():
    sim = cross_sim(
        y=520.0
    )  # 1.1 shoulder-widths below the shoulders  # wrists well below the shoulder line
    swipe(sim, "right", -8.0, 6)
    sim.hold(20)
    assert sim.triggers == []


def test_one_arm_crossing_counts_with_the_other_hand_hidden():
    sim = cross_sim()
    for _ in range(6):
        sim.step(right=(per_frame(-8.0), 0), vis={"left": 0.1})
    sim.hold(20, vis={"left": 0.1})
    assert len(sim.triggers) == 1


def test_alternating_arms_each_count():
    # The recorded routine: right wrist sweeps across, back out, then the left one, and so on.
    sim = cross_sim(right_x=760.0, left_x=520.0, y=300.0)
    for _ in range(3):
        swipe(sim, "right", -6.0, 6)
        swipe(sim, "right", 6.0, 6)
        sim.hold(3)
        swipe(sim, "left", 6.0, 6)
        swipe(sim, "left", -6.0, 6)
        sim.hold(3)
    assert [t.arm for t in sim.triggers] == ["right", "left"] * 3
    assert sim.det.halves == 6


def test_wrist_stopping_short_of_the_centre_line_does_not_count():
    sim = cross_sim(right_x=800.0)
    swipe(sim, "right", -6.0, 3)  # ends at x=680: 0.2 shoulder-widths short of the centre
    sim.hold(20)
    assert sim.triggers == []


def test_cross_reached_while_slowing_down_still_fires():
    sim = cross_sim(right_x=850.0)
    for speed in (-8.0, -8.0, -8.0, -8.0, -2.0, -2.0, -2.0, -2.0):
        sim.step(right=(per_frame(speed), 0))
    sim.hold(20)
    assert sim.pos["right"][0] - sim.pos["left"][0] <= 0.25 * S
    assert len(sim.triggers) == 1


def test_moderate_cross_speed_fires_in_crossing_mode():
    sim = cross_sim()
    swipe(sim, "right", -4.0, 12)  # under the generic 5.0 threshold, over the 3.5 crossing one
    sim.hold(20)
    assert len(sim.triggers) == 1


def test_low_confidence_wrists_still_count_when_crossed():
    sim = cross_sim()
    for _ in range(6):
        sim.step(right=(per_frame(-8.0), 0), vis={"right": 0.3, "left": 0.3})
    sim.hold(20)
    assert len(sim.triggers) == 1


def test_recross_inside_cooldown_counts_once():
    sim = cross_sim()
    swipe(sim, "right", -8.0, 6)
    swipe(sim, "right", 16.0, 2)  # pull apart
    swipe(sim, "right", -16.0, 2)  # cross again within 0.35 s
    assert len(sim.triggers) == 1
    sim.hold(20)
    swipe(sim, "right", 16.0, 3)
    sim.hold(5)
    swipe(sim, "right", -16.0, 3)
    assert len(sim.triggers) == 2


def test_dab_spawns_a_trigger_per_arm_with_the_second_merged():
    sim = cross_sim(right_x=820.0, left_x=460.0)
    for _ in range(6):
        sim.step(right=(per_frame(-8.0), 0), left=(per_frame(8.0), 0))
    assert [t.merged for t in sim.triggers] == [False, True]


# Huss Huss dance phases (crossing mode). Shoulders at y=300, 200 px wide, centre x=640.


def test_turning_sideways_does_not_fake_a_cross():
    # Hands stay put beside the shoulders, but as the body turns side-on (prayer turn) the
    # shoulders and wrists all slide toward the centre on screen until the wrists overlap.
    sim = cross_sim(right_x=800.0, left_x=480.0)
    for half in (90, 78, 66, 54, 42, 30, 18, 10, 10, 10):
        sim.pos = {"right": [640 + 1.6 * half, 280.0], "left": [640 - 1.6 * half, 280.0]}
        shoulders = ((640.0 + half, 300.0, 1.0), (640.0 - half, 300.0, 1.0))
        sim.det.update(sim.t + DT, shoulders, {a: (*sim.pos[a], 1.0) for a in sim.pos})
        sim.t += DT
    assert sim.det.halves == 0 and sim.det.dabs == 0
    assert sim.det.best == 0.0


def test_turning_back_with_hands_still_together_does_not_fire():
    sim = cross_sim()
    narrow = ((670.0, 300.0, 1.0), (610.0, 300.0, 1.0))
    sim.pos = {"right": [630.0, 280.0], "left": [650.0, 280.0]}
    sim.hold(10, shoulders=narrow)
    sim.hold(10)  # facing front again, palms still together near the face
    assert sim.triggers == []


def test_holding_a_cross_with_jitter_counts_once():
    sim = cross_sim()
    swipe(sim, "right", -8.0, 6)
    for i in range(30):  # 1 s of pose jitter around the gap threshold while crossed
        sim.step(right=(per_frame(9.0 if i % 2 else -9.0), 0))
    assert len(sim.triggers) == 1


def test_tuck_bounce_with_hands_near_chest_does_not_fire():
    # Hands held close to the body, bouncing up and down; no fast inward motion.
    sim = cross_sim(right_x=700.0, left_x=580.0, y=380.0)
    for i in range(60):
        dy = per_frame(4.0) * (1 if (i // 4) % 2 else -1)
        sim.step(right=(0, dy), left=(0, dy))
    assert sim.triggers == []


def test_high_hand_low_hand_swaps_do_not_fire():
    sim = cross_sim(right_x=760.0, left_x=520.0, y=300.0)
    for i in range(48):  # each wrist swaps between face height and hip height
        dy = per_frame(12.0) * (1 if (i // 6) % 2 else -1)
        sim.step(right=(0, dy), left=(0, -dy))
    assert sim.triggers == []


def test_open_and_drop_to_hips_does_not_fire():
    sim = cross_sim(right_x=900.0, left_x=380.0, y=520.0)  # arms out wide, low
    for _ in range(6):  # swing back in fast toward the hips
        sim.step(right=(per_frame(-6.0), per_frame(2.0)), left=(per_frame(6.0), per_frame(2.0)))
    assert sim.triggers == []


def test_fast_prayer_hands_at_the_face_count():
    sim = cross_sim(right_x=820.0, left_x=460.0, y=220.0)
    for _ in range(5):
        sim.step(right=(per_frame(-7.0), 0), left=(per_frame(7.0), 0))
    assert sim.det.dabs == 1
