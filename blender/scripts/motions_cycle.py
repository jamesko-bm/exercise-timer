"""자전거 동작 6종(바닥 3, 자전거 3). build_motion.py 가 읽는다. 모두 p 가 0→1 로 도는 반복 동작이다."""
import math

import real as c
from common import V
from motions_core import (
    SUPINE, _supine_foot, anchored, chest_point, floor_mat, joint_of, loop, motion,
)
from motions_arms import spec

BODY = c.BODY
TAU = 2 * math.pi


def lerp(a, b, p):
    return V(a).lerp(V(b), p)


def looped(m):
    return dict(m, timing=loop)


# ---------------------------------------------------------------- 바닥
def bicycle_crunch():
    hip = V((0, -0.08, 0.125))
    bend = 0.6
    shoulder = BODY.joints["R"]["shoulder"]
    # 비틀었을 때 오른쪽 어깨가 들리는(왼쪽 무릎 쪽으로 도는) 부호
    sign = 1 if chest_point(shoulder, hip, SUPINE, bend, 0.3).z > chest_point(shoulder, hip, SUPINE, bend, -0.3).z else -1

    def pose(t):
        w = math.sin(TAU * t)  # +: 왼쪽 무릎을 당기고 오른쪽 팔꿈치가 다가간다
        twist = sign * 0.55 * w

        def hand(side, s):
            return chest_point((0.085 * s, 0.06, 1.55), hip, SUPINE, bend, twist), V((1.0 * s, -0.25, 0.35))

        def leg(side, s):
            k = (1 + w) / 2 if side == "L" else (1 - w) / 2  # 1: 가슴 쪽으로 당김, 0: 뻗음
            thigh = lerp((0.01 * s, -0.91, 0.41), (0.01 * s, 0.42, 0.91), k).normalized()
            shin = lerp((0, -0.93, 0.36), (0, -0.93, 0.02), k).normalized()
            knee = joint_of(hip, SUPINE, side) + thigh * BODY.thigh
            return knee, knee + shin * BODY.shin, _supine_foot(shin, s)

        return spec(hip, SUPINE, hand, leg, lambda side, s: (-s, 0, 0), bend=bend, twist=twist, nod=0.05)

    return looped(motion(pose, floor_mat(2.1, y=-0.1), {"abs"}, ((2.7, -2.0, 1.55), (0.0, -0.08, 0.32), 43)))


def _floor_pedal(side, t, center_y, center_z, radius, phase_turns=2):
    """누워서 허공의 자전거를 돌릴 때의 발목 위치."""
    a = TAU * (phase_turns * t) + (0 if side == "L" else math.pi)
    return (center_y + radius * math.cos(a), center_z + radius * math.sin(a))


def air_bike():
    hip = V((0, -0.02, 0.125))

    def pose(t):
        def hand(side, s):
            return V((0.29 * s, -0.09, 0.045)), V((1.0 * s, 0.1, 0.4))

        def leg(side, s):
            y, z = _floor_pedal(side, t, -0.38, 0.58, 0.17)
            knee, ankle = c.planted_leg(hip, SUPINE, side, (0.1 * s, y, z), (0.05 * s, 0.25, 1))
            return knee, ankle, _supine_foot(ankle - knee, s)

        return spec(hip, SUPINE, hand, leg, lambda side, s: (0, 0, -1), nod=0.12)

    return looped(motion(pose, floor_mat(2.1, y=-0.1), {"abs"}, ((3.2, -1.5, 1.5), (0.0, -0.1, 0.42), 42)))


def reverse_crunch_cycling():
    anchor_rest = V((0, 0.0, 1.38))
    chest_at = V((0, 0.33, 0.135))

    def pose(t):
        bend = 0.42 + 0.1 * math.sin(TAU * 2 * t)  # 골반을 말아 올린 채 페달을 밟는다
        lean = SUPINE + bend
        hip = anchored(anchor_rest, chest_at, lean, bend)

        def hand(side, s):
            return V((0.3 * s, -0.12, 0.045)), V((1.0 * s, 0.1, 0.4))

        def leg(side, s):
            y, z = _floor_pedal(side, t, -0.3, 0.66, 0.15)
            knee, ankle = c.planted_leg(hip, lean, side, (0.09 * s, y, z), (0.05 * s, 0.35, 1))
            return knee, ankle, _supine_foot(ankle - knee, s)

        return spec(hip, lean, hand, leg, lambda side, s: (0, 0, -1), bend=bend, nod=0.12)

    return looped(motion(pose, floor_mat(), {"abs"}, ((2.9, -1.4, 1.5), (0.0, -0.05, 0.44), 42)))


