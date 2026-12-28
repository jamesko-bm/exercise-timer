"""가슴·어깨 동작 13종. build_motion.py 가 읽는다. 팔 표기법은 motions_arms.py 참고."""
import math

import real as c
from common import V
from motions_arms import (
    ANKLE_Z, STAND, arm, bench, cable, dumbbell, mat, motion, planted, seated_legs, short_bar, shoulder_of, spec,
    standing_legs,
)

SEAT_HIP = V((0, 0.06, 0.56))


def lerp(a, b, p):
    return V(a).lerp(V(b), p)


def seat(with_back=True, hip=SEAT_HIP, lean=0.0):
    bench((0, hip.y + 0.02, 0.44), (0.32, 0.34, 0.07), (hip.y + 0.02,))
    if with_back:
        mid = c.torso_point(hip, lean, V((0, 0.19, 1.2)))
        c.box("backrest", tuple(mid), (0.28, 0.07, 0.72), "pad", tilt=-lean)
        c.tube("back_support", (0, mid.y + 0.08, 0.04), (0, mid.y + 0.05, mid.z), 0.03)


def levers(pivot_x, pivot_y, pivot_z, grips):
    """grips: {side: [프레임별 손 위치]}. 기둥의 회전축에서 손잡이까지 이어지는 머신 암."""
    for side, s in c.SIDES:
        pivot = V((pivot_x * s, pivot_y, pivot_z))
        c.stretch_tube(f"lever_{side}", [(pivot, g + V((0.05 * s, 0, 0))) for g in grips[side]], 0.022, "frame")
        c.stretch_tube(f"grip_{side}", [(g + V((-0.06 * s, 0, 0)), g + V((0.06 * s, 0, 0))) for g in grips[side]], 0.016, "chrome")
        c.tube(f"column_{side}", (pivot.x, pivot.y, 0.04), tuple(pivot), 0.035)
        c.tube(f"foot_{side}", (pivot.x, pivot.y - 0.25, 0.035), (pivot.x, pivot.y + 0.25, 0.035), 0.03)
    c.tube("pivot_cross", (-pivot_x, pivot_y, pivot_z), (pivot_x, pivot_y, pivot_z), 0.022)


# ---------------------------------------------------------------- 플라이
def _pec_deck(reverse):
    hip = SEAT_HIP
    lean = math.radians(-7 if reverse else 0)

    def angle(p):
        """팔이 앞에서 벌어진 각도(0=정면, 90=옆)."""
        return 12 + 80 * p if reverse else 92 - 82 * p

    def joints(p, side, s):
        a = math.radians(angle(p))
        u = V((math.sin(a) * s, -math.cos(a), 0.0))
        f = u + V((0, 0, 0.12)) if reverse else V((0, -0.2, 1))
        return arm(shoulder_of(hip, lean, side), u, f)

    def pose(p):
        q = p if reverse else p - 0.5
        return spec(hip, lean, lambda side, s: joints(p, side, s), seated_legs(hip, lean, 0.24, -0.42),
                    lambda side, s: (-s, 0, 0) if reverse else (0, -1, 0),
                    scap=V((-0.02 * q, 0.035 * q, 0)) if reverse else V((0, -0.02 * q, 0)))

    def equipment(params, poses):
        mat()
        seat(with_back=not reverse, lean=lean)
        if reverse:
            c.box("chest_pad", (0, -0.155, 0.92), (0.2, 0.06, 0.36), "pad")
            c.tube("pad_post", (0, -0.21, 0.04), (0, -0.2, 0.9), 0.035)
        col_y = -0.30 if reverse else 0.34
        c.tube("column", (0, col_y, 0.04), (0, col_y, 1.78), 0.045)
        c.tube("base", (-0.4, col_y, 0.04), (0.4, col_y, 0.04), 0.035)
        c.tube("head", (-0.22, col_y, 1.76), (0.22, col_y, 1.76), 0.035)
        for side, s in c.SIDES:
            tops, holds = [], []
            for p in params:
                grip = joints(p, side, s)[0]
                shoulder = shoulder_of(hip, lean, side)
                tops.append((V((0.2 * s, col_y, 1.76)), grip + V((0, 0, 0.12))))
                if reverse:
                    holds.append((grip + V((0, 0, 0.12)), grip + V((0, 0, -0.08))))
                else:  # 패드는 아래팔 바깥쪽
                    out = (grip - shoulder)
                    out = V((out.x, out.y, 0)).normalized()
                    side_dir = V((-out.y * s, out.x * s, 0))
                    if side_dir.y < 0 and abs(out.x) > 0.7:
                        side_dir = -side_dir
                    holds.append((grip + side_dir * 0.07 + V((0, 0, 0.1)), grip + side_dir * 0.07 + V((0, 0, -0.22))))
            c.stretch_tube(f"swing_{side}", tops, 0.022, "frame")
            c.stretch_tube(f"hold_{side}", holds, 0.04 if not reverse else 0.018, "pad" if not reverse else "chrome")

    targets = {"upper_back"} if reverse else {"pectoralis_major"}
    cam = ((2.3, 2.3, 1.85), (0.0, -0.05, 0.89), 36) if reverse else ((1.7, -2.8, 1.75), (0.0, 0.0, 0.90), 37)
    return motion(pose, equipment, targets, cam)


