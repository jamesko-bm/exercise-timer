"""여러 동작을 한 곳에서 정의한다(2026-12 추가분).

blender -b --factory-startup --python blender/scripts/build_motion.py -- --id <id> [--force]

좌표: -Y 가 앞, +Z 위. p=0 시작 자세, p=1 반대 끝. 새 동작은 함수 하나 + MOTIONS 한 줄.
"""
import argparse
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy  # noqa: E402
import real as c  # noqa: E402
import motions_arms  # noqa: E402
import motions_core  # noqa: E402
import motions_cycle  # noqa: E402
import motions_legs  # noqa: E402
import motions_upper  # noqa: E402
from common import V  # noqa: E402

ANKLE_Z = 0.081
STAND = V((0, 0.0, 0.875))


def ease(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def shoulder_of(hip, lean, side):
    return c.torso_point(hip, lean, c.BODY.joints[side]["shoulder"])


def hands_on_hips(hip, lean):
    def hand(side, s):
        return c.torso_point(hip, lean, V((0.175 * s, -0.015, 0.99))), V((1.0 * s, 0.35, 0.0))

    return hand


def mat_floor(params, poses):
    c.box("mat", (0, 0.0, -0.006), (1.0, 1.7, 0.014), "pad")


def barbell(points, half=1.0, plates=((0.80, 0.17), (0.855, 0.14))):
    """points: 프레임별 바 중심."""
    c.stretch_tube("bar", [((-half, b.y, b.z), (half, b.y, b.z)) for b in points], 0.014, "chrome")
    for s in (-1, 1):
        for i, (x, r) in enumerate(plates):
            c.stretch_tube(f"plate{s}_{i}", [((s * x, b.y, b.z), (s * (x + 0.05), b.y, b.z)) for b in points], r, "plate")


# ---------------------------------------------------------------- 매달리기
def chin_up():
    bar = V((0, 0.0, 2.25))

    def pose(p):
        hip = V((0, -0.04, 1.215)).lerp(V((0, 0.02, 1.64)), p)
        lean = math.radians(3 + 14 * p)

        def hand(side, s):
            return bar + V((0.19 * s, 0, 0)), V((0.45 * s, -1.0, -0.5))

        def leg(side, s):
            joint = c.torso_point(hip, lean, c.BODY.joints[side]["hip"])
            knee = joint + V((0.0, -0.10, -1)).normalized() * c.BODY.thigh
            ankle = knee + V((-0.05 * s, 0.82, -0.57)).normalized() * c.BODY.shin
            return knee, ankle, V((0, 0.35, -1))

        return {"hip": hip, "lean": lean, "hand": hand, "leg": leg,
                "scap": V((0, -0.015 + 0.03 * p, 0.04 - 0.065 * p)), "palm": lambda side, s: (0, 1, 0)}

    def equipment(params, poses):
        c.tube("bar", (-0.66, bar.y, bar.z), (0.66, bar.y, bar.z), 0.016, "chrome")
        for s in (-1, 1):
            c.tube(f"post{s}", (0.66 * s, 0.0, 0.03), (0.66 * s, 0.0, bar.z + 0.06), 0.038)
            c.tube(f"foot{s}", (0.66 * s, -0.55, 0.03), (0.66 * s, 0.55, 0.03), 0.035)
        c.tube("rear_cross", (-0.66, 0.0, 0.10), (0.66, 0.0, 0.10), 0.025)

    return dict(pose=pose, equipment=equipment, targets={"latissimus_dorsi", "biceps"},
                camera=((2.3, 3.1, 1.75), (0.0, 0.0, 1.45), 31), clear_of=["post1", "post-1", "rear_cross"])


# ---------------------------------------------------------------- 런지 계열
LUNGE_CAMERA = ((3.4, -1.7, 1.35), (0.0, 0.0, 0.84), 40)
LEG_TARGETS = {"quadriceps", "gluteus", "hamstrings"}


def lunge_pose(hip, lean, ankles, foot_dirs, knee_poles):
    def leg(side, s):
        knee, ankle = c.planted_leg(hip, lean, side, ankles[side], knee_poles[side])
        return knee, ankle, V(foot_dirs[side])

    return {"hip": hip, "lean": lean, "hand": hands_on_hips(hip, lean), "leg": leg,
            "palm": lambda side, s: (-s, 0, 0)}


FLAT = {"L": (0.2, -1, -0.45), "R": (-0.2, -1, -0.45)}
TOE_REAR = (0.0, -0.42, -0.9)


def split_squat():
    """앞발 L, 뒷발 R 은 발볼로 지지. p=0 선 자세, p=1 아래."""

    def pose(p):
        hip = V((0, 0.03, 0.80)).lerp(V((0, 0.06, 0.53)), p)
        ankles = {"L": (0.10, -0.33, ANKLE_Z), "R": (-0.10, 0.45, 0.165)}
        return lunge_pose(hip, math.radians(-5 - 5 * p), ankles, {"L": FLAT["L"], "R": TOE_REAR},
                          {"L": (0.1, -1, 0.1), "R": (-0.05, -0.55, -1)})

    return dict(pose=pose, equipment=mat_floor, targets=LEG_TARGETS, camera=LUNGE_CAMERA, clear_of=[])


def front_lunge():
    """선 자세에서 L 발을 앞으로 내딛고 앉았다가 돌아온다."""

    def pose(p):
        k = ease(p * 1.5)  # 발이 먼저 나가고 골반이 이어서 내려간다
        front = V((0.10, 0.0, ANKLE_Z)).lerp(V((0.10, -0.64, ANKLE_Z)), k)
        front.z += 0.13 * math.sin(math.pi * k)
        hip = STAND.lerp(V((0, -0.32, 0.56)), p)
        rear = V((-0.10, 0.0, ANKLE_Z)).lerp(V((-0.10, -0.02, 0.165)), k)
        rear_dir = V(FLAT["R"]).lerp(V(TOE_REAR), k)
        return lunge_pose(hip, math.radians(-3 - 6 * p), {"L": front, "R": rear}, {"L": FLAT["L"], "R": rear_dir},
                          {"L": (0.1, -1, 0.1), "R": (-0.05, -1, -0.55 * k)})

    return dict(pose=pose, equipment=mat_floor, targets=LEG_TARGETS,
                camera=((3.6, -1.9, 1.35), (0.0, -0.25, 0.84), 39), clear_of=[])


def reverse_lunge():
    """선 자세에서 R 발을 뒤로 빼며 앉았다가 돌아온다."""

    def pose(p):
        k = ease(p * 1.5)
        rear = V((-0.10, 0.0, ANKLE_Z)).lerp(V((-0.10, 0.66, 0.165)), k)
        rear.z += 0.12 * math.sin(math.pi * k)
        hip = STAND.lerp(V((0, 0.29, 0.55)), p)
        rear_dir = V(FLAT["R"]).lerp(V(TOE_REAR), k)
        front = (0.10, 0.0, ANKLE_Z)
        return lunge_pose(hip, math.radians(-3 - 8 * p), {"L": front, "R": rear}, {"L": FLAT["L"], "R": rear_dir},
                          {"L": (0.1, -1, 0.1), "R": (-0.05, -0.55, -1)})

    return dict(pose=pose, equipment=mat_floor, targets=LEG_TARGETS,
                camera=((3.6, -1.5, 1.35), (0.0, 0.27, 0.84), 39), clear_of=[])


# ---------------------------------------------------------------- 힌지
def deadlift():
    """p=0 바닥에서 시작, p=1 선 자세. 바는 어깨 아래에 곧게 늘어뜨린 팔이 정한다."""
    grip_x, reach = 0.245, 0.585

    def body_line(p):
        return V((0, 0.25, 0.575)).lerp(V((0, 0.0, 0.875)), p), math.radians(-68 + 66 * p)

    def bar_point(p):
        hip, lean = body_line(p)
        shoulder = shoulder_of(hip, lean, "L")
        y = -0.19 + 0.05 * p
        drop = math.sqrt(max(reach ** 2 - (y - shoulder.y) ** 2, 0.04))
        return V((0, y, max(shoulder.z - drop, 0.17)))

    def pose(p):
        hip, lean = body_line(p)

        def hand(side, s):
            return bar_point(p) + V((grip_x * s, 0, 0)), V((1.0 * s, 0.3, 0.0))

        def leg(side, s):
            knee, ankle = c.planted_leg(hip, lean, side, (0.11 * s, 0.01, ANKLE_Z), (0.18 * s, -1, 0.1))
            return knee, ankle, V((0.22 * s, -1, -0.45))

        return {"hip": hip, "lean": lean, "hand": hand, "leg": leg, "palm": lambda side, s: (0, 1, 0)}

    def equipment(params, poses):
        c.box("mat", (0, -0.05, -0.006), (2.1, 0.9, 0.014), "pad")
        barbell([bar_point(p) for p in params])

    return dict(pose=pose, equipment=equipment, targets={"hamstrings", "gluteus", "upper_back"},
                camera=((3.4, -2.2, 1.4), (0.0, -0.02, 0.80), 39), clear_of=[])


MOTIONS = {
    "chin-up": chin_up,
    "split-squat": split_squat,
    "front-lunge": front_lunge,
    "reverse-lunge": reverse_lunge,
    "deadlift": deadlift,
    **motions_arms.MOTIONS,
    **motions_upper.MOTIONS,
    **motions_legs.MOTIONS,
    **motions_core.MOTIONS,
    **motions_cycle.MOTIONS,
}


def main():
    argv = sys.argv[sys.argv.index("--") + 1:]
    parser = argparse.ArgumentParser()
    parser.add_argument("--id", required=True, choices=sorted(MOTIONS))
    parser.add_argument("--force", action="store_true", help="기존 .blend 덮어쓰기 허용")
    args = parser.parse_args(argv)
    out = c.ROOT / "blender" / "scenes" / f"{args.id}.blend"
    if out.exists() and not args.force:
        raise SystemExit(f"이미 존재합니다(--force 로 덮어쓰기): {out}")
    # 이전 버전 백업(.blend1) 이름 바꾸기가 파일 잠금으로 실패한 적이 있어 끈다(장면은 스크립트로 다시 만든다)
    bpy.context.preferences.filepaths.save_version = 0
    m = MOTIONS[args.id]()
    c.build_exercise(args.id, m["targets"], m["pose"], m["equipment"], camera=m["camera"], clear_of=m["clear_of"], out=out,
                     **({"timing": m["timing"]} if "timing" in m else {}))
    # 용량과 렌더 시간을 줄이는 설정(render_exercise.py, package-assets.mjs 가 읽는다)
    bpy.context.scene["lite"] = True
    bpy.ops.wm.save_as_mainfile(filepath=str(out), compress=True)


main()
