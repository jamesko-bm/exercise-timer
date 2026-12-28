"""하체 머신·등 동작 10종. build_motion.py 가 읽는다. 표기법은 motions_arms.py 참고."""
import math

import real as c
from common import V
from motions_arms import ANKLE_Z, STAND, arm, bench, dumbbell, mat, motion, planted, short_bar, shoulder_of, spec

LEG_CAM = ((3.2, -1.8, 1.45), (0.0, -0.05, 0.75), 40)


def lerp(a, b, p):
    return V(a).lerp(V(b), p)


def joint_of(hip, lean, side):
    return c.torso_point(hip, lean, c.BODY.joints[side]["hip"])


def foot_len():
    j = c.BODY.joints["L"]
    return (j["toe"] - j["ankle"]).length


# ---------------------------------------------------------------- 종아리
def _calf_foot(toe, p):
    """발가락 위치를 고정하고 뒤꿈치를 내렸다(p=0) 올린다(p=1)."""
    direction = lerp((0.1, -1.0, -0.12), (0.1, -0.55, -0.83), p).normalized()
    return toe - direction * foot_len(), direction


def standing_calf_raise():
    lean = math.radians(-2)

    def body(p):
        ankle, _ = _calf_foot(V((0.13, -0.15, 0.115)), p)
        return V((0, ankle.y - 0.004, ankle.z + 0.79))

    def hands(p, side, s):
        return arm(shoulder_of(body(p), lean, side), (0.12 * s, 0, -1), (0.06 * s, -0.04, -1))

    def pose(p):
        hip = body(p)

        def leg(side, s):
            ankle, direction = _calf_foot(V((0.13 * s, -0.15, 0.115)), p)
            knee, ankle = c.planted_leg(hip, lean, side, tuple(ankle), (0.1 * s, -1, 0.1))
            return knee, ankle, V((direction.x * s, direction.y, direction.z))

        return spec(hip, lean, lambda side, s: hands(p, side, s), leg, lambda side, s: (-s, 0, 0))

    def equipment(params, poses):
        mat()
        c.box("block", (0, -0.16, 0.05), (0.55, 0.14, 0.1), "plate")
        for side, s in c.SIDES:
            dumbbell(f"db_{side}", [(hands(p, side, s)[0], (0, 1, 0)) for p in params])

    return motion(pose, equipment, {"calves"}, ((3.3, 0.5, 1.3), (0.0, -0.05, 0.93), 35))


def seated_calf_raise():
    hip, lean = V((0, 0.1, 0.57)), math.radians(-3)

    def knee_of(p, side, s):
        ankle, direction = _calf_foot(V((0.13 * s, -0.5, 0.115)), p)
        knee, ankle = c.planted_leg(hip, lean, side, tuple(ankle), (0.1 * s, -1, 1))
        return knee, ankle, V((direction.x * s, direction.y, direction.z))

    def pad_point(p):
        knee = knee_of(p, "L", 1)[0]
        return V((0, knee.y + 0.06, knee.z + 0.085))

    def pose(p):
        def hand(side, s):
            return pad_point(p) + V((0.2 * s, 0.03, 0.03)), V((1.0 * s, 0.2, -0.2))

        return spec(hip, lean, hand, lambda side, s: knee_of(p, side, s), lambda side, s: (0, 0, -1))

    def equipment(params, poses):
        mat()
        c.box("block", (0, -0.51, 0.05), (0.55, 0.14, 0.1), "plate")
        bench((0, 0.14, 0.455), (0.34, 0.34, 0.07), (0.16,))
        pads = [pad_point(p) for p in params]
        c.stretch_tube("knee_pad", [(b + V((-0.24, 0, 0)), b + V((0.24, 0, 0))) for b in pads], 0.05, "pad")
        pivot = V((0, -0.92, 0.3))
        c.stretch_tube("lever", [(pivot, b + V((0, -0.05, 0.02))) for b in pads], 0.025, "frame")
        c.tube("pivot_post", (0, -0.92, 0.04), tuple(pivot), 0.04)
        c.tube("pivot_foot", (-0.3, -0.92, 0.035), (0.3, -0.92, 0.035), 0.03)

    return motion(pose, equipment, {"calves"}, ((2.9, -1.3, 1.25), (0.0, -0.32, 0.66), 39))


