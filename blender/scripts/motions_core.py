"""런지 변형·코어·스트레칭 13종. build_motion.py 가 읽는다.

몸통이 굽거나 비틀리는 동작은 spec 의 bend/twist/nod 를 쓴다(real.spine_matrices).
timing 을 주는 동작은 p 가 0→1 로 한 바퀴 도는 진행률이다(좌우 교대·유지 동작).
"""
import math

import real as c
from common import FRAMES, V
from motions_arms import ANKLE_Z, STAND, mat, motion, planted, spec

BODY = c.BODY


def lerp(a, b, p):
    return V(a).lerp(V(b), p)


def clamp01(x):
    return max(0.0, min(1.0, x))


def smooth(x):
    x = clamp01(x)
    return x * x * (3 - 2 * x)


def loop(i):
    return i / FRAMES


def chest_point(rest_point, hip, lean, bend=0.0, twist=0.0):
    return c.spine_matrices(BODY, hip, lean, bend, twist)["chest"] @ V(rest_point)


def anchored(rest_point, target, lean, bend=0.0):
    """가슴의 rest_point 가 target 에 오도록 골반 위치를 구한다."""
    return V(target) - chest_point(rest_point, (0, 0, 0), lean, bend)


def shoulder_world(hip, lean, side, bend=0.0, twist=0.0):
    return chest_point(BODY.joints[side]["shoulder"], hip, lean, bend, twist)


def joint_of(hip, lean, side):
    return c.torso_point(hip, lean, BODY.joints[side]["hip"])


def foot_len(side="L"):
    j = BODY.joints[side]
    return (j["toe"] - j["ankle"]).length


def straight_leg(hip, lean, side, s, direction, foot):
    knee = joint_of(hip, lean, side) + V(direction).normalized() * BODY.thigh
    return knee, knee + V(direction).normalized() * BODY.shin, V((foot[0] * s, foot[1], foot[2]))


def hands_on_hips(hip, lean):
    def hand(side, s):
        return c.torso_point(hip, lean, V((0.175 * s, -0.015, 0.99))), V((1.0 * s, 0.35, 0.0))

    return hand


def inward(side, s):
    return (-s, 0, 0)


FLAT = (0.2, -1, -0.45)
TOES_DOWN = (0.05, -0.35, -1)


def floor_mat(length=1.9, width=0.9, y=0.0):
    def equipment(params, poses):
        c.box("mat", (0, y, -0.006), (width, length, 0.014), "pad")

    return equipment


LEGS = {"quadriceps", "gluteus", "hamstrings"}


# ---------------------------------------------------------------- 런지 변형
def walking_lunge():
    """제자리에서 걷는 런지(트레드밀처럼 지면이 뒤로 흐른다)."""
    def state(t):
        half = 0 if t < 0.5 else 1
        u = (t * 2) % 1.0
        front = "L" if half == 0 else "R"
        down = u < 0.5
        k = smooth(u * 2) if down else smooth((u - 0.5) * 2)
        depth = k if down else 1 - k
        feet = {}
        for side in "LR":
            if down:  # 앞발은 들어서 앞으로 딛고, 뒷발은 뒤로 흐른다
                if side == front:
                    feet[side] = (-0.36 * k, 0.11 * math.sin(math.pi * k), 0.0)
                else:
                    feet[side] = (0.36 * k, 0.0, k)
            else:  # 앞발은 뒤로 흐르고, 뒷발은 들어서 모은다
                if side == front:
                    feet[side] = (-0.36 * (1 - k), 0.0, 0.0)
                else:
                    feet[side] = (0.36 * (1 - k), 0.11 * math.sin(math.pi * k), 1 - k)
        hip = V((0, 0.0, 0.875 - 0.355 * depth))
        return hip, math.radians(-3), feet

    def pose(t):
        hip, lean, feet = state(t)

        def leg(side, s):
            y, lift, back = feet[side]
            ankle = (0.11 * s, y, ANKLE_Z + lift + 0.1 * back)
            direction = lerp(FLAT, TOES_DOWN, back)
            pole = lerp((0.1 * s, -1, 0.1), (0.05 * s, -0.6, -0.8), back)
            return planted(hip, lean, side, ankle, pole, (direction.x * s, direction.y, direction.z))

        return spec(hip, lean, hands_on_hips(hip, lean), leg, inward)

    return dict(motion(pose, floor_mat(2.0), LEGS, ((3.6, -1.6, 1.4), (0.0, 0.0, 0.8), 40)), timing=loop)