def pec_deck_fly():
    return _pec_deck(False)


def reverse_pec_deck():
    return _pec_deck(True)


def cable_fly():
    lean = math.radians(-9)

    def joints(p, side, s):
        u = lerp((1.0 * s, 0.12, -0.08), (0.22 * s, -1.0, -0.22), p)
        f = lerp((0.85 * s, -0.45, 0.0), (-0.22 * s, -1.0, -0.05), p)
        return arm(shoulder_of(STAND, lean, side), u, f)

    def pose(p):
        def leg(side, s):
            y = -0.2 if side == "L" else 0.22
            return planted(STAND, lean, side, (0.13 * s, y, ANKLE_Z), (0.2 * s, -1, 0.1), (0.2 * s, -1, -0.45))

        return spec(STAND + V((0, 0, -0.02)), lean, lambda side, s: joints(p, side, s), leg,
                    lambda side, s: tuple(lerp((0, -1, 0), (-s, 0, 0), p)))

    def equipment(params, poses):
        c.box("mat", (0, 0, -0.006), (1.0, 1.0, 0.014), "pad")
        for side, s in c.SIDES:
            pulley = V((1.02 * s, 0.2, 1.42))
            grips = [joints(p, side, s)[0] for p in params]
            c.stretch_tube(f"cable_{side}", [(g, pulley) for g in grips], 0.005)
            c.stretch_tube(f"handle_{side}", [(g + V((0, 0, -0.06)), g + V((0, 0, 0.06))) for g in grips], 0.015, "chrome")
            c.tube(f"column_{side}", (1.1 * s, 0.2, 0.04), (1.1 * s, 0.2, 2.05), 0.04)
            c.tube(f"foot_{side}", (1.1 * s, -0.15, 0.04), (1.1 * s, 0.55, 0.04), 0.035)
            c.tube(f"pulley_arm_{side}", (1.1 * s, 0.2, 1.42), tuple(pulley), 0.02)

    return motion(pose, equipment, {"pectoralis_major"}, ((1.2, -3.4, 1.6), (0.0, 0.0, 1.0), 40))


# ---------------------------------------------------------------- 엎드려 밀기
LEG = 0.805
TORSO = 0.505


def _plank_body(theta, ankle_y, ankle_z=0.125):
    """발볼을 축으로 곧게 뻗은 몸. theta: 바닥과의 각도(rad). 머리는 -Y."""
    d = V((0, -math.cos(theta), math.sin(theta)))
    ankle = V((0, ankle_y, ankle_z))
    return ankle + d * LEG, -(math.pi / 2 - theta), d


def _straight_legs(hip, lean, ankle_y, ankle_z=0.125):
    def leg(side, s):
        return planted(hip, lean, side, (0.1 * s, ankle_y, ankle_z), (0.05 * s, -0.1, -1), (0.05 * s, -0.25, -1))

    return leg


def _push_up(hand_z, top_deg, bottom_deg):
    ankle_y = 0.72
    mid = math.radians((top_deg + bottom_deg) / 2)
    hand_y = ankle_y - (LEG + TORSO) * math.cos(mid) + 0.02

    def pose(p):
        theta = math.radians(bottom_deg + (top_deg - bottom_deg) * p)
        hip, lean, _ = _plank_body(theta, ankle_y)

        def hand(side, s):
            return V((0.27 * s, hand_y, hand_z + 0.045)), V((0.8 * s, 1.0, 0.5))

        return spec(hip, lean, hand, _straight_legs(hip, lean, ankle_y), lambda side, s: (0, 0, -1))

    return pose, hand_y


