"""트레드밀 달리기: 4초 반복에 5보폭(분당 150걸음). 벨트는 뒤(+Y)로 흐른다."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import real as c  # noqa: E402
from common import FRAMES, V  # noqa: E402

CYCLES = 5            # 4초 동안의 보폭(좌+우) 수
DECK = 0.16           # 벨트 윗면 높이
BELT_STEP = 0.05      # 프레임당 벨트 이동(m): 디딤발 속도와 같다

# (보폭 위상, 발목 y, 바닥에서 띄운 높이, 발끝 내림 정도) — y 음수가 앞
FOOT = [
    (0.00, -0.22, 0.005, 0.25),  # 착지
    (0.10, -0.10, 0.000, 0.40),
    (0.20, 0.03, 0.000, 0.45),   # 중간 디딤
    (0.30, 0.15, 0.020, 0.75),
    (0.40, 0.25, 0.095, 1.35),   # 발끝 밀기
    (0.55, 0.30, 0.330, 1.20),   # 뒤꿈치가 올라감
    (0.70, 0.04, 0.310, 0.80),
    (0.85, -0.24, 0.160, 0.30),  # 무릎 앞으로
    (0.93, -0.27, 0.060, 0.20),
]


def periodic(u, column):
    """FOOT 표를 주기 Catmull-Rom 으로 보간."""
    n = len(FOOT)
    i = max(k for k in range(n) if FOOT[k][0] <= u)
    t0, t1 = FOOT[i][0], FOOT[(i + 1) % n][0] + (1.0 if i == n - 1 else 0.0)
    x = (u - t0) / (t1 - t0)
    p0, p1, p2, p3 = (FOOT[(i + k) % n][column] for k in (-1, 0, 1, 2))
    return 0.5 * (2 * p1 + (p2 - p0) * x + (2 * p0 - 5 * p1 + 4 * p2 - p3) * x * x + (3 * p1 - p0 - 3 * p2 + p3) * x ** 3)


def pose(t):
    cycle = (t * CYCLES) % 1.0
    hip = V((0, 0.0, DECK + 0.848 - 0.022 * math.cos(4 * math.pi * (cycle - 0.2))))
    lean = math.radians(-9)
    phase_of = lambda side: (cycle + (0.0 if side == "L" else 0.5)) % 1.0

    def leg(side, s):
        u = phase_of(side)
        ankle = (0.095 * s, periodic(u, 1), DECK + 0.081 + max(0.0, periodic(u, 2)))
        knee, ankle = c.planted_leg(hip, lean, side, ankle, (0.06 * s, -1, 0.05))
        down = periodic(u, 3)
        return knee, ankle, V((0.08 * s, -math.cos(down), -math.sin(down)))

    def hand(side, s):
        # 같은 쪽 다리가 뒤로 갈 때 팔은 앞으로
        swing = math.radians(-4 - 34 * math.cos(2 * math.pi * (phase_of(side) - 0.45 + 0.5)))
        shoulder = c.torso_point(hip, lean, c.BODY.joints[side]["shoulder"])
        elbow = shoulder + V((0.05 * s, -0.29 * math.sin(swing), -0.29 * math.cos(swing)))
        bend = swing + math.radians(88)
        grip = elbow + V((-0.04 * s, -0.30 * math.sin(bend), -0.30 * math.cos(bend)))
        return grip, V((0.45 * s, 1.0, -0.2))

    return {"hip": hip, "lean": lean, "hand": hand, "leg": leg, "palm": lambda side, s: (-s, 0, 0)}


def equipment(params, poses):
    c.box("belt", (0, 0.06, DECK - 0.02), (0.56, 1.56, 0.04), "pad", bevel=0.008)
    for s, side in ((1, "L"), (-1, "R")):
        c.box(f"deck_side.{side}", (0.34 * s, 0.06, DECK - 0.06), (0.11, 1.66, 0.11), "frame")
        c.tube(f"upright.{side}", (0.37 * s, -0.66, DECK - 0.05), (0.37 * s, -0.80, 1.25), 0.028)
        c.tube(f"rail.{side}", (0.37 * s, -0.78, 1.12), (0.37 * s, -0.36, 1.10), 0.022)
    c.box("motor", (0, -0.75, 0.11), (0.70, 0.22, 0.15), "frame", bevel=0.04)
    c.box("console", (0, -0.82, 1.28), (0.82, 0.07, 0.22), "frame", tilt=math.radians(-20), bevel=0.02)
    # 벨트가 흐르는 것이 보이도록 줄무늬를 움직인다(4초에 6m = 간격 0.3m 의 정수배)
    for k in range(5):
        stripe = c.box(f"stripe{k}", (0, 0, DECK + 0.001), (0.54, 0.025, 0.002), "plate", bevel=0.0)
        for i in range(FRAMES):
            stripe.location.y = -0.68 + (k * 0.3 + BELT_STEP * i) % 1.5
            stripe.keyframe_insert("location", frame=i + 1)


def main():
    out = c.parse_args("blender/scenes/running.blend")
    c.build_exercise(
        "running", {"quadriceps", "hamstrings", "gluteus", "calves"}, pose, equipment,
        camera=((3.5, -2.0, 1.55), (0.0, -0.06, 0.93), 40),
        clear_of=["rail.L", "rail.R", "console"],
        out=out,
        timing=lambda i: i / FRAMES,
    )


main()