def side_lunge():
    def pose(p):
        k = smooth(p)
        hip = lerp((0, 0.0, 0.875), (0.3, 0.13, 0.60), k)
        lean = math.radians(-2 - 33 * k)

        def hand(side, s):
            return chest_point((0.03 * s, -0.33, 1.22), hip, lean), V((1.0 * s, 0.1, -0.7))

        def leg(side, s):
            if side == "L":
                x, z = 0.11 + 0.52 * k, ANKLE_Z + 0.09 * math.sin(math.pi * k)
                return planted(hip, lean, side, (x, 0.0, z), (0.25, -1, 0.1), (0.3, -1, -0.45))
            return planted(hip, lean, side, (-0.11, 0.0, ANKLE_Z), (-0.1, -1, 0.1), (-0.2, -1, -0.45))

        return spec(hip, lean, hand, leg, inward)

    def equipment(params, poses):
        c.box("mat", (0.25, 0.0, -0.006), (1.5, 0.9, 0.014), "pad")

    return motion(pose, equipment, LEGS, ((1.5, -3.4, 1.5), (0.2, 0.0, 0.78), 40))


def lunge_knee_kick():
    """뒤로 런지했다가 그 다리의 무릎을 앞으로 차올린다."""
    def pose(p):
        k = smooth(p)
        hip = lerp((0, 0.0, 0.875), (0, 0.1, 0.56), k)
        lean = math.radians(3 - 9 * k)

        def hand(side, s):
            return chest_point((0.12 * s, -0.27, 1.2), hip, lean), V((1.0 * s, 0.2, -0.6))

        def leg(side, s):
            if side == "L":
                return planted(hip, lean, side, (0.11, -0.02, ANKLE_Z), (0.1, -1, 0.1), FLAT)
            start = joint_of(hip, lean, side)
            kick_knee = start + V((0.0, -1.0, 0.1)).normalized() * BODY.thigh
            kick_ankle = kick_knee + V((0.0, 0.25, -1.0)).normalized() * BODY.shin
            back_knee, back_ankle, _ = planted(hip, lean, side, (-0.11, 0.56, 0.2), (-0.05, -0.6, -1), (0, 0, -1))
            w = smooth(k * 1.15)
            knee_dir = (kick_knee - start).normalized().slerp((back_knee - start).normalized(), w)
            shin_dir = (kick_ankle - kick_knee).normalized().slerp((back_ankle - back_knee).normalized(), w)
            knee = start + knee_dir * BODY.thigh
            foot = lerp((0.0, -0.6, -0.8), TOES_DOWN, w)
            return knee, knee + shin_dir * BODY.shin, V((foot.x * s, foot.y, foot.z))

        return spec(hip, lean, hand, leg, inward)

    return motion(pose, floor_mat(1.8, y=0.2), LEGS, ((3.6, -1.5, 1.4), (0.0, 0.1, 0.82), 40))