def push_up():
    pose, hand_y = _push_up(0.0, 22.5, 7.0)

    def equipment(params, poses):
        c.box("mat", (0, 0.1, -0.006), (0.9, 1.9, 0.014), "pad")

    return motion(pose, equipment, {"pectoralis_major", "triceps", "anterior_deltoid"}, ((2.9, -1.5, 1.25), (0.0, 0.1, 0.33), 45))


def incline_push_up():
    pose, hand_y = _push_up(0.44, 44.0, 28.0)

    def equipment(params, poses):
        c.box("mat", (0, 0.2, -0.006), (0.9, 1.7, 0.014), "pad")
        bench((0, hand_y - 0.04, 0.405), (0.9, 0.3, 0.07), ())
        for x in (-0.38, 0.38):
            c.tube(f"leg{x}", (x, hand_y - 0.04, 0.04), (x, hand_y - 0.04, 0.38), 0.035)
            c.tube(f"foot{x}", (x, hand_y - 0.24, 0.035), (x, hand_y + 0.16, 0.035), 0.03)

    return motion(pose, equipment, {"pectoralis_major", "triceps", "anterior_deltoid"}, ((3.2, -1.5, 1.45), (0.0, 0.05, 0.55), 45))


def pike_push_up():
    def pose(p):
        hip = lerp((0, 0.0, 0.70), (0, 0.11, 0.85), p)
        lean = math.radians(-132 + 4 * p)

        def hand(side, s):
            return V((0.27 * s, -0.47, 0.045)), V((0.9 * s, 0.7, 0.4))

        return spec(hip, lean, hand, _straight_legs(hip, lean, 0.45), lambda side, s: (0, 0, -1))

    def equipment(params, poses):
        c.box("mat", (0, 0.0, -0.006), (0.9, 1.6, 0.014), "pad")

    return motion(pose, equipment, {"anterior_deltoid", "triceps"}, ((3.0, -1.4, 1.35), (0.0, 0.0, 0.45), 45))


# ---------------------------------------------------------------- 어깨
def lateral_raise():
    lean = math.radians(-3)

    def joints(p, side, s):
        u = lerp((0.2 * s, 0.0, -1), (1.0 * s, -0.16, 0.02), p)
        return arm(shoulder_of(STAND, lean, side), u, u + V((0, -0.2, -0.05)))

    def pose(p):
        return spec(STAND, lean, lambda side, s: joints(p, side, s), standing_legs(STAND, lean),
                    lambda side, s: tuple(lerp((-s, 0, 0), (0, 0, -1), p).normalized()))

    def equipment(params, poses):
        mat()
        for side, s in c.SIDES:
            dumbbell(f"db_{side}", [(joints(p, side, s)[0], (0, 1, 0)) for p in params])

    return motion(pose, equipment, {"anterior_deltoid"}, ((1.3, -3.3, 1.5), (0.0, 0.0, 0.91), 39))


def barbell_shoulder_press():
    lean = math.radians(2)

    def bar_point(p):
        k = max(0.0, (p - 0.55) / 0.45)
        return V((0, -0.19 + 0.17 * k * k, 1.43 + 0.52 * p))

    def pose(p):
        def hand(side, s):
            return bar_point(p) + V((0.27 * s, 0, 0)), V((0.55 * s, -0.6, -1.0))

        return spec(STAND, lean, hand, standing_legs(STAND, lean), lambda side, s: (0, -1, 0), scap=V((0, 0, 0.035 * p)))

    def equipment(params, poses):
        mat()
        short_bar([bar_point(p) for p in params], half=0.85, weight=0.15)

    return motion(pose, equipment, {"anterior_deltoid", "triceps"}, ((2.6, -2.7, 1.7), (0.0, -0.05, 1.18), 32))


def _press_joints(p, side, s):
    u = lerp((1.0 * s, -0.3, -0.45), (0.32 * s, -0.08, 1.0), p)
    f = lerp((0.02 * s, -0.08, 1.0), (-0.2 * s, -0.02, 1.0), p)
    return arm(shoulder_of(SEAT_HIP, 0.0, side), u, f)


def _seated_press(equipment_builder, camera):
    def pose(p):
        return spec(SEAT_HIP, 0.0, lambda side, s: _press_joints(p, side, s), seated_legs(SEAT_HIP, 0.0, 0.24, -0.42),
                    lambda side, s: (0, -1, 0), scap=V((0, 0, 0.035 * p)))

    return motion(pose, equipment_builder, {"anterior_deltoid", "triceps"}, camera)


