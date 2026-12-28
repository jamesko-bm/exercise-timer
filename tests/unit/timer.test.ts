import { describe, expect, it } from 'vitest';
import { initialState, reduce, restore, type TimerAction, type TimerState } from '../../src/core/timer/machine';
import type { RoutineSnapshot } from '../../src/types';

type Spec = [exerciseId: string, workSec: number, restSec: number];
const plan = (...specs: Spec[]): RoutineSnapshot => ({
  routineId: 'r',
  name: 'test',
  steps: specs.map(([exerciseId, workSec, restSec], i) => ({ id: `s${i}`, exerciseId, workSec, restSec, name: exerciseId })),
});
const sample = plan(['a', 30, 10], ['b', 30, 10], ['c', 30, 0]);

function run(p: RoutineSnapshot, ...actions: TimerAction[]): TimerState {
  return actions.reduce((s, a) => reduce(s, a, p), initialState);
}
const ready = (p: RoutineSnapshot): TimerAction[] =>
  [...new Set(p.steps.map((s) => s.exerciseId))].map((exerciseId) => ({ type: 'MEDIA_READY', exerciseId, now: 0 }));
const started = (p: RoutineSnapshot) => run(p, ...ready(p), { type: 'START', now: 0 });
const apply = (p: RoutineSnapshot, s: TimerState, ...actions: TimerAction[]) => actions.reduce((x, a) => reduce(x, a, p), s);
const tick = (now: number): TimerAction => ({ type: 'TICK', now });