# ---------------------------------------------------------------- 레그 컬
def seated_leg_curl():
    hip, lean = V((0, 0.1, 0.66)), math.radians(14)

    def limb(p, side, s):
        phi = math.radians(8 + 96 * p)
        knee = joint_of(hip, lean, side) + V((0.02 * s, -1, 0.02)).normalized() * c.BODY.thigh
        down = V((0, -math.cos(phi), -math.sin(phi)))
        return knee, knee + down * c.BODY.shin, V((0.1 * s, -math.sin(phi), math.cos(phi)))

    def pose(p):
        def hand(side, s):
            return V((0.27 * s, 0.02, 0.62)), V((0.6 * s, 1.0, 0.1))

        return spec(hip, lean, hand, lambda side, s: limb(p, side, s), lambda side, s: (-s, 0, 0))

    def equipment(params, poses):
        mat()
        bench((0, 0.08, 0.545), (0.36, 0.42, 0.07), (0.16,))
        mid = c.torso_point(hip, lean, V((0, 0.19, 1.2)))
        c.box("backrest", tuple(mid), (0.3, 0.07, 0.7), "pad", tilt=-lean)
        c.tube("back_support", (0, mid.y + 0.1, 0.04), (0, mid.y + 0.05, mid.z), 0.03)
        knee = limb(0, "L", 1)[0]
        c.tube("thigh_pad", (-0.22, knee.y + 0.08, knee.z + 0.11), (0.22, knee.y + 0.08, knee.z + 0.11), 0.05, "pad")
        rollers = []
        for p in params:
            k, ankle, _ = limb(p, "L", 1)
            phi = math.radians(8 + 96 * p)
            rollers.append(V((0, ankle.y, ankle.z)) + V((0, math.sin(phi), -math.cos(phi))) * 0.085)
        c.stretch_tube("roller", [(r + V((-0.22, 0, 0)), r + V((0.22, 0, 0))) for r in rollers], 0.05, "pad")
        c.stretch_tube("lever", [(V((0.25, knee.y, knee.z)), r + V((0.25, 0, 0))) for r in rollers], 0.022, "frame")
        c.tube("pivot", (0.2, knee.y, knee.z), (0.3, knee.y, knee.z), 0.035, "chrome")
        c.tube("pivot_post", (0.3, knee.y, 0.04), (0.3, knee.y, knee.z), 0.03)

    return motion(pose, equipment, {"hamstrings"}, ((3.0, -1.6, 1.35), (0.0, -0.2, 0.68), 42))