# ---------------------------------------------------------------- 자전거
CRANK = 0.16
BIKE_LEGS = {"quadriceps", "gluteus", "hamstrings", "calves"}


def pedal_point(center, side, t):
    """정면(-Y)으로 밟는 회전: 위에서 앞으로 넘어간다. 한 바퀴 영상에 두 번 돈다."""
    a = TAU * 2 * t + (0 if side == "L" else math.pi)
    s = 1 if side == "L" else -1
    return V((0.125 * s, center[1] - CRANK * math.sin(a), center[2] + CRANK * math.cos(a)))


def drivetrain(params, center, radius_wheel, wheel_at, wheel_width=0.03):
    """크랭크·페달(회전)과 플라이휠(살이 도는 바퀴)."""
    c.tube("axle", (-0.07, center[1], center[2]), (0.07, center[1], center[2]), 0.03, "chrome")
    for side, s in c.SIDES:
        points = [pedal_point(center, side, t) for t in params]
        hub = V((0.07 * s, center[1], center[2]))
        c.stretch_tube(f"crank_{side}", [(hub, V((0.07 * s, p.y, p.z))) for p in points], 0.014, "chrome")
        c.stretch_tube(f"spindle_{side}", [(V((0.07 * s, p.y, p.z)), V((0.17 * s, p.y, p.z))) for p in points], 0.01, "chrome")
        c.stretch_tube(f"pedal_{side}", [(p + V((0, -0.05, -0.012)), p + V((0, 0.05, -0.012))) for p in points], 0.022, "plate")
    hub = V((0, wheel_at[0], wheel_at[1]))
    ring = [hub + V((0, math.sin(TAU * i / 24), math.cos(TAU * i / 24))) * radius_wheel for i in range(24)]
    for i in range(24):
        c.tube(f"rim{i}", tuple(ring[i]), tuple(ring[(i + 1) % 24]), wheel_width, "plate")
    for k in range(4):
        ends = []
        for t in params:
            a = TAU * 2 * t + k * math.pi / 4
            d = V((0, math.sin(a), math.cos(a))) * radius_wheel
            ends.append((hub - d, hub + d))
        c.stretch_tube(f"spoke{k}", ends, 0.008, "chrome")
    c.tube("hub", (-0.06, hub.y, hub.z), (0.06, hub.y, hub.z), 0.035, "frame")


def saddle(hip, center, length=0.24):
    top = hip.z - 0.085
    c.box("saddle", (0, hip.y + 0.03, top), (0.17, length, 0.05), "pad")
    c.tube("seat_post", (0, hip.y + 0.04, top - 0.03), (0, center[1], center[2]), 0.028)


def stabilizers(front_y, rear_y):
    for y in (front_y, rear_y):
        c.tube(f"stabilizer{y}", (-0.3, y, 0.035), (0.3, y, 0.035), 0.033)
    c.tube("floor_bar", (0, front_y, 0.05), (0, rear_y, 0.05), 0.033)


def riding_legs(hip, lean, center, t, offset):
    def leg(side, s):
        p = pedal_point(center, side, t)
        knee, ankle = c.planted_leg(hip, lean, side, p + V(offset), (0.06 * s, -1, 0.35))
        return knee, ankle, _supine_foot(ankle - knee, s)  # 발목은 서 있을 때의 각도를 유지

    return leg


