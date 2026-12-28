"""체스트 프레스: 등·골반 고정, 상부 회전축 레버가 그리는 원호를 양손이 그대로 따른다."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import real as c  # noqa: E402
from common import V  # noqa: E402

HIP = V((0, 0.0, 0.60))
LEAN = math.radians(8)
PIVOT_Y, PIVOT_Z, RADIUS = 0.10, 1.82, 0.83
START, END = math.radians(19), math.radians(46)
GRIP_X = 0.29


def arm_angle(p):
    return START + (END - START) * p


def grip_point(p, s):
    a = arm_angle(p)
    x = (GRIP_X - 0.06 * p) * s
    return V((x, PIVOT_Y - RADIUS * math.sin(a), PIVOT_Z - RADIUS * math.cos(a)))


def pose(p):
    def hand(side, s):
        return grip_point(p, s), V((0.85 * s, 0.35, -0.55))

    def leg(side, s):
        knee = V((0.13 * s, -0.43, 0.57))
        ankle = V((0.14 * s, -0.47, 0.15))
        return knee, ankle, V((0.08 * s, -1, -0.36))

    return {"hip": HIP, "lean": LEAN, "hand": hand, "leg": leg, "scap": V((0, -0.035 * p, 0)),
            "palm": lambda side, s: (-s, 0, -0.3)}


def equipment(params, poses):
    c.box("seat", (0, -0.14, 0.475), (0.40, 0.42, 0.07), "pad")
    up = V((0, math.sin(LEAN), math.cos(LEAN)))
    out = V((0, math.cos(LEAN), -math.sin(LEAN)))
    back = HIP + up * 0.33 + out * 0.2
    c.box("backrest", back, (0.30, 0.07, 0.62), "pad", tilt=-LEAN)
    c.tube("back_post", (0, 0.34, 0.04), (0, back.y + 0.06, back.z + 0.1), 0.032)
    c.tube("seat_post", (0, -0.12, 0.04), (0, -0.12, 0.44), 0.035)
    c.tube("seat_brace", (0, -0.12, 0.40), (0, 0.30, 0.34), 0.025)
    for s in (-1, 1):
        c.tube(f"base_rail{s}", (0.44 * s, -0.30, 0.04), (0.44 * s, 0.72, 0.04), 0.03)
        c.tube(f"upright{s}", (0.50 * s, 0.34, 0.04), (0.50 * s, PIVOT_Y, PIVOT_Z), 0.033)
        c.tube(f"pivot{s}", (0.42 * s, PIVOT_Y, PIVOT_Z), (0.53 * s, PIVOT_Y, PIVOT_Z), 0.04, "chrome")
        grips = [grip_point(p, s) for p in params]
        joint = lambda g: V((0.47 * s, g.y + 0.02, g.z - 0.15))
        c.stretch_tube(f"press_arm{s}", [((0.47 * s, PIVOT_Y, PIVOT_Z), joint(g)) for g in grips], 0.025, "accent")
        c.stretch_tube(f"press_link{s}", [(joint(g), (g.x, g.y, g.z - 0.14)) for g in grips], 0.017, "accent")
        c.stretch_tube(f"handle{s}", [((g.x, g.y, g.z - 0.14), (g.x, g.y, g.z + 0.07)) for g in grips], 0.018, "pad")
    c.tube("base_cross", (-0.44, 0.34, 0.04), (0.44, 0.34, 0.04), 0.03)
    c.tube("base_cross_rear", (-0.50, 0.72, 0.04), (0.50, 0.72, 0.04), 0.03)
    c.tube("top_cross", (-0.50, PIVOT_Y, PIVOT_Z), (0.50, PIVOT_Y, PIVOT_Z), 0.022)
    lifts = [(arm_angle(p) - START) * 0.36 for p in params]
    c.weight_stack(0.0, 0.60, lifts)
    c.tube("pulley_stack", (-0.015, 0.57, 0.90), (0.015, 0.57, 0.90), 0.035, "chrome")
    c.stretch_tube("cable_stack", [((0, 0.60, 0.90), (0, 0.60, 0.47 + h)) for h in lifts], 0.006)
    c.tube("cable_top", (0, 0.57, 0.93), (0, PIVOT_Y, PIVOT_Z), 0.006, "cable")


def main():
    out = c.parse_args("blender/scenes/chest-press.blend")
    c.build_exercise(
        "chest-press", {"pectoralis_major", "triceps", "anterior_deltoid"}, pose, equipment,
        camera=((2.3, -3.05, 1.6), (0.0, -0.02, 0.87), 39),
        clear_of=["backrest", "upright1", "upright-1", "press_arm1", "press_arm-1", "press_link1", "press_link-1", "top_cross"],
        out=out,
    )


main()