# ---------------------------------------------------------------- 레그 프레스
def leg_press():
    hip, lean = V((0, 0.34, 0.42)), math.radians(46)
    push = V((0, -math.cos(math.radians(40)), math.sin(math.radians(40))))
    face = V((0, -push.z, -push.y))  # 발바닥 위쪽(발끝 방향)

    def ankle_of(p, side, s):
        start = joint_of(hip, lean, side)
        return start + push * (0.50 + 0.27 * p) + V((0.05 * s, 0, 0))

    def pose(p):
        def hand(side, s):
            return V((0.27 * s, 0.3, 0.38)), V((0.7 * s, 1.0, 0.2))

        def leg(side, s):
            knee, ankle = c.planted_leg(hip, lean, side, tuple(ankle_of(p, side, s)), (0.12 * s, 0.4, 1.0))
            return knee, ankle, face + push * 0.05

        return spec(hip, lean, hand, leg, lambda side, s: (-s, 0, 0))

    def equipment(params, poses):
        c.box("mat", (0, -0.1, -0.006), (1.1, 1.9, 0.014), "pad")
        base = [ankle_of(p, "L", 1) for p in params]
        centers = [V((0, a.y, a.z)) + push * 0.1 + face * 0.08 for a in base]
        plate = c.box("platform", tuple(centers[0]), (0.66, 0.06, 0.46), "plate", tilt=math.radians(50))
        c.follow(plate, [q - centers[0] for q in centers])
        for x in (-0.36, 0.36):
            start = centers[0] - push * 0.25
            c.tube(f"rail{x}", (x, start.y, start.z - 0.14), (x, start.y + push.y * 0.85, start.z - 0.14 + push.z * 0.85), 0.03, "chrome")
            c.tube(f"rail_leg{x}", (x, start.y + push.y * 0.7, 0.04), (x, start.y + push.y * 0.7, start.z - 0.14 + push.z * 0.7), 0.03)
            c.tube(f"base{x}", (x, -1.0, 0.035), (x, 0.8, 0.035), 0.035)
        bench((0, 0.42, 0.30), (0.4, 0.34, 0.08), (0.44,))
        mid = c.torso_point(hip, lean, V((0, 0.19, 1.2)))
        c.box("backrest", tuple(mid), (0.36, 0.08, 0.8), "pad", tilt=-lean)
        c.tube("back_support", (0, mid.y + 0.06, 0.04), (0, mid.y + 0.04, mid.z - 0.04), 0.035)

    return motion(pose, equipment, {"quadriceps", "gluteus", "hamstrings"}, ((3.2, -1.5, 1.6), (0.0, -0.05, 0.68), 40))


# ---------------------------------------------------------------- 런지·힌지
def bulgarian_split_squat():
    def pose(p):
        hip = lerp((0, 0.05, 0.81), (0, 0.09, 0.53), p)
        lean = math.radians(-6 - 8 * p)

        def hand(side, s):
            return c.torso_point(hip, lean, V((0.175 * s, -0.015, 0.99))), V((1.0 * s, 0.35, 0.0))

        def leg(side, s):
            if side == "L":
                return planted(hip, lean, side, (0.11, -0.27, ANKLE_Z), (0.1, -1, 0.1), (0.2, -1, -0.45))
            return planted(hip, lean, side, (-0.11, 0.56, 0.545), (-0.05, -0.6, -1), (0.0, 0.85, -0.5))

        return spec(hip, lean, hand, leg, lambda side, s: (-s, 0, 0))

    def equipment(params, poses):
        c.box("mat", (0, 0.1, -0.006), (1.0, 1.6, 0.014), "pad")
        bench((0, 0.66, 0.425), (0.9, 0.28, 0.07), ())
        for x in (-0.38, 0.38):
            c.tube(f"leg{x}", (x, 0.66, 0.04), (x, 0.66, 0.4), 0.035)
            c.tube(f"foot{x}", (x, 0.46, 0.035), (x, 0.86, 0.035), 0.03)

    return motion(pose, equipment, {"quadriceps", "gluteus", "hamstrings"}, ((3.6, -1.4, 1.35), (0.0, 0.2, 0.74), 40))


def stiff_leg_deadlift():
    reach = 0.585

    def body_line(p):
        return lerp((0, 0.2, 0.84), (0, 0.0, 0.875), p), math.radians(-86 + 84 * p)

    def bar_point(p):
        hip, lean = body_line(p)
        shoulder = shoulder_of(hip, lean, "L")
        y = -0.12 - 0.02 * p
        drop = math.sqrt(max(reach ** 2 - (y - shoulder.y) ** 2, 0.04))
        return V((0, y, max(shoulder.z - drop, 0.17)))

    def pose(p):
        hip, lean = body_line(p)

        def hand(side, s):
            return bar_point(p) + V((0.23 * s, 0, 0)), V((1.0 * s, 0.3, 0.0))

        def leg(side, s):
            return planted(hip, lean, side, (0.11 * s, 0.01, ANKLE_Z), (0.1 * s, -1, 0.1), (0.2 * s, -1, -0.45))

        return spec(hip, lean, hand, leg, lambda side, s: (0, 1, 0))

    def equipment(params, poses):
        c.box("mat", (0, -0.05, -0.006), (2.1, 0.9, 0.014), "pad")
        short_bar([bar_point(p) for p in params], half=0.95, weight=0.17)

    return motion(pose, equipment, {"hamstrings", "gluteus"}, ((3.4, -2.0, 1.4), (0.0, -0.02, 0.78), 39))


