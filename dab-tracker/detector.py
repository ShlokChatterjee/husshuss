"""Swipe detection: wrist history, speed, per-arm state machine and full-DAB merge.

Pure logic. Takes plain numbers (seconds, pixel positions, visibilities) and returns events,
so it can be unit-tested with synthetic wrist tracks. No OpenCV or MediaPipe imports.
"""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass, field

import config

ARMS = ("right", "left")  # the user's real sides
IDLE, SWIPING = "idle", "swiping"

Point = tuple[float, float, float]  # x_px, y_px, visibility


@dataclass
class Trigger:
    """Fired on the trigger frame: play a sound and spawn pops right now."""

    arm: str
    direction: str  # "right" or "left"
    x: float
    y: float
    merged: bool  # True: this swipe upgraded the other arm's half dab to a full DAB


@dataclass
class _Swipe:
    arm: str
    direction: str
    t_fire: float
    peak: float
    finalized: bool = False
    record: _Record | None = None


@dataclass
class _Record:
    """One log line: a half dab, or a full DAB made of two swipes."""

    swipes: list[_Swipe] = field(default_factory=list)

    @property
    def is_dab(self) -> bool:
        return len(self.swipes) > 1


@dataclass
class _Arm:
    history: deque = field(default_factory=deque)  # (t, x, y)
    speed: float = 0.0
    state: str = IDLE
    swipe: _Swipe | None = None
    cooldown_until: float = 0.0
    inward: deque = field(default_factory=deque)  # (t, speed toward the other side)
    cross_armed: bool = False  # wrist seen back on its own side since its last cross


@dataclass
class FrameResult:
    triggers: list[Trigger]
    logs: list[str]
    paused: bool  # shoulders not visible: show the STEP BACK banner
    turned: bool = False  # body turned sideways or away: detection skipped, no banner


def format_log(is_dab: bool, direction: str, peak: float, shoulder_m: float) -> str:
    word = "DAB!" if is_dab else "HALF DAB!"
    return f"{word} {direction} swipe / {peak:.1f} shoulders/s / ~{peak * shoulder_m:.1f} m/s"