def dumbbell_shoulder_press():
    def equipment(params, poses):
        mat()
        seat()
        for side, s in c.SIDES:
            dumbbell(f"db_{side}", [(_press_joints(p, side, s)[0], (1, 0, 0)) for p in params])

    return _seated_press(equipment, ((1.9, -2.9, 1.6), (0.0, 0.0, 0.93), 36))


def machine_shoulder_press():
    def equipment(params, poses):
        mat()
        seat()
        levers(0.5, 0.42, 1.12, {side: [_press_joints(p, side, s)[0] for p in params] for side, s in c.SIDES})

    return _seated_press(equipment, ((2.3, -2.5, 1.7), (0.0, 0.05, 0.93), 36))


# ---------------------------------------------------------------- 인클라인 프레스
INC_HIP = V((0, 0.0, 0.56))
INC = math.radians(40)


def _incline_grip(p, side, s, wide_bottom, wide_top):
    shoulder = shoulder_of(INC_HIP, INC, side)
    front = V((0, -math.cos(INC), math.sin(INC)))
    up = V((0, math.sin(INC), math.cos(INC)))
    bottom = V((0, shoulder.y, shoulder.z)) + front * 0.2 - up * 0.1
    top = V((0, shoulder.y - 0.02, shoulder.z + 0.575))
    point = bottom.lerp(top, p)
    return V((s * (wide_bottom + (wide_top - wide_bottom) * p), point.y, point.z))


def _incline_press(kind):
    wide = {"barbell": (0.34, 0.34), "dumbbell": (0.36, 0.2), "machine": (0.34, 0.27)}[kind]

    def grip(p, side, s):
        return _incline_grip(p, side, s, *wide)

    def pose(p):
        def hand(side, s):
            return grip(p, side, s), V((1.0 * s, -0.1, -0.7))

        return spec(INC_HIP, INC, hand, seated_legs(INC_HIP, INC, 0.22, -0.52), lambda side, s: (0, -1, 0),
                    scap=V((0, 0, -0.012)))

    def equipment(params, poses):
        mat()
        mid = c.torso_point(INC_HIP, INC, V((0, 0.19, 1.22)))
        c.box("backrest", tuple(mid), (0.28, 0.07, 0.84), "pad", tilt=-INC)
        bench((0, 0.02, 0.43), (0.3, 0.36, 0.07), (0.0, 0.45))
        c.tube("back_support", (0, 0.45, 0.08), tuple(mid + V((0, 0.05, 0))), 0.03)
        if kind == "barbell":
            short_bar([V((0, grip(p, "L", 1).y, grip(p, "L", 1).z)) for p in params], half=0.95, weight=0.17)
            for s in (-1, 1):
                c.tube(f"upright{s}", (0.58 * s, 0.72, 0.03), (0.58 * s, 0.72, 1.35), 0.032)
            c.tube("rack_cross", (-0.58, 0.72, 0.05), (0.58, 0.72, 0.05), 0.028)
        elif kind == "dumbbell":
            for side, s in c.SIDES:
                dumbbell(f"db_{side}", [(grip(p, side, s), (1, 0, 0)) for p in params])
        else:
            levers(0.55, 0.78, 0.95, {side: [grip(p, side, s) for p in params] for side, s in c.SIDES})

    return motion(pose, equipment, {"pectoralis_major", "triceps", "anterior_deltoid"}, ((2.6, -2.0, 1.85), (0.0, 0.06, 0.87), 36))


def incline_barbell_press():
    return _incline_press("barbell")


def incline_dumbbell_press():
    return _incline_press("dumbbell")


def incline_machine_press():
    return _incline_press("machine")


MOTIONS = {
    "pec-deck-fly": pec_deck_fly,
    "cable-fly": cable_fly,
    "push-up": push_up,
    "incline-push-up": incline_push_up,
    "pike-push-up": pike_push_up,
    "lateral-raise": lateral_raise,
    "barbell-shoulder-press": barbell_shoulder_press,
    "dumbbell-shoulder-press": dumbbell_shoulder_press,
    "machine-shoulder-press": machine_shoulder_press,
    "incline-barbell-press": incline_barbell_press,
    "incline-dumbbell-press": incline_dumbbell_press,
    "incline-machine-press": incline_machine_press,
    "reverse-pec-deck": reverse_pec_deck,
}