def jumping_lunge():
    def pose(t):
        half = 0 if t < 0.5 else 1
        u = (t * 2) % 1.0
        k = smooth((u - 0.2) / 0.6)
        air = math.sin(math.pi * clamp01((u - 0.2) / 0.6))
        hip = V((0, 0.0, 0.57 + 0.30 * smooth(air) + 0.14 * air))
        lean = math.radians(-6)
        y_left = -0.32 + 0.64 * k if half == 0 else 0.32 - 0.64 * k

        def leg(side, s):
            y = y_left if side == "L" else -y_left
            back = smooth((y + 0.32) / 0.64)
            ankle = (0.11 * s, y, ANKLE_Z + 0.11 * back + 0.17 * air)
            direction = lerp(FLAT, TOES_DOWN, back)
            pole = lerp((0.1 * s, -1, 0.1), (0.05 * s, -0.6, -0.8), back)
            return planted(hip, lean, side, ankle, pole, (direction.x * s, direction.y, direction.z))

        def hand(side, s):
            forward = -y_left * s  # 반대쪽 팔이 앞으로
            return chest_point((0.19 * s, -0.12 - 0.5 * forward, 1.12 + 0.12 * air), hip, lean), V((0.7 * s, 1.0, -0.3))

        return spec(hip, lean, hand, leg, inward)

    return dict(motion(pose, floor_mat(1.8), LEGS, ((3.6, -1.7, 1.45), (0.0, 0.0, 0.92), 37)), timing=loop)


# ---------------------------------------------------------------- 플랭크
def _plank_body(theta, ankle_y):
    d = V((0, -math.cos(theta), math.sin(theta)))
    ankle = V((0, ankle_y, 0.125))
    return ankle + d * 0.805, -(math.pi / 2 - theta)


def _plank(forearm):
    ankle_y = 0.72
    base = 10.0 if forearm else 22.5

    def pose(t):
        breath = math.sin(2 * math.pi * t)
        theta = math.radians(base + 0.25 * breath)
        hip, lean = _plank_body(theta, ankle_y)
        shoulder = shoulder_world(hip, lean, "L")

        def hand(side, s):
            if forearm:
                return V((0.15 * s, shoulder.y - 0.31, 0.045)), V((0.45 * s, 0.15, -1.0))
            return V((0.25 * s, shoulder.y + 0.02, 0.045)), V((0.8 * s, 1.0, 0.5))

        def leg(side, s):
            return planted(hip, lean, side, (0.1 * s, ankle_y, 0.125), (0.05 * s, -0.1, -1), (0.05 * s, -0.25, -1))

        return spec(hip, lean, hand, leg, lambda side, s: (0, 0, -1))

    return dict(motion(pose, floor_mat(1.9, y=0.0), {"abs"}, ((3.0, -1.4, 1.2), (0.0, 0.0, 0.3), 43)), timing=loop)


def plank():
    return _plank(True)


def high_plank():
    return _plank(False)


# ---------------------------------------------------------------- 누워서 하는 복근
SUPINE = math.radians(90)


def crunch():
    hip = V((0, -0.08, 0.125))

    def pose(p):
        k = smooth(p)
        bend, nod = 0.85 * k, 0.3 * k

        def hand(side, s):
            return chest_point((-0.05 * s, -0.16, 1.3), hip, SUPINE, bend), V((1.0 * s, -0.3, 0.1))

        def leg(side, s):
            return planted(hip, SUPINE, side, (0.13 * s, -0.6, ANKLE_Z), (0.1 * s, -0.2, 1), FLAT)

        return spec(hip, SUPINE, hand, leg, lambda side, s: (0, 0, -1), bend=bend, nod=nod)

    return motion(pose, floor_mat(), {"abs"}, ((2.9, -1.3, 1.35), (0.0, -0.05, 0.28), 45))


def _supine_foot(shin, s):
    """누워서 다리를 든 자세의 발 방향: 정강이와 서 있을 때만큼의 각도를 두고 발가락이 정강이 앞쪽을 향한다."""
    d = V(shin).normalized()
    front = V((0.0, d.z, -d.y))  # 다리가 바닥과 나란하면 위, 수직으로 서면 머리 쪽
    return d * 0.39 + front * 0.92 + V((0.04 * s, 0, 0))


