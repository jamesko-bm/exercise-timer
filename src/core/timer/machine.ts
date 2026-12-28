import type { RoutineSnapshot } from '../../types';

/**
 * 순수 타이머 상태 기계. 시간은 항상 이벤트의 now(monotonic ms)로 주입한다.
 * 실행 중의 진실값은 deadline 이며 remainingMs 는 마지막 계산값이다.
 */
export type Phase = 'work' | 'rest';
export type Status = 'idle' | 'preparing' | 'running' | 'paused' | 'media-error' | 'completed' | 'stopped';
export type PauseReason = 'user' | 'hidden' | 'buffering' | 'autoplay' | 'confirm' | 'restored';
export type StepOutcome = 'completed' | 'skipped';

export interface SessionEvent {
  stepId: string;
  phase: Phase;
  type: 'completed' | 'skipped' | 'restarted' | 'paused' | 'resumed' | 'stopped' | 'media-error';
  at: number;
  reason?: string;
}

export interface TimerState {
  status: Status;
  pauseReason: PauseReason | null;
  /** 일시정지 직전 상태 */
  resumeStatus: 'running' | 'preparing';
  stepIndex: number;
  phase: Phase;
  durationMs: number;
  remainingMs: number;
  deadline: number;
  accountedAt: number;
  /** 단계 진입마다 증가. 지난 단계의 미디어 이벤트를 걸러낸다. */
  token: number;
  actualWorkMs: number;
  actualRestMs: number;
  /** 진행 중 +/- 로 늘리거나 줄인 시간의 합. 예전 기록에는 없다. */
  adjustedMs?: number;
  outcomes: Record<string, StepOutcome>;
  events: SessionEvent[];
  readyIds: string[];
  failedIds: string[];
}

export type TimerAction =
  | { type: 'START'; now: number }
  | { type: 'MEDIA_READY'; exerciseId: string; now: number }
  | { type: 'MEDIA_ERROR'; exerciseId: string; now: number; token?: number }
  | { type: 'RETRY'; now: number }
  | { type: 'TICK'; now: number }
  | { type: 'PAUSE'; now: number; reason: PauseReason }
  | { type: 'RESUME'; now: number }
  | { type: 'SKIP'; now: number }
  | { type: 'ADJUST'; now: number; deltaMs: number }
  | { type: 'PREVIOUS'; now: number }
  | { type: 'STOP'; now: number };

export const initialState: TimerState = {
  status: 'idle',
  pauseReason: null,
  resumeStatus: 'running',
  stepIndex: 0,
  phase: 'work',
  durationMs: 0,
  remainingMs: 0,
  deadline: 0,
  accountedAt: 0,
  token: 0,
  actualWorkMs: 0,
  actualRestMs: 0,
  outcomes: {},
  events: [],
  readyIds: [],
  failedIds: [],
};

const MAX_EVENTS = 500;
const MIN_PHASE_LEFT_MS = 1000;
const MAX_PHASE_LEFT_MS = 3600_000;

export const isFinished = (s: TimerState) => s.status === 'completed' || s.status === 'stopped';

function log(state: TimerState, plan: RoutineSnapshot, type: SessionEvent['type'], at: number, reason?: string): SessionEvent[] {
  const step = plan.steps[state.stepIndex];
  if (!step) return state.events;
  const event: SessionEvent = { stepId: step.id, phase: state.phase, type, at, ...(reason ? { reason } : {}) };
  return [...state.events.slice(-(MAX_EVENTS - 1)), event];
}

/** 실행 중 흐른 시간을 누적하고 remaining 을 갱신 */
function account(state: TimerState, now: number): TimerState {
  if (state.status !== 'running') return state;
  const until = Math.min(now, state.deadline);
  const spent = Math.max(0, until - state.accountedAt);
  return {
    ...state,
    accountedAt: Math.max(state.accountedAt, until),
    remainingMs: Math.max(0, state.deadline - now),
    actualWorkMs: state.actualWorkMs + (state.phase === 'work' ? spent : 0),
    actualRestMs: state.actualRestMs + (state.phase === 'rest' ? spent : 0),
  };
}

/** 새 단계 진입. hold 면 일시정지 상태를 유지한 채 단계만 바꾼다. */
function enter(state: TimerState, plan: RoutineSnapshot, stepIndex: number, phase: Phase, at: number): TimerState {
  const step = plan.steps[stepIndex]!;
  const durationMs = (phase === 'work' ? step.workSec : step.restSec) * 1000;
  const hold = state.status === 'paused';
  const failed = phase === 'work' && state.failedIds.includes(step.exerciseId);
  const ready = phase === 'rest' || state.readyIds.includes(step.exerciseId);
  const runnable = ready ? 'running' : 'preparing';
  return {
    ...state,
    stepIndex,
    phase,
    durationMs,
    remainingMs: durationMs,
    token: state.token + 1,
    accountedAt: at,
    deadline: at + durationMs,
    status: failed ? 'media-error' : hold ? 'paused' : runnable,
    pauseReason: hold && !failed ? state.pauseReason : null,
    resumeStatus: runnable,
  };
}

/** 지금 단계의 남은 시간만 늘리거나 줄인다. 1초 아래로는 줄이지 않는다(끝내기는 건너뛰기). */
function adjust(state: TimerState, deltaMs: number): TimerState {
  const floor = Math.min(state.remainingMs, MIN_PHASE_LEFT_MS);
  const remainingMs = Math.max(floor, Math.min(MAX_PHASE_LEFT_MS, state.remainingMs + deltaMs));
  const applied = remainingMs - state.remainingMs;
  if (!applied) return state;
  return {
    ...state,
    remainingMs,
    durationMs: state.durationMs + applied,
    deadline: state.status === 'running' ? state.deadline + applied : state.deadline,
    adjustedMs: (state.adjustedMs ?? 0) + applied,
  };
}