# ---------------------------------------------------------------- 엉덩이
def _supine(shoulder, deg):
    """어깨를 고정하고 몸통 각도(90=수평, 머리 +Y)로 골반 위치를 구한다."""
    a = math.radians(deg)
    return V((0, shoulder.y - 0.505 * math.sin(a), shoulder.z - 0.505 * math.cos(a))), a


def hip_thrust():
    shoulder = V((0, 0.36, 0.565))

    def body(p):
        return _supine(shoulder, 43 + 49 * p)

    def bar_point(p):
        hip, lean = body(p)
        return hip + V((0, -math.cos(lean), math.sin(lean))) * 0.145

    def pose(p):
        hip, lean = body(p)

        def hand(side, s):
            return bar_point(p) + V((0.32 * s, 0, 0)), V((1.0 * s, 0.4, -0.3))

        def leg(side, s):
            return planted(hip, lean, side, (0.17 * s, -0.58, ANKLE_Z), (0.15 * s, -0.2, 1), (0.2 * s, -1, -0.45))

        return spec(hip, lean, hand, leg, lambda side, s: (0, -1, 0))

    def equipment(params, poses):
        c.box("mat", (0, -0.1, -0.006), (2.1, 1.3, 0.014), "pad")
        bench((0, 0.47, 0.41), (1.0, 0.28, 0.07), ())
        for x in (-0.42, 0.42):
            c.tube(f"leg{x}", (x, 0.47, 0.04), (x, 0.47, 0.38), 0.035)
            c.tube(f"foot{x}", (x, 0.3, 0.035), (x, 0.66, 0.035), 0.03)
        short_bar([bar_point(p) for p in params], half=0.95, weight=0.17)

    return motion(pose, equipment, {"gluteus", "hamstrings"}, ((3.3, -1.7, 1.35), (0.0, -0.05, 0.45), 40))


def glute_bridge():
    shoulder = V((0, 0.36, 0.125))

    def pose(p):
        hip, lean = _supine(shoulder, 88 + 29 * p)

        def hand(side, s):
            return V((0.29 * s, -0.17, 0.04)), V((1.0 * s, 0.1, 0.4))

        def leg(side, s):
            return planted(hip, lean, side, (0.14 * s, -0.56, ANKLE_Z), (0.1 * s, -0.2, 1), (0.2 * s, -1, -0.45))

        return spec(hip, lean, hand, leg, lambda side, s: (0, 0, -1))

    def equipment(params, poses):
        c.box("mat", (0, 0.0, -0.006), (0.9, 1.8, 0.014), "pad")

    return motion(pose, equipment, {"gluteus", "hamstrings"}, ((2.9, -1.4, 1.3), (0.0, -0.05, 0.25), 45))