def reverse_crunch():
    anchor_rest = V((0, 0.0, 1.38))
    chest_at = V((0, 0.33, 0.135))

    def pose(p):
        k = smooth(p)
        bend = 0.7 * k
        lean = SUPINE + bend  # 가슴은 바닥에 붙인 채 골반만 말아 올린다
        hip = anchored(anchor_rest, chest_at, lean, bend)

        def hand(side, s):
            return V((0.3 * s, -0.12, 0.045)), V((1.0 * s, 0.1, 0.4))

        def leg(side, s):
            thigh = lerp((0.02 * s, -0.55, 0.85), (0.02 * s, 0.35, 0.94), k).normalized()
            shin = lerp((0.0, -1.0, 0.05), (0.0, -0.75, 0.55), k).normalized()
            knee = joint_of(hip, lean, side) + thigh * BODY.thigh
            return knee, knee + shin * BODY.shin, _supine_foot(shin, s)

        return spec(hip, lean, hand, leg, lambda side, s: (0, 0, -1), bend=bend, nod=0.1)

    return motion(pose, floor_mat(), {"abs"}, ((2.9, -1.3, 1.45), (0.0, -0.05, 0.33), 43))


def leg_raise():
    hip = V((0, -0.02, 0.125))

    def pose(p):
        a = math.radians(6 + 82 * smooth(p))
        direction = (0.0, -math.cos(a), math.sin(a))

        def hand(side, s):
            return V((0.29 * s, -0.09, 0.045)), V((1.0 * s, 0.1, 0.4))

        def leg(side, s):
            return straight_leg(hip, SUPINE, side, s, direction, _supine_foot(direction, s))

        return spec(hip, SUPINE, hand, leg, lambda side, s: (0, 0, -1))

    return motion(pose, floor_mat(2.1, y=-0.1), {"abs"}, ((3.2, -1.4, 1.5), (0.0, -0.1, 0.42), 42))


def hanging_leg_raise():
    bar = V((0, 0.0, 2.25))

    def pose(p):
        k = smooth(p)
        hip = lerp((0, 0.0, 1.135), (0, 0.11, 1.15), k)
        lean, bend = math.radians(10 * k), 0.35 * k
        a = math.radians(3 + 87 * k)
        direction = (0.0, -math.sin(a), -math.cos(a))

        def hand(side, s):
            return bar + V((0.27 * s, 0, 0)), V((1.0 * s, -0.4, -0.2))

        def leg(side, s):
            return straight_leg(hip, lean, side, s, direction, (0.05, -math.cos(a) * 0.8 - 0.2, -0.5 + math.sin(a)))

        return spec(hip, lean, hand, leg, lambda side, s: (0, -1, 0), bend=bend, scap=V((0, 0, 0.03 - 0.02 * k)))

    def equipment(params, poses):
        c.tube("bar", (-0.66, bar.y, bar.z), (0.66, bar.y, bar.z), 0.016, "chrome")
        for s in (-1, 1):
            c.tube(f"post{s}", (0.66 * s, 0.0, 0.03), (0.66 * s, 0.0, bar.z + 0.06), 0.038)
            c.tube(f"foot{s}", (0.66 * s, -0.55, 0.03), (0.66 * s, 0.55, 0.03), 0.035)

    return motion(pose, equipment, {"abs"}, ((2.9, -2.4, 1.7), (0.0, -0.1, 1.28), 31))


def russian_twist():
    hip = V((0, 0.08, 0.135))
    lean = math.radians(38)

    def pose(t):
        twist = 0.85 * math.sin(2 * math.pi * t)

        def center(side_offset):
            return chest_point((side_offset, -0.34, 1.12), hip, lean, 0.25, twist)

        def hand(side, s):
            return center(0.09 * s), V((1.0 * s, 0.2, -0.5))

        def leg(side, s):
            return planted(hip, lean, side, (0.09 * s, -0.55, 0.2), (0.05 * s, -0.2, 1), (0.1, -1, 0.1))

        return spec(hip, lean, hand, leg, lambda side, s: (-s * math.cos(twist), -s * math.sin(twist), 0),
                    bend=0.25, twist=twist)

    def equipment(params, poses):
        c.box("mat", (0, -0.1, -0.006), (0.9, 1.6, 0.014), "pad")
        points = []
        for t in params:
            twist = 0.85 * math.sin(2 * math.pi * t)
            points.append(chest_point((0, -0.34, 1.12), hip, lean, 0.25, twist))
        c.stretch_tube("weight", [(q + V((0, -0.02, -0.025)), q + V((0, 0.02, 0.025))) for q in points], 0.1, "plate")

    return dict(motion(pose, equipment, {"abs"}, ((1.5, -2.8, 1.5), (0.0, -0.1, 0.42), 45)), timing=loop)


