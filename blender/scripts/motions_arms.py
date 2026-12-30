"""팔 동작 14종(컬·삼두). build_motion.py 가 읽는다.

각 함수는 pose/equipment/targets/camera/clear_of 를 돌려준다. 좌표: -Y 앞, +Z 위.
팔은 위팔 방향 u 와 아래팔 방향 f 로 적고, 손 위치와 팔꿈치 방향을 거기서 계산한다.
"""
import math

import real as c
from common import V

ANKLE_Z = 0.081
STAND = V((0, 0.0, 0.875))
UPPER, FORE = 0.279, 0.318  # 위팔, 아래팔+손(그립 중심까지)


def shoulder_of(hip, lean, side):
    return c.torso_point(hip, lean, c.BODY.joints[side]["shoulder"])


def swing(deg):
    """아래(0°)에서 앞(90°)을 거쳐 위(180°)로 가는 방향."""
    a = math.radians(deg)
    return V((0, -math.sin(a), -math.cos(a)))


def arm(shoulder, u, f):
    """(그립 위치, 팔꿈치 방향)."""
    elbow = shoulder + V(u).normalized() * UPPER
    grip = elbow + V(f).normalized() * FORE
    pole = elbow - (shoulder + grip) / 2
    return grip, pole if pole.length > 0.02 else V((0, 1, 0))


def dumbbell(name, ends):
    """ends: 프레임별 (중심, 손잡이 방향)."""
    pts = [(V(g), V(h).normalized()) for g, h in ends]
    c.stretch_tube(name, [(g - h * 0.085, g + h * 0.085) for g, h in pts], 0.012, "chrome")
    for k in (-1, 1):
        c.stretch_tube(f"{name}_w{k}", [(g + h * 0.06 * k, g + h * 0.105 * k) for g, h in pts], 0.052, "plate")


def short_bar(points, half=0.55, weight=0.11):
    c.stretch_tube("bar", [(b + V((-half, 0, 0)), b + V((half, 0, 0))) for b in points], 0.013, "chrome")
    for s in (-1, 1):
        x = half - 0.09
        c.stretch_tube(f"plate{s}", [(b + V((s * x, 0, 0)), b + V((s * (x + 0.05), 0, 0))) for b in points], weight, "plate")


def cable(points, pulley, handle_half=0.24):
    """손잡이 바 + 도르래까지의 줄 + 기둥."""
    pulley = V(pulley)
    c.stretch_tube("handle", [(b + V((-handle_half, 0, 0)), b + V((handle_half, 0, 0))) for b in points], 0.014, "chrome")
    c.stretch_tube("cable", [(b, pulley) for b in points], 0.005)
    y = pulley.y - 0.14
    for x in (-0.22, 0.22):
        c.tube(f"column{x}", (x, y, 0.04), (x, y, 2.2), 0.035)
    c.tube("top_cross", (-0.22, y, 2.2), (0.22, y, 2.2), 0.03)
    c.tube("base", (-0.34, y, 0.04), (0.34, y, 0.04), 0.035)
    c.tube("pulley_arm", (0, y, pulley.z), pulley, 0.02)
    c.tube("pulley", pulley + V((-0.02, 0, 0)), pulley + V((0.02, 0, 0)), 0.05, "chrome")


def mat():
    c.box("mat", (0, -0.05, -0.006), (1.1, 1.0, 0.014), "pad")


def bench(center, size, legs_y):
    c.box("bench", center, size, "pad")
    top = center[2] - size[2] / 2
    for y in legs_y:
        c.tube(f"bench_leg{y}", (center[0], y, 0.04), (center[0], y, top), 0.035)
        c.tube(f"bench_foot{y}", (center[0] - 0.2, y, 0.035), (center[0] + 0.2, y, 0.035), 0.03)


def planted(hip, lean, side, ankle, pole, foot):
    knee, ankle = c.planted_leg(hip, lean, side, ankle, pole)
    return knee, ankle, V(foot)


def standing_legs(hip, lean, width=0.12):
    def leg(side, s):
        return planted(hip, lean, side, (width * s, 0.004, ANKLE_Z), (0.2 * s, -1, 0.1), (0.24 * s, -1, -0.45))

    return leg


