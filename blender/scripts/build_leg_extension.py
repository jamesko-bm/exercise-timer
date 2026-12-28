"""레그 익스텐션: 골반 고정, 무릎 신전(과신전 없음), 정강이 패드·레버·중량 스택 동기."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import real as c  # noqa: E402
from common import V  # noqa: E402

HIP = V((0, 0.0, 0.66))
KNEE_Y = -c.BODY.thigh  # 레버 회전축 = 무릎
SHIN = c.BODY.shin
LEAN = math.radians(12)
START, END = math.radians(-6), math.radians(76)  # 수직 기준 정강이 각도
PAD_ALONG, PAD_OUT, PAD_R = 0.345, 0.095, 0.048


def angle(p):
    return START + (END - START) * p


def shin_dir(a):
    return V((0, -math.sin(a), -math.cos(a)))


def front_of_shin(a):
    return V((0, -math.cos(a), math.sin(a)))


def pose(p):
    a = angle(p)

    def hand(side, s):
        return V((0.27 * s, 0.02, 0.575)), V((0.6 * s, 0.8, 0.1))

    def leg(side, s):
        knee = V((0.095 * s, KNEE_Y, HIP.z))
        return knee, knee + shin_dir(a) * SHIN, front_of_shin(a) + shin_dir(a) * 0.35

    return {"hip": HIP, "lean": LEAN, "hand": hand, "leg": leg, "palm": lambda side, s: (-s, 0, 0)}


def equipment(params, poses):
    angles = [angle(p) for p in params]
    pivot = V((0, KNEE_Y, HIP.z))
    box = c.box
    box("seat", (0, -0.13, 0.535), (0.42, 0.44, 0.07), "pad")
    back_dir = V((0, math.sin(LEAN), math.cos(LEAN)))
    back_center = HIP + back_dir * 0.34 + V((0, math.cos(LEAN), -math.sin(LEAN))) * 0.195
    box("backrest", back_center, (0.34, 0.07, 0.56), "pad", tilt=-LEAN)
    c.tube("back_post", (0, 0.22, 0.45), (0, back_center.y + 0.05, back_center.z), 0.03)
    for s in (-1, 1):
        c.tube(f"base_rail{s}", (0.24 * s, -0.55, 0.04), (0.24 * s, 0.62, 0.04), 0.03)
        c.tube(f"front_leg{s}", (0.24 * s, -0.36, 0.04), (0.2 * s, -0.30, 0.50), 0.028)
        c.tube(f"rear_leg{s}", (0.24 * s, 0.22, 0.04), (0.2 * s, 0.05, 0.50), 0.028)
        c.tube(f"seat_rail{s}", (0.2 * s, -0.33, 0.50), (0.2 * s, 0.22, 0.45), 0.025)
        c.tube(f"grip{s}", (0.27 * s, -0.035, 0.575), (0.27 * s, 0.085, 0.575), 0.019, "accent")
        c.tube(f"grip_post{s}", (0.27 * s, 0.075, 0.575), (0.2 * s, 0.09, 0.5), 0.015)
    c.tube("base_cross_front", (-0.24, -0.36, 0.04), (0.24, -0.36, 0.04), 0.028)
    c.tube("base_cross_rear", (-0.24, 0.62, 0.04), (0.24, 0.62, 0.04), 0.028)
    # 무릎 회전축과 레버
    c.tube("pivot_post", (0.27, KNEE_Y, 0.04), (0.27, KNEE_Y, HIP.z), 0.026)
    c.tube("pivot_axle", (0.19, KNEE_Y, HIP.z), (0.31, KNEE_Y, HIP.z), 0.035, "chrome")
    c.tube("pivot_hub", (0.19, KNEE_Y, HIP.z), (0.215, KNEE_Y, HIP.z), 0.065, "accent")

    def pad_center(a):
        return pivot + shin_dir(a) * PAD_ALONG + front_of_shin(a) * PAD_OUT

    at = lambda a, x: V((x, pad_center(a).y, pad_center(a).z))
    c.stretch_tube("lever_arm", [((0.22, KNEE_Y, HIP.z), at(a, 0.22)) for a in angles], 0.022, "accent")
    c.stretch_tube("lever_pad_axle", [(at(a, -0.19), at(a, 0.235)) for a in angles], 0.014, "chrome")
    for s in (-1, 1):
        c.stretch_tube(f"shin_pad{s}", [(at(a, s * 0.095 - 0.065), at(a, s * 0.095 + 0.065)) for a in angles], PAD_R, "pad")
    # 중량 스택과 케이블(레버 회전량 × 캠 반지름)
    lifts = [(a - START) * 0.14 for a in angles]
    c.weight_stack(0.0, 0.50, lifts)
    top = V((0, 0.50, 0.90))
    c.tube("pulley_top", (-0.015, 0.47, 0.90), (0.015, 0.47, 0.90), 0.035, "chrome")
    c.stretch_tube("cable_stack", [(top, V((0, 0.50, 0.47 + h))) for h in lifts], 0.006)
    c.tube("pulley_low", (0.29, KNEE_Y + 0.05, 0.22), (0.32, KNEE_Y + 0.05, 0.22), 0.035, "chrome")
    c.stretch_tube("cable_cam", [((0.305, KNEE_Y + 0.07 * math.sin(a), HIP.z - 0.07 * math.cos(a)), (0.305, KNEE_Y + 0.085, 0.22)) for a in angles], 0.006)
    c.tube("cable_run", (0.305, KNEE_Y + 0.05, 0.185), (0.06, 0.46, 0.14), 0.006, "cable")


def main():
    out = c.parse_args("blender/scenes/leg-extension.blend")
    c.build_exercise(
        "leg-extension", {"quadriceps"}, pose, equipment,
        camera=((2.9, -2.35, 1.4), (0.0, -0.13, 0.73), 47),
        clear_of=["backrest", "seat_rail1", "seat_rail-1", "pivot_post", "front_leg1", "front_leg-1"],
        out=out,
    )


main()