class Detector:
    def __init__(self, cfg=config):
        self.cfg = cfg
        self.threshold = cfg.CROSS_SPEED_THRESHOLD if cfg.REQUIRE_CROSS else cfg.SPEED_THRESHOLD
        self.width_hist: deque = deque()  # (t, raw shoulder width) for turn detection
        self.cross_debug: dict[str, tuple[float, float, float]] = {}  # arm: side, drop, speed
        self.arms = {a: _Arm() for a in ARMS}
        self.shoulder_px: float | None = None
        self.meter = 0.0
        self.pending: list[_Record] = []
        self.reset_counters()

    def reset_counters(self) -> None:
        self.dabs = 0
        self.halves = 0
        self.best = 0.0

    def cooling_down(self, t: float) -> bool:
        return any(a.state == SWIPING or t < a.cooldown_until for a in self.arms.values())

    def update(
        self,
        t: float,
        shoulders: tuple[Point, Point] | None,
        wrists: dict[str, Point | None],
    ) -> FrameResult:
        """Process one frame. `t` in seconds (monotonic), positions in pixels."""
        cfg = self.cfg
        triggers: list[Trigger] = []
        paused, turned = True, False
        self.home: dict[str, float] = {}
        if shoulders is not None:
            (x1, y1, v1), (x2, y2, v2) = shoulders
            if v1 >= cfg.MIN_VISIBILITY and v2 >= cfg.MIN_VISIBILITY:
                width = math.hypot(x2 - x1, y2 - y1)
                # Turning sideways or away (the dance's turns) shrinks the shoulders on screen,
                # which inflates speeds and makes the wrists overlap like a cross. Compare with
                # the widest recent width and skip detection while turned.
                self.width_hist.append((t, width))
                while t - self.width_hist[0][0] > cfg.TURN_REF_S:
                    self.width_hist.popleft()
                turned = width < cfg.TURN_WIDTH_RATIO * max(w for _, w in self.width_hist)
                if self.shoulder_px is None:
                    self.shoulder_px = width
                elif turned:
                    pass  # keep the facing-forward width for normalising speeds
                else:
                    a = cfg.SHOULDER_EMA_ALPHA
                    self.shoulder_px = a * width + (1 - a) * self.shoulder_px
                paused = self.shoulder_px <= 1.0
                # Which side of the body midline each arm belongs to (+1 or -1 in x).
                self.shoulder_y = (y1 + y2) / 2
                self.mid_x = (x1 + x2) / 2
                self.home = {
                    "right": math.copysign(1.0, x1 - x2),
                    "left": math.copysign(1.0, x2 - x1),
                }

        min_vis = cfg.CROSS_MIN_VISIBILITY if cfg.REQUIRE_CROSS else cfg.MIN_VISIBILITY
        for name, arm in self.arms.items():
            w = wrists.get(name)
            if paused or turned or w is None or w[2] < min_vis:
                arm.history.clear()
                arm.speed = 0.0
                self._end_swipe_if_due(arm, t, force=arm.state == SWIPING)
                continue
            trig = self._update_arm(name, arm, t, w)
            if trig:
                triggers.append(trig)

        if turned:
            for arm in self.arms.values():  # coming back round mid-cross isn't a new cross
                arm.cross_armed = False
        elif cfg.REQUIRE_CROSS and not paused:
            triggers += self._check_cross(t, wrists)

        target = max(a.speed for a in self.arms.values())
        a = cfg.METER_EMA_ALPHA
        self.meter = a * target + (1 - a) * self.meter
        if target == 0.0 and self.meter < 0.05:
            self.meter = 0.0
        return FrameResult(triggers, self._ready_logs(t), paused, turned)

    def _update_arm(self, name: str, arm: _Arm, t: float, w: Point) -> Trigger | None:
        cfg = self.cfg
        x, y, _ = w
        arm.history.append((t, x, y))
        while arm.history and t - arm.history[0][0] > cfg.HISTORY_MS / 1000 + 1e-9:
            arm.history.popleft()

        # Newest sample that is at least SPEED_WINDOW_MS old.
        window = cfg.SPEED_WINDOW_MS / 1000 - 1e-9
        old = None
        for sample in reversed(arm.history):
            if t - sample[0] >= window:
                old = sample
                break
        if old is None:
            arm.speed = 0.0
            self._end_swipe_if_due(arm, t)
            return None

        S = self.shoulder_px
        dt = t - old[0]
        dx, dy = x - old[1], y - old[2]
        v = dx / dt / S
        arm.speed = abs(v)

        if cfg.REQUIRE_CROSS:  # crossing mode fires from _check_cross, not per arm
            arm.inward.append((t, max(0.0, -v * self.home[name])))
            return None
        if arm.state == IDLE:
            if (
                t >= arm.cooldown_until
                and abs(v) >= self.threshold
                and abs(dx) >= cfg.MIN_TRAVEL * S
                and abs(dy) <= cfg.MAX_VERTICAL_RATIO * abs(dx)
            ):
                direction = "right" if dx > 0 else "left"
                swipe = _Swipe(name, direction, t, abs(v))
                arm.state, arm.swipe = SWIPING, swipe
                merged = self._merge_or_count(swipe, t)
                return Trigger(name, direction, x, y, merged)
        else:
            arm.swipe.peak = max(arm.swipe.peak, abs(v))
            self._end_swipe_if_due(arm, t)
        return None

    def _check_cross(self, t: float, wrists) -> list[Trigger]:
        """Fire when a wrist sweeps fast from its own side to the body's centre line.

        Per arm: the wrist must have been back out on its own side (CROSS_RELEASE) since its
        last count, reach CROSS_LINE (shoulder-widths from the centre, measured toward its own
        side; 0 = the centre line, negative = past it) at chest-to-face height, and have moved
        inward at CROSS_SPEED_THRESHOLD or faster within the last CROSS_SPEED_WINDOW_S.
        """
        cfg = self.cfg
        S = self.shoulder_px
        out: list[Trigger] = []
        debug = {}
        for name, arm in self.arms.items():
            while arm.inward and t - arm.inward[0][0] > cfg.CROSS_SPEED_WINDOW_S + 1e-9:
                arm.inward.popleft()
            peak = max((v for _, v in arm.inward), default=0.0)
            w = wrists.get(name)
            if w is None or w[2] < cfg.CROSS_MIN_VISIBILITY:
                continue
            side = (w[0] - self.mid_x) * self.home[name] / S  # + = own side
            drop = (w[1] - self.shoulder_y) / S
            debug[name] = (side, drop, peak)
            if side >= cfg.CROSS_RELEASE:
                arm.cross_armed = True
            if side > cfg.CROSS_LINE or drop > cfg.CROSS_MAX_DROP:
                continue
            # Still armed while in the zone, so a wrist that reaches the line just before its
            # top speed still counts; firing disarms it until it's back out (one per crossing).
            if not arm.cross_armed:
                continue
            if t < arm.cooldown_until:
                arm.cross_armed = False  # a crossing inside the cooldown is dropped, not delayed
                continue
            if peak < self.threshold:
                continue
            arm.cross_armed = False
            direction = "left" if self.home[name] > 0 else "right"  # inward on screen
            swipe = _Swipe(name, direction, t, peak, finalized=True)
            self.best = max(self.best, peak)
            arm.cooldown_until = t + cfg.COOLDOWN_S
            arm.inward.clear()
            merged = self._merge_or_count(swipe, t)
            out.append(Trigger(name, direction, w[0], w[1], merged))
        self.cross_debug = debug
        return out

    def _merge_or_count(self, swipe: _Swipe, t: float) -> bool:
        for rec in self.pending:
            first = rec.swipes[0]
            if (
                not rec.is_dab
                and first.arm != swipe.arm
                and (first.direction == swipe.direction or not self.cfg.DAB_MERGE_SAME_DIRECTION)
                and t - first.t_fire <= self.cfg.DAB_MERGE_S + 1e-9
            ):
                rec.swipes.append(swipe)
                swipe.record = rec
                self.halves -= 1
                self.dabs += 1
                return True
        rec = _Record([swipe])
        swipe.record = rec
        self.pending.append(rec)
        self.halves += 1
        return False

    def _end_swipe_if_due(self, arm: _Arm, t: float, force: bool = False) -> None:
        if arm.state != SWIPING:
            return
        swipe = arm.swipe
        too_long = t - swipe.t_fire > self.cfg.SWIPE_MAX_MS / 1000 + 1e-9
        slow = arm.speed < self.cfg.SWIPE_END_RATIO * self.threshold
        if force or slow or too_long:
            arm.state, arm.swipe = IDLE, None
            arm.cooldown_until = t + self.cfg.COOLDOWN_S
            swipe.finalized = True
            self.best = max(self.best, swipe.peak)

    def _ready_logs(self, t: float, flush: bool = False) -> list[str]:
        out, keep = [], []
        for rec in self.pending:
            done = all(s.finalized for s in rec.swipes)
            window_closed = rec.is_dab or t - rec.swipes[0].t_fire >= self.cfg.DAB_MERGE_S
            if flush or (done and window_closed):
                peak = max(s.peak for s in rec.swipes)
                out.append(
                    format_log(rec.is_dab, rec.swipes[0].direction, peak, self.cfg.SHOULDER_WIDTH_M)
                )
            else:
                keep.append(rec)
        self.pending = keep
        return out

    def flush(self, t: float) -> list[str]:
        """Finish any open swipes and return every held log line (used on exit)."""
        for arm in self.arms.values():
            self._end_swipe_if_due(arm, t, force=True)
        return self._ready_logs(t, flush=True)

    def wrist_trail(self, arm: str) -> list[tuple[float, float]]:
        return [(x, y) for _, x, y in self.arms[arm].history]