def _bike(kind):
    spin = kind == "spin"
    hip = V((0, 0.2, 1.0 if spin else 0.97))
    lean = math.radians(-42 if spin else -14)
    center = (0, -0.03, 0.36)
    bar_y, bar_z = (-0.36, 1.04) if spin else (-0.3, 1.12)
    wheel_at, radius = ((-0.5, 0.33), 0.27) if spin else ((-0.42, 0.3), 0.2)

    def pose(t):
        sway = 0.006 * math.sin(TAU * 4 * t)
        h = hip + V((0, 0, sway))

        def hand(side, s):
            return V((0.21 * s, bar_y, bar_z)), V((0.8 * s, 0.5, -0.5))

        return spec(h, lean, hand, riding_legs(h, lean, center, t, (0, 0.095, 0.085)),
                    lambda side, s: (-s, 0, -0.3), nod=0.25 if spin else 0.05)

    def equipment(params, poses):
        drivetrain(params, center, radius, wheel_at, 0.045 if spin else 0.028)
        saddle(hip, center)
        stabilizers(-0.78 if spin else -0.66, 0.5)
        c.tube("down_tube", (0, center[1], center[2]), (0, wheel_at[0] + 0.02, wheel_at[1] + 0.02), 0.038)
        c.tube("fork", (0, wheel_at[0], wheel_at[1]), (0, bar_y - 0.05, bar_z - 0.06), 0.03)
        c.tube("head_tube", (0, center[1], center[2]), (0, bar_y - 0.04, bar_z - 0.12), 0.036)
        c.tube("rear_stay", (0, center[1], center[2]), (0, 0.45, 0.05), 0.03)
        c.tube("stem", (0, bar_y - 0.05, bar_z - 0.12), (0, bar_y - 0.05, bar_z), 0.025)
        c.tube("handlebar", (-0.25, bar_y - 0.05, bar_z), (0.25, bar_y - 0.05, bar_z), 0.016, "chrome")
        for s in (-1, 1):
            c.tube(f"grip{s}", (0.21 * s, bar_y - 0.06, bar_z), (0.21 * s, bar_y + 0.07, bar_z), 0.018, "pad")
        if not spin:
            c.box("console", (0, bar_y - 0.1, bar_z + 0.13), (0.2, 0.04, 0.13), "frame", tilt=-0.35)
            c.tube("console_post", (0, bar_y - 0.06, bar_z), (0, bar_y - 0.1, bar_z + 0.1), 0.018)

    camera = ((3.3, -1.9, 1.55), (0.0, -0.1, 0.9), 36)
    return looped(motion(pose, equipment, BIKE_LEGS, camera))


def spin_bike():
    return _bike("spin")


def upright_bike():
    return _bike("upright")


def recumbent_bike():
    hip = V((0, 0.3, 0.6))
    lean = math.radians(27)
    center = (0, -0.4, 0.46)

    def pose(t):
        def hand(side, s):
            return V((0.25 * s, 0.18, 0.62)), V((0.9 * s, 0.6, -0.2))

        return spec(hip, lean, hand, riding_legs(hip, lean, center, t, (0, 0.1, 0.01)),
                    lambda side, s: (-s, 0, 0), nod=-0.2)

    def equipment(params, poses):
        drivetrain(params, center, 0.2, (-0.66, 0.36))
        stabilizers(-0.82, 0.62)
        c.box("seat", (0, hip.y + 0.02, hip.z - 0.11), (0.34, 0.34, 0.07), "pad")
        mid = c.torso_point(hip, lean, V((0, 0.17, 1.17)))
        c.box("backrest", tuple(mid), (0.3, 0.06, 0.6), "pad", tilt=-lean)
        c.tube("seat_post", (0, hip.y, 0.05), (0, hip.y, hip.z - 0.14), 0.04)
        c.tube("back_post", (0, hip.y + 0.2, 0.05), tuple(mid + V((0, 0.05, 0))), 0.03)
        c.tube("boom", (0, center[1], center[2]), (0, hip.y, 0.3), 0.04)
        c.tube("front_post", (0, -0.66, 0.05), (0, center[1], center[2]), 0.045)
        for s in (-1, 1):
            c.tube(f"side_rail{s}", (0.25 * s, 0.3, hip.z - 0.12), (0.25 * s, 0.18, 0.6), 0.016)
            c.tube(f"side_grip{s}", (0.25 * s, 0.24, 0.62), (0.25 * s, 0.1, 0.62), 0.019, "chrome")
        c.tube("rail_cross", (-0.25, 0.3, hip.z - 0.12), (0.25, 0.3, hip.z - 0.12), 0.02)
        c.tube("console_post", (0, -0.62, 0.36), (0, -0.66, 0.95), 0.025)
        c.box("console", (0, -0.66, 1.02), (0.22, 0.04, 0.15), "frame", tilt=0.35)

    return looped(motion(pose, equipment, BIKE_LEGS, ((3.3, -1.6, 1.45), (0.0, -0.12, 0.62), 41)))


MOTIONS = {
    "bicycle-crunch": bicycle_crunch,
    "air-bike": air_bike,
    "reverse-crunch-cycling": reverse_crunch_cycling,
    "spin-bike": spin_bike,
    "upright-bike": upright_bike,
    "recumbent-bike": recumbent_bike,
}