def seated_legs(hip, lean, ankle_x, ankle_y):
    def leg(side, s):
        return planted(hip, lean, side, (ankle_x * s, ankle_y, ANKLE_Z), (0.35 * s, -0.5, 1), (0.25 * s, -1, -0.45))

    return leg


def spec(hip, lean, hand, leg, palm, **extra):
    return {"hip": hip, "lean": lean, "hand": hand, "leg": leg, "palm": palm, **extra}


def motion(pose, equipment, targets, camera, clear_of=()):
    return dict(pose=pose, equipment=equipment, targets=set(targets), camera=camera, clear_of=list(clear_of))


STAND_CAMERA = ((2.5, -2.6, 1.45), (0.0, -0.08, 0.90), 40)


# ---------------------------------------------------------------- 서서 하는 컬
def _standing_curl(kind):
    lean = math.radians(-1)

    def angle(p):
        return 3 + 143 * p

    def joints(p, side, s):
        grip, pole = arm(shoulder_of(STAND, lean, side), (0.07 * s, -0.04 - 0.08 * p, -1), swing(angle(p)) + V((0.03 * s, 0, 0)))
        return grip + V((0, 0, -0.012 * max(0.0, 1 - p) ** 2)), pole  # 아래에서는 팔꿈치를 다 편다

    def palm_of(p, s):
        a = math.radians(angle(p))
        return (-s, 0, 0) if kind == "hammer" else (0, -math.cos(a), math.sin(a))

    def pose(p):
        return spec(STAND, lean, lambda side, s: joints(p, side, s), standing_legs(STAND, lean), lambda side, s: palm_of(p, s))

    def equipment(params, poses):
        mat()
        if kind in ("barbell", "cable"):
            points = [V((0, joints(p, "L", 1)[0].y, joints(p, "L", 1)[0].z)) for p in params]
            if kind == "barbell":
                short_bar(points, half=0.62, weight=0.13)
            else:
                cable(points, (0, -0.72, 0.16))
            return
        for side, s in c.SIDES:
            ends = []
            for p in params:
                a = math.radians(angle(p))
                axis = (0, -math.cos(a), math.sin(a)) if kind == "hammer" else (1, 0, 0)
                ends.append((joints(p, side, s)[0], axis))
            dumbbell(f"db_{side}", ends)

    return motion(pose, equipment, {"biceps"}, STAND_CAMERA)


def barbell_curl():
    return _standing_curl("barbell")


def dumbbell_curl():
    return _standing_curl("dumbbell")


def hammer_curl():
    return _standing_curl("hammer")


def cable_curl():
    return _standing_curl("cable")


# ---------------------------------------------------------------- 앉거나 기대어 하는 컬
def incline_dumbbell_curl():
    hip, lean = V((0, 0.0, 0.56)), math.radians(36)

    def joints(p, side, s):
        return arm(shoulder_of(hip, lean, side), (0.24 * s, 0.02, -1), swing(6 + 122 * p) + V((0.05 * s, 0, 0)))

    def palm_of(p):
        a = math.radians(6 + 122 * p)
        return (0, -math.cos(a), math.sin(a))

    def pose(p):
        return spec(hip, lean, lambda side, s: joints(p, side, s), seated_legs(hip, lean, 0.2, -0.52), lambda side, s: palm_of(p))

    def equipment(params, poses):
        mat()
        mid = c.torso_point(hip, lean, V((0, 0.19, 1.22)))
        c.box("backrest", tuple(mid), (0.28, 0.07, 0.82), "pad", tilt=-lean)
        bench((0, 0.02, 0.43), (0.3, 0.36, 0.07), (0.0, 0.42))
        c.tube("back_support", (0, 0.42, 0.08), tuple(mid + V((0, 0.05, 0))), 0.03)
        for side, s in c.SIDES:
            dumbbell(f"db_{side}", [(joints(p, side, s)[0], (1, 0, 0)) for p in params])

    return motion(pose, equipment, {"biceps"}, ((2.6, -1.9, 1.5), (0.0, -0.02, 0.74), 41))