# ---------------------------------------------------------------- 등
def assisted_pull_up():
    bar = V((0, 0.0, 2.25))

    def body(p):
        return lerp((0, -0.04, 1.215), (0, -0.005, 1.63), p), math.radians(5 + 15 * p)

    def limb(p, side, s):
        hip, lean = body(p)
        knee = joint_of(hip, lean, side) + V((0.0, -0.12, -1)).normalized() * c.BODY.thigh
        ankle = knee + V((-0.02 * s, 1.0, -0.06)).normalized() * c.BODY.shin
        return knee, ankle, V((0, 0.6, -0.8))

    def pose(p):
        hip, lean = body(p)

        def hand(side, s):
            return bar + V((0.37 * s, 0, 0)), V((1.0 * s, -0.25, -0.45))

        return spec(hip, lean, hand, lambda side, s: limb(p, side, s), lambda side, s: (0, -1, 0),
                    scap=V((0, -0.015 + 0.035 * p, 0.04 - 0.065 * p)))

    def equipment(params, poses):
        c.tube("bar", (-0.66, bar.y, bar.z), (0.66, bar.y, bar.z), 0.016, "chrome")
        for s in (-1, 1):
            c.tube(f"post{s}", (0.66 * s, 0.0, 0.03), (0.66 * s, 0.0, bar.z + 0.06), 0.038)
            c.tube(f"foot{s}", (0.66 * s, -0.55, 0.03), (0.66 * s, 0.55, 0.03), 0.035)
        c.tube("rear_cross", (-0.66, 0.0, 0.10), (0.66, 0.0, 0.10), 0.025)
        pads = []
        for p in params:
            knee = limb(p, "L", 1)[0]
            pads.append(V((0, knee.y + 0.07, knee.z - 0.115)))
        c.stretch_tube("pad", [(b + V((-0.25, 0, 0)), b + V((0.25, 0, 0))) for b in pads], 0.055, "pad")
        column_y = 0.55
        c.tube("pad_column", (0, column_y, 0.1), (0, column_y, 1.5), 0.035)
        c.stretch_tube("pad_arm", [(V((0, column_y, b.z - 0.02)), b) for b in pads], 0.028, "frame")

    return motion(pose, equipment, {"latissimus_dorsi", "biceps"}, ((2.3, 3.1, 1.75), (0.0, 0.0, 1.3), 29))


def back_extension():
    slope = V((0, -math.cos(math.radians(45)), math.sin(math.radians(45))))
    ankle = V((0, 0.5, 0.33))
    hip = ankle + slope * 0.80
    under = V((0, -slope.z, slope.y))  # 다리 아래쪽

    def pose(p):
        lean = math.radians(-132 + 87 * p)

        def hand(side, s):
            return c.torso_point(hip, lean, V((-0.06 * s, -0.15, 1.3))), V((1.0 * s, -0.2, -0.4))

        def leg(side, s):
            return planted(hip, lean, side, (0.1 * s, ankle.y, ankle.z), (0.05 * s, -0.6, -0.6), (0.1 * s, -0.7, -0.7))

        return spec(hip, lean, hand, leg, lambda side, s: (0, 1, 0))

    def equipment(params, poses):
        c.box("mat", (0, 0.0, -0.006), (0.9, 1.7, 0.014), "pad")
        pad = hip - slope * 0.2 + under * 0.135
        c.box("hip_pad", tuple(pad), (0.42, 0.26, 0.08), "pad", tilt=math.radians(-45))
        c.tube("pad_post", (0, pad.y, 0.04), (0, pad.y, pad.z - 0.04), 0.04)
        c.tube("ankle_pad", (-0.22, ankle.y + 0.04, ankle.z + 0.085), (0.22, ankle.y + 0.04, ankle.z + 0.085), 0.045, "pad")
        c.box("foot_plate", (0, ankle.y + 0.06, ankle.z - 0.11), (0.4, 0.2, 0.05), "plate", tilt=math.radians(45))
        c.tube("rear_post", (0, ankle.y + 0.1, 0.04), (0, ankle.y + 0.1, ankle.z - 0.1), 0.035)
        c.tube("spine_bar", (0, ankle.y + 0.1, 0.12), (0, pad.y, pad.z - 0.12), 0.035)
        for y in (pad.y, ankle.y + 0.1):
            c.tube(f"base{y}", (-0.3, y, 0.035), (0.3, y, 0.035), 0.032)

    return motion(pose, equipment, {"gluteus", "hamstrings"}, ((3.2, -1.3, 1.4), (0.0, -0.1, 0.8), 41))


MOTIONS = {
    "standing-calf-raise": standing_calf_raise,
    "seated-calf-raise": seated_calf_raise,
    "seated-leg-curl": seated_leg_curl,
    "leg-press": leg_press,
    "bulgarian-split-squat": bulgarian_split_squat,
    "stiff-leg-deadlift": stiff_leg_deadlift,
    "hip-thrust": hip_thrust,
    "glute-bridge": glute_bridge,
    "assisted-pull-up": assisted_pull_up,
    "back-extension": back_extension,
}