/** 현재 단계를 끝내고 다음으로 */
function advance(state: TimerState, plan: RoutineSnapshot, at: number, how: StepOutcome): TimerState {
  const step = plan.steps[state.stepIndex]!;
  let next: TimerState = { ...state, events: log(state, plan, how, at) };
  if (state.phase === 'work') {
    next.outcomes = { ...next.outcomes, [step.id]: how };
    if (step.restSec > 0) return enter(next, plan, state.stepIndex, 'rest', at);
  }
  if (state.stepIndex + 1 < plan.steps.length) return enter(next, plan, state.stepIndex + 1, 'work', at);
  next = { ...next, status: 'completed', pauseReason: null, remainingMs: 0, token: state.token + 1 };
  return next;
}

/** deadline 을 지난 모든 단계 처리. 초과 시간은 다음 단계로 이월된다. */
function catchUp(state: TimerState, plan: RoutineSnapshot, now: number): TimerState {
  let current = account(state, now);
  for (let i = 0; i <= plan.steps.length * 2; i++) {
    if (current.status !== 'running' || now < current.deadline) break;
    current = account(advance(current, plan, current.deadline, 'completed'), now);
  }
  return current;
}

export function reduce(state: TimerState, action: TimerAction, plan: RoutineSnapshot): TimerState {
  const now = action.now;
  if (isFinished(state)) return state;

  if (action.type === 'MEDIA_READY') {
    const readyIds = state.readyIds.includes(action.exerciseId) ? state.readyIds : [...state.readyIds, action.exerciseId];
    const failedIds = state.failedIds.filter((id) => id !== action.exerciseId);
    const next = { ...state, readyIds, failedIds };
    if (plan.steps[state.stepIndex]?.exerciseId !== action.exerciseId) return next;
    if (state.status === 'preparing')
      return { ...next, status: 'running', deadline: now + state.remainingMs, accountedAt: now };
    if (state.status === 'paused' && state.resumeStatus === 'preparing') return { ...next, resumeStatus: 'running' };
    return next;
  }

  if (state.status === 'idle') {
    if (action.type === 'MEDIA_ERROR')
      return { ...state, failedIds: [...new Set([...state.failedIds, action.exerciseId])] };
    if (action.type !== 'START' || plan.steps.length === 0) return state;
    return enter(state, plan, 0, 'work', now);
  }

  const current = catchUp(state, plan, now);
  if (isFinished(current)) return current;
  const step = plan.steps[current.stepIndex]!;

  switch (action.type) {
    case 'TICK':
      return current;
    case 'PAUSE': {
      if (current.status !== 'running' && current.status !== 'preparing') return current;
      return {
        ...current,
        status: 'paused',
        pauseReason: action.reason,
        resumeStatus: current.status,
        events: log(current, plan, 'paused', now, action.reason),
      };
    }
    case 'RESUME': {
      if (current.status !== 'paused') return current;
      const ready = current.phase === 'rest' || current.readyIds.includes(step.exerciseId);
      return {
        ...current,
        status: ready ? 'running' : 'preparing',
        pauseReason: null,
        deadline: now + current.remainingMs,
        accountedAt: now,
        events: log(current, plan, 'resumed', now),
      };
    }
    case 'SKIP':
      return advance(current, plan, now, 'skipped');
    case 'ADJUST':
      return adjust(current, action.deltaMs);
    case 'PREVIOUS': {
      const outcomes = { ...current.outcomes };
      delete outcomes[step.id];
      // 처음부터 다시 하므로 지금 단계에서 조정한 시간은 뺀다
      const planned = (current.phase === 'work' ? step.workSec : step.restSec) * 1000;
      const adjustedMs = (current.adjustedMs ?? 0) - (current.durationMs - planned);
      return enter({ ...current, adjustedMs, outcomes, events: log(current, plan, 'restarted', now) }, plan, current.stepIndex, 'work', now);
    }
    case 'STOP':
      return { ...current, status: 'stopped', pauseReason: null, events: log(current, plan, 'stopped', now) };
    case 'MEDIA_ERROR': {
      if (action.token !== undefined && action.token !== current.token) return current;
      const failedIds = current.failedIds.includes(action.exerciseId)
        ? current.failedIds
        : [...current.failedIds, action.exerciseId];
      const readyIds = current.readyIds.filter((id) => id !== action.exerciseId);
      const next = { ...current, failedIds, readyIds };
      if (current.phase !== 'work' || step.exerciseId !== action.exerciseId) return next;
      return { ...next, status: 'media-error', pauseReason: null, events: log(current, plan, 'media-error', now) };
    }
    case 'RETRY': {
      if (current.status !== 'media-error') return current;
      return { ...current, status: 'preparing', failedIds: current.failedIds.filter((id) => id !== step.exerciseId) };
    }
    default:
      return current;
  }
}

/** 새로고침 복구: 저장된 값으로 일시정지 상태를 만든다. 이전 monotonic 시각은 버린다. */
export function restore(saved: TimerState): TimerState {
  if (isFinished(saved) || saved.status === 'idle') return saved;
  return {
    ...saved,
    status: 'paused',
    pauseReason: 'restored',
    resumeStatus: 'preparing',
    deadline: 0,
    accountedAt: 0,
    readyIds: [],
    failedIds: [],
  };
}