def preacher_curl():
    hip, lean = V((0, 0.12, 0.56)), math.radians(-14)
    u = V((0, -0.72, -0.70)).normalized()

    def joints(p, side, s):
        return arm(shoulder_of(hip, lean, side), u + V((0.02 * s, 0, 0)), swing(52 + 82 * p))

    def palm_of(p):
        a = math.radians(52 + 82 * p)
        return (0, -math.cos(a), math.sin(a))

    def pose(p):
        return spec(hip, lean, lambda side, s: joints(p, side, s), seated_legs(hip, lean, 0.17, -0.34), lambda side, s: palm_of(p))

    def equipment(params, poses):
        mat()
        mid = shoulder_of(hip, lean, "L") + u * 0.19
        center = V((0, mid.y, mid.z)) + V((0, 0.70, -0.72)) * 0.095
        c.box("pad_arm", tuple(center), (0.56, 0.30, 0.06), "pad", tilt=math.radians(44))
        c.tube("pad_post", (0, center.y - 0.04, 0.04), (0, center.y - 0.01, center.z - 0.04), 0.035)
        c.tube("pad_base", (-0.3, center.y - 0.04, 0.035), (0.3, center.y - 0.04, 0.035), 0.03)
        bench((0, 0.14, 0.44), (0.3, 0.32, 0.07), (0.14,))
        short_bar([V((0, joints(p, "L", 1)[0].y, joints(p, "L", 1)[0].z)) for p in params], half=0.5, weight=0.1)

    return motion(pose, equipment, {"biceps"}, ((2.5, -2.0, 1.4), (0.0, -0.15, 0.72), 42))


def concentration_curl():
    """왼팔만. 팔꿈치를 왼쪽 허벅지 안쪽에 댄다."""
    hip, lean = V((0, 0.14, 0.55)), math.radians(-32)

    def angle(p):
        return 10 + 112 * p

    def joints(p, side, s):
        if side == "L":
            return arm(shoulder_of(hip, lean, side), (0.04, -0.06, -1), swing(angle(p)) + V((-0.3, 0, 0)))
        return V((-0.25, -0.17, 0.62)), V((-1, 0.3, 0))

    def palm(p, side):
        a = math.radians(angle(p))
        return (0, -math.cos(a), math.sin(a)) if side == "L" else (0, 0, -1)

    def pose(p):
        return spec(hip, lean, lambda side, s: joints(p, side, s), seated_legs(hip, lean, 0.36, -0.27), lambda side, s: palm(p, side))

    def equipment(params, poses):
        mat()
        bench((0, 0.2, 0.44), (0.34, 0.5, 0.07), (0.05, 0.38))
        dumbbell("db_L", [(joints(p, "L", 1)[0], (1, 0, 0)) for p in params])

    return motion(pose, equipment, {"biceps"}, ((1.5, -3.0, 1.5), (0.0, -0.05, 0.72), 42))


# ---------------------------------------------------------------- 삼두
def cable_pushdown():
    lean = math.radians(-8)

    def angle(p):
        return 108 - 96 * p

    def joints(p, side, s):
        return arm(shoulder_of(STAND, lean, side), (0.04 * s, -0.02, -1), swing(angle(p)) + V((-0.04 * s, 0, 0)))

    def palm_of(p):
        a = math.radians(angle(p))
        return (0, math.cos(a), -math.sin(a))

    def pose(p):
        return spec(STAND, lean, lambda side, s: joints(p, side, s), standing_legs(STAND, lean), lambda side, s: palm_of(p))

    def equipment(params, poses):
        mat()
        cable([V((0, joints(p, "L", 1)[0].y, joints(p, "L", 1)[0].z)) for p in params], (0, -0.5, 2.05))

    return motion(pose, equipment, {"triceps"}, ((2.7, -2.2, 1.55), (0.0, -0.2, 1.08), 40))


