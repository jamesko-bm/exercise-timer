"""한 번 반복(4초): 수축 → 잠깐 유지 → 이완 → 잠깐 멈춤.
"""
FRAMES = 120
UP, SQUEEZE, DOWN = 0.40, 0.12, 0.40  # 나머지 0.08 은 늘어난 자세에서 멈춤


def smooth(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def progress(i):
    """0(늘어난 자세) → 1(가장 수축한 자세) → 0."""
    t = (i % FRAMES) / FRAMES
    if t < UP:
        return smooth(t / UP)
    if t < UP + SQUEEZE:
        return 1.0
    return 1.0 - smooth((t - UP - SQUEEZE) / DOWN)