# ---------------------------------------------------------------- 스트레칭
def cat_cow():
    hip = V((0, 0.16, 0.50))

    def pose(t):
        w = math.sin(2 * math.pi * t)  # +: 캣(등 둥글게), -: 카우(허리 내리기)
        bend = 0.65 * w
        lean = math.radians(-79) + bend / 2
        shoulder = shoulder_world(hip, lean, "L", bend)

        def hand(side, s):
            return V((0.2 * s, -0.36, 0.045)), V((0.7 * s, 1.0, 0.0))

        def leg(side, s):
            knee = V((0.11 * s, 0.14, 0.06))
            start = joint_of(hip, lean, side)
            knee = start + (knee - start).normalized() * BODY.thigh
            return knee, knee + V((0.0, 1.0, 0.02)).normalized() * BODY.shin, V((0.0, 1.0, -0.15))

        return spec(hip, lean, hand, leg, lambda side, s: (0, 0, -1), bend=bend, nod=0.55 * w)

    return dict(motion(pose, floor_mat(1.7, y=0.05), {"abs"}, ((3.0, -1.0, 1.2), (0.0, 0.0, 0.38), 45)), timing=loop)


def world_greatest_stretch():
    hip = V((0, 0.08, 0.42))
    lean = math.radians(-70)

    def pose(p):
        k = smooth(p)
        twist = 1.0 * k

        def hand(side, s):
            if side == "R":
                return V((-0.14, -0.40, 0.045)), V((-0.8, 0.6, 0.3))
            shoulder = shoulder_world(hip, lean, side, 0.0, twist)
            a = math.pi * k
            reach = V((math.sin(a) * 0.55, 0.0, -math.cos(a) * (0.56 if k > 0.5 else 0.5)))
            start = V((0.08, -0.40, 0.045))
            open_point = shoulder + reach
            return start.lerp(open_point, smooth(k * 2.2)), V((1.0, 0.5, 0.0))

        def leg(side, s):
            if side == "L":
                return planted(hip, lean, side, (0.3, -0.36, ANKLE_Z), (0.5, -1, 0.4), (0.3, -1, -0.45))
            return planted(hip, lean, side, (-0.13, 0.82, 0.14), (-0.05, -0.1, -1), (-0.05, -0.3, -1))

        def palm(side, s):
            if side == "R":
                return (0, 0, -1)
            return tuple(lerp((0, 0, -1), (0, -1, 0), k).normalized())

        return spec(hip, lean, hand, leg, palm, twist=twist, nod=-0.15)

    return motion(pose, floor_mat(2.0, 1.2, 0.2), {"gluteus", "hamstrings"}, ((2.4, -2.7, 1.45), (0.0, 0.1, 0.5), 40))


MOTIONS = {
    "walking-lunge": walking_lunge,
    "side-lunge": side_lunge,
    "lunge-knee-kick": lunge_knee_kick,
    "jumping-lunge": jumping_lunge,
    "plank": plank,
    "high-plank": high_plank,
    "crunch": crunch,
    "reverse-crunch": reverse_crunch,
    "leg-raise": leg_raise,
    "hanging-leg-raise": hanging_leg_raise,
    "russian-twist": russian_twist,
    "cat-cow": cat_cow,
    "world-greatest-stretch": world_greatest_stretch,
}