describe('타이머 상태 기계', () => {
  it('+/- 는 지금 단계의 남은 시간만 바꾸고 1초 아래로 줄이지 않는다', () => {
    let s = apply(sample, started(sample), { type: 'ADJUST', now: 5_000, deltaMs: 10_000 });
    expect([s.remainingMs, s.durationMs, s.adjustedMs]).toEqual([35_000, 40_000, 10_000]);
    s = apply(sample, s, tick(39_999));
    expect([s.phase, s.remainingMs]).toEqual(['work', 1]);
    s = apply(sample, s, tick(40_000), { type: 'ADJUST', now: 41_000, deltaMs: -60_000 });
    expect([s.phase, s.remainingMs, s.adjustedMs]).toEqual(['rest', 1_000, 2_000]);
    s = apply(sample, s, tick(42_000));
    expect([s.stepIndex, s.phase, s.remainingMs]).toEqual([1, 'work', 30_000]);
  });

  it('일시정지 중 조정한 시간은 재개 후에도 유지되고, 이전(다시)은 조정분을 되돌린다', () => {
    let s = apply(sample, started(sample), { type: 'PAUSE', now: 10_000, reason: 'user' }, { type: 'ADJUST', now: 20_000, deltaMs: 10_000 });
    expect([s.status, s.remainingMs, s.actualWorkMs]).toEqual(['paused', 30_000, 10_000]);
    s = apply(sample, s, { type: 'RESUME', now: 30_000 }, tick(59_999));
    expect([s.phase, s.remainingMs]).toEqual(['work', 1]);
    s = apply(sample, s, { type: 'PREVIOUS', now: 59_999 });
    expect([s.remainingMs, s.adjustedMs]).toEqual([30_000, 0]);
  });

  it('30/10 3종목은 정확히 110초에 완료하고 실제 시간 90/20초', () => {
    let s = started(sample);
    s = apply(sample, s, tick(109_999));
    expect([s.status, s.stepIndex, s.phase, s.remainingMs]).toEqual(['running', 2, 'work', 1]);
    s = apply(sample, s, tick(110_000));
    expect([s.status, s.actualWorkMs, s.actualRestMs]).toEqual(['completed', 90_000, 20_000]);
  });

  it('100ms tick 으로 진행해도 단계 경계가 누적 오차 없이 맞는다', () => {
    let s = started(sample);
    const changes: [number, string, number][] = [];
    for (let now = 97; now <= 111_000; now += 97) {
      const before = s;
      s = reduce(s, tick(now), sample);
      if (s.token !== before.token) changes.push([now, s.phase, s.stepIndex]);
    }
    const boundaries = [30_000, 40_000, 70_000, 80_000, 110_000];
    expect(changes).toHaveLength(boundaries.length);
    changes.forEach(([now], i) => expect(now - boundaries[i]!).toBeLessThan(97));
    expect(s.status).toBe('completed');
  });

  it('늦은 tick 은 초과분을 다음 단계로 이월하고 여러 경계를 한 번에 처리', () => {
    let s = apply(sample, started(sample), tick(32_700));
    expect([s.phase, s.remainingMs]).toEqual(['rest', 7_300]);
    s = apply(sample, started(sample), tick(75_000));
    expect([s.stepIndex, s.phase, s.remainingMs]).toEqual([1, 'rest', 5_000]);
    s = apply(sample, started(sample), tick(999_000), tick(1_000_000));
    expect(s.status).toBe('completed');
    expect(s.events.filter((e) => e.type === 'completed')).toHaveLength(5);
  });

  it('1초 운동 / 0초 준비 / 동일 운동 반복', () => {
    const p = plan(['a', 1, 0], ['a', 1, 0]);
    let s = apply(p, started(p), tick(1_000));
    expect([s.stepIndex, s.phase, s.status]).toEqual([1, 'work', 'running']);
    s = apply(p, s, tick(2_000));
    expect(s.status).toBe('completed');
  });

  it('마지막 행 준비(마무리 준비)을 실행한 뒤 완료', () => {
    const p = plan(['a', 5, 3]);
    let s = apply(p, started(p), tick(5_000));
    expect([s.phase, s.status, s.remainingMs]).toEqual(['rest', 'running', 3_000]);
    s = apply(p, s, tick(8_000));
    expect(s.status).toBe('completed');
  });

  it('일시정지 중 시간이 흘러도 남은 시간은 동일', () => {
    let s = apply(sample, started(sample), { type: 'PAUSE', reason: 'user', now: 12_000 }, tick(17_000));
    expect([s.status, s.remainingMs]).toEqual(['paused', 18_000]);
    s = apply(sample, s, { type: 'RESUME', now: 17_000 }, tick(18_000));
    expect([s.status, s.remainingMs, s.actualWorkMs]).toEqual(['running', 17_000, 13_000]);
  });

  it('반복 일시정지·연타해도 시간이 이중 계산되지 않는다', () => {
    let s = started(sample);
    for (let i = 0; i < 5; i++) {
      s = apply(sample, s, { type: 'PAUSE', reason: 'user', now: i * 10_000 + 1_000 }, { type: 'PAUSE', reason: 'user', now: i * 10_000 + 1_000 });
      s = apply(sample, s, { type: 'RESUME', now: (i + 1) * 10_000 }, { type: 'RESUME', now: (i + 1) * 10_000 });
    }
    expect([s.actualWorkMs, s.remainingMs]).toEqual([5_000, 25_000]);
  });

  it('다음: 운동→준비→다음 운동, 건너뜀으로 기록', () => {
    let s = apply(sample, started(sample), { type: 'SKIP', now: 1_000 });
    expect([s.phase, s.stepIndex, s.outcomes.s0]).toEqual(['rest', 0, 'skipped']);
    s = apply(sample, s, { type: 'SKIP', now: 2_000 });
    expect([s.phase, s.stepIndex, s.remainingMs]).toEqual(['work', 1, 30_000]);
    expect([s.actualWorkMs, s.actualRestMs]).toEqual([1_000, 1_000]);
  });

  it('이전: 운동 중에는 처음부터, 준비 중에는 직전 운동 처음부터', () => {
    let s = apply(sample, started(sample), { type: 'PREVIOUS', now: 8_000 });
    expect([s.stepIndex, s.phase, s.remainingMs]).toEqual([0, 'work', 30_000]);
    s = apply(sample, s, tick(39_000), { type: 'PREVIOUS', now: 40_000 });
    expect([s.stepIndex, s.phase, s.remainingMs, s.outcomes.s0]).toEqual([0, 'work', 30_000, undefined]);
  });

  it('일시정지 상태에서 건너뛰면 일시정지가 유지된다', () => {
    const s = apply(sample, started(sample), { type: 'PAUSE', reason: 'user', now: 1_000 }, { type: 'SKIP', now: 2_000 }, tick(60_000));
    expect([s.status, s.phase, s.remainingMs]).toEqual(['paused', 'rest', 10_000]);
  });

  it('다음 영상이 준비되지 않았으면 PREPARING 에서 멈추고 로딩 시간은 제외', () => {
    let s = run(sample, { type: 'MEDIA_READY', exerciseId: 'a', now: 0 }, { type: 'START', now: 0 }, tick(45_000));
    expect([s.status, s.stepIndex, s.remainingMs]).toEqual(['preparing', 1, 30_000]);
    s = apply(sample, s, { type: 'MEDIA_READY', exerciseId: 'b', now: 50_000 }, tick(51_000));
    expect([s.status, s.remainingMs]).toEqual(['running', 29_000]);
  });

  it('영상 오류는 시계를 멈추고 재시도·건너뛰기가 가능', () => {
    let s = apply(sample, started(sample), { type: 'MEDIA_ERROR', exerciseId: 'a', now: 5_000 }, tick(50_000));
    expect([s.status, s.remainingMs]).toEqual(['media-error', 25_000]);
    const retried = apply(sample, s, { type: 'RETRY', now: 60_000 }, { type: 'MEDIA_READY', exerciseId: 'a', now: 61_000 }, tick(62_000));
    expect([retried.status, retried.remainingMs]).toEqual(['running', 24_000]);
    s = apply(sample, s, { type: 'SKIP', now: 60_000 });
    expect([s.status, s.phase]).toEqual(['running', 'rest']);
  });

  it('시작 전에 실패한 영상은 시작 직후 오류 상태', () => {
    const s = run(sample, { type: 'MEDIA_ERROR', exerciseId: 'a', now: 0 }, { type: 'START', now: 0 });
    expect(s.status).toBe('media-error');
  });

  it('지난 단계의 token 을 가진 미디어 오류는 무시', () => {
    const p = plan(['a', 5, 0], ['a', 5, 0]);
    const s = started(p);
    const next = apply(p, s, tick(5_000), { type: 'MEDIA_ERROR', exerciseId: 'a', now: 5_100, token: s.token });
    expect(next.status).toBe('running');
  });

  it('종료 후에는 어떤 이벤트도 상태를 바꾸지 않는다', () => {
    const s = apply(sample, started(sample), { type: 'STOP', now: 3_000 });
    expect([s.status, s.actualWorkMs]).toEqual(['stopped', 3_000]);
    expect(apply(sample, s, tick(500_000), { type: 'SKIP', now: 500_001 })).toBe(s);
  });

  it('복구하면 일시정지 상태이며 자동 진행하지 않는다', () => {
    const saved = apply(sample, started(sample), tick(12_000));
    let s = restore(JSON.parse(JSON.stringify(saved)) as TimerState);
    s = apply(sample, s, tick(900_000));
    expect([s.status, s.pauseReason, s.remainingMs]).toEqual(['paused', 'restored', 18_000]);
    s = apply(sample, s, { type: 'MEDIA_READY', exerciseId: 'a', now: 5 }, { type: 'RESUME', now: 10 }, tick(1_010));
    expect([s.status, s.remainingMs]).toEqual(['running', 17_000]);
  });
});