def overhead_triceps_extension():
    lean = math.radians(1)

    def joints(p, side, s):
        down, up = V((-0.34 * s, 0.78, -0.52)), V((-0.34 * s, -0.04, 0.94))
        return arm(shoulder_of(STAND, lean, side), (0.14 * s, -0.12, 1), down.lerp(up, p))

    def pose(p):
        return spec(STAND, lean, lambda side, s: joints(p, side, s), standing_legs(STAND, lean), lambda side, s: (-s, 0, 0),
                    scap=V((0, 0, 0.03)))

    def equipment(params, poses):
        mat()
        ends = []
        for p in params:
            left, right = joints(p, "L", 1)[0], joints(p, "R", -1)[0]
            f = V((0, 0.78, -0.52)).lerp(V((0, -0.04, 0.94)), p).normalized()
            ends.append(((left + right) / 2 + f * 0.03, f))
        dumbbell("db", ends)

    return motion(pose, equipment, {"triceps"}, ((2.6, 1.9, 1.7), (0.0, 0.05, 1.19), 32))


LIE_HIP = V((0, 0.0, 0.578))
LIE = math.radians(90)  # 머리가 +Y, 가슴이 위


def _lying_legs(side, s):
    return planted(LIE_HIP, LIE, side, (0.25 * s, -0.43, ANKLE_Z), (0.25 * s, -0.2, 1), (0.3 * s, -1, -0.45))


def _flat_bench():
    mat()
    bench((0, 0.40, 0.425), (0.30, 1.18, 0.07), (-0.05, 0.85))


def lying_triceps_extension():
    def joints(p, side, s):
        f = V((-0.05 * s, 0.95, -0.3)).lerp(V((-0.05 * s, -0.06, 1)), p)
        return arm(shoulder_of(LIE_HIP, LIE, side), (0.03 * s, 0.22, 1), f)

    def pose(p):
        f = V((0, 0.95, -0.3)).lerp(V((0, -0.06, 1)), p).normalized()
        return spec(LIE_HIP, LIE, lambda side, s: joints(p, side, s), _lying_legs, lambda side, s: (0, -f.z, f.y))

    def equipment(params, poses):
        _flat_bench()
        short_bar([V((0, joints(p, "L", 1)[0].y, joints(p, "L", 1)[0].z)) for p in params], half=0.52, weight=0.11)

    return motion(pose, equipment, {"triceps"}, ((2.3, -1.4, 1.75), (0.0, 0.42, 0.68), 44))


def close_grip_bench_press():
    def bar_point(p):
        return V((0, 0.36, 0.76)).lerp(V((0, 0.47, 1.14)), p)

    def pose(p):
        def hand(side, s):
            return bar_point(p) + V((0.17 * s, 0, 0)), V((0.5 * s, -1.0, -0.55))

        return spec(LIE_HIP, LIE, hand, _lying_legs, lambda side, s: (0, -1, 0), scap=V((0, 0, -0.015)))

    def equipment(params, poses):
        _flat_bench()
        short_bar([bar_point(p) for p in params], half=0.98, weight=0.17)
        for s in (-1, 1):
            c.tube(f"upright{s}", (0.56 * s, 0.72, 0.03), (0.56 * s, 0.72, 1.12), 0.032)
        c.tube("rack_cross", (-0.56, 0.90, 0.03), (0.56, 0.90, 0.03), 0.028)

    return motion(pose, equipment, {"triceps", "pectoralis_major"}, ((2.1, -1.75, 2.05), (0.0, 0.30, 0.70), 40))


def dumbbell_kickback():
    """왼팔. 오른손은 벤치를 짚는다."""
    hip, lean = V((0, 0.16, 0.80)), math.radians(-66)
    back = V((0, 0.913, -0.407))  # 몸통을 따라 뒤로

    def joints(p, side, s):
        if side == "L":
            f = V((0, -0.05, -1)).lerp(back, p)
            return arm(shoulder_of(hip, lean, side), back + V((0.16, 0, 0)), f)
        return V((-0.22, -0.40, 0.52)), V((-0.4, 1, 0))

    def pose(p):
        def leg(side, s):
            return planted(hip, lean, side, (0.13 * s, -0.12 if side == "L" else 0.22, ANKLE_Z), (0.2 * s, -1, 0.1),
                           (0.24 * s, -1, -0.45))

        return spec(hip, lean, lambda side, s: joints(p, side, s), leg,
                    lambda side, s: (1, 0, 0) if side == "R" and False else ((-1, 0, 0) if side == "L" else (0, 0, -1)))

    def equipment(params, poses):
        mat()
        bench((-0.27, -0.46, 0.455), (0.24, 0.46, 0.07), (-0.62, -0.30))
        dumbbell("db_L", [(joints(p, "L", 1)[0], (0, -1, 0) if p < 0.5 else (0, -0.4, -0.9)) for p in params])

    return motion(pose, equipment, {"triceps"}, ((3.0, -1.3, 1.5), (0.0, -0.05, 0.72), 45))


def bench_dips():
    def pose(p):
        # p=0 내려간 자세, p=1 팔을 편 자세
        hip = V((0, -0.06, 0.27)).lerp(V((0, -0.03, 0.55)), p)
        lean = math.radians(-4)

        def hand(side, s):
            return V((0.23 * s, 0.14, 0.475)), V((0.2 * s, 1.0, 0.15))

        def leg(side, s):
            return planted(hip, lean, side, (0.11 * s, -0.76, ANKLE_Z), (0.1 * s, -0.3, 1), (0.15 * s, -0.5, 0.85))

        return spec(hip, lean, hand, leg, lambda side, s: (0, 0, -1))

    def equipment(params, poses):
        c.box("mat", (0, -0.35, -0.006), (1.0, 1.3, 0.014), "pad")
        c.box("bench", (0, 0.27, 0.43), (1.0, 0.3, 0.07), "pad")
        for x in (-0.42, 0.42):
            c.tube(f"bench_leg{x}", (x, 0.27, 0.04), (x, 0.27, 0.4), 0.035)
            c.tube(f"bench_foot{x}", (x, 0.08, 0.035), (x, 0.46, 0.035), 0.03)

    return motion(pose, equipment, {"triceps", "anterior_deltoid"}, ((3.0, -1.6, 1.35), (0.0, -0.22, 0.6), 42))


def parallel_bar_dips():
    bar_z = 1.18

    def pose(p):
        hip = V((0, 0.05, 0.96)).lerp(V((0, 0.01, 1.255)), p)
        lean = math.radians(-24 + 18 * p)

        def hand(side, s):
            return V((0.28 * s, -0.02, bar_z)), V((0.35 * s, 1.0, 0.1))

        def leg(side, s):
            joint = c.torso_point(hip, lean, c.BODY.joints[side]["hip"])
            knee = joint + V((0.0, -0.06, -1)).normalized() * c.BODY.thigh
            ankle = knee + V((-0.05 * s, 0.85, -0.52)).normalized() * c.BODY.shin
            return knee, ankle, V((0, 0.35, -1))

        return spec(hip, lean, hand, leg, lambda side, s: (-s, 0, 0))

    def equipment(params, poses):
        for s in (-1, 1):
            c.tube(f"rail{s}", (0.28 * s, -0.38, bar_z), (0.28 * s, 0.38, bar_z), 0.021, "chrome")
            for y in (-0.36, 0.36):
                c.tube(f"rail_post{s}{y}", (0.34 * s, y, 0.04), (0.28 * s, y, bar_z), 0.032)
            c.tube(f"rail_base{s}", (0.36 * s, -0.55, 0.035), (0.36 * s, 0.55, 0.035), 0.035)

    return motion(pose, equipment, {"triceps", "pectoralis_major", "anterior_deltoid"}, ((2.9, -2.1, 1.6), (0.0, 0.0, 1.12), 36))


MOTIONS = {
    "barbell-curl": barbell_curl,
    "dumbbell-curl": dumbbell_curl,
    "hammer-curl": hammer_curl,
    "incline-dumbbell-curl": incline_dumbbell_curl,
    "preacher-curl": preacher_curl,
    "concentration-curl": concentration_curl,
    "cable-curl": cable_curl,
    "cable-pushdown": cable_pushdown,
    "lying-triceps-extension": lying_triceps_extension,
    "overhead-triceps-extension": overhead_triceps_extension,
    "dumbbell-kickback": dumbbell_kickback,
    "bench-dips": bench_dips,
    "parallel-bar-dips": parallel_bar_dips,
    "close-grip-bench-press": close_grip_bench_press,
}
