import { useCallback, useEffect, useRef, useState } from 'react';
import { loadMedia, type LoadedMedia } from '../../core/media';
import { isFinished, reduce, restore, type TimerAction, type TimerState } from '../../core/timer/machine';
import { db, type SessionRecord } from '../../data/db';
import { saveSession } from '../../data/repository';
import type { ExerciseInfo } from '../../types';

export const clock = () => performance.now();

export type Ownership = 'pending' | 'owner' | 'blocked';

/** 탭 하나만 실행을 소유한다(Web Locks 미지원 브라우저는 그대로 진행). */
function useOwnership(): Ownership {
  const [ownership, setOwnership] = useState<Ownership>('pending');
  useEffect(() => {
    if (!navigator.locks) return setOwnership('owner');
    const abort = new AbortController();
    let release: (() => void) | null = null;
    let disposed = false;
    const timer = setTimeout(() => setOwnership('blocked'), 600);
    navigator.locks
      .request('exercise-timer-session', { signal: abort.signal }, () => {
        // 정리된 뒤에 승인된 요청은 바로 반납한다(abort 만으로는 막히지 않음).
        if (disposed) return undefined;
        clearTimeout(timer);
        setOwnership('owner');
        return new Promise<void>((resolve) => (release = resolve));
      })
      .catch(() => undefined);
    return () => {
      disposed = true;
      clearTimeout(timer);
      if (release) release();
      else abort.abort();
    };
  }, []);
  return ownership;
}

export function useSession(sessionId: string, byId: ReadonlyMap<string, ExerciseInfo>) {
  const ownership = useOwnership();
  const [record, setRecord] = useState<SessionRecord | null | undefined>(undefined);
  const [state, setState] = useState<TimerState | null>(null);
  const [media, setMedia] = useState<ReadonlyMap<string, LoadedMedia>>(new Map());
  const [saveFailed, setSaveFailed] = useState(false);
  const stateRef = useRef<TimerState | null>(null);
  const recordRef = useRef<SessionRecord | null>(null);
  const queue = useRef(Promise.resolve());
  const savedAt = useRef(0);
  const mediaRef = useRef(new Map<string, LoadedMedia>());

  const persist = useCallback((next: TimerState) => {
    const base = recordRef.current;
    if (!base) return;
    const now = new Date().toISOString();
    const updated = { ...base, state: next, revision: base.revision + 1, updatedAt: now, endedAt: isFinished(next) ? (base.endedAt ?? now) : null };
    recordRef.current = updated;
    savedAt.current = clock();
    queue.current = queue.current
      .then(() => saveSession(updated))
      .then(() => setSaveFailed(false))
      .catch(() => setSaveFailed(true));
  }, []);

  const dispatch = useCallback(
    (action: TimerAction) => {
      const current = stateRef.current;
      const plan = recordRef.current?.plan;
      if (!current || !plan) return;
      const next = reduce(current, action, plan);
      if (next === current) return;
      stateRef.current = next;
      setState(next);
      const important = next.status !== current.status || next.token !== current.token || next.durationMs !== current.durationMs;
      if (important || clock() - savedAt.current >= 1000) persist(next);
    },
    [persist],
  );

  const loadOne = useCallback(
    async (exerciseId: string) => {
      try {
        const exercise = byId.get(exerciseId);
        if (!exercise) throw new Error('missing');
        const loaded = await loadMedia(exercise);
        mediaRef.current.get(exerciseId)?.release();
        mediaRef.current.set(exerciseId, loaded);
        setMedia(new Map(mediaRef.current));
        dispatch({ type: 'MEDIA_READY', exerciseId, now: clock() });
      } catch {
        dispatch({ type: 'MEDIA_ERROR', exerciseId, now: clock() });
      }
    },
    [byId, dispatch],
  );

  useEffect(() => {
    if (ownership !== 'owner') return;
    let alive = true;
    const cache = mediaRef.current;
    void (async () => {
      const found = await db.sessions.get(sessionId);
      if (!alive) return;
      if (!found) return setRecord(null);
      const fresh = found.state.status === 'idle';
      const initial = fresh ? found.state : restore(found.state);
      recordRef.current = found;
      stateRef.current = initial;
      setRecord(found);
      setState(initial);
      if (isFinished(initial)) return;
      for (const id of new Set(found.plan.steps.map((s) => s.exerciseId))) await loadOne(id);
      if (!alive) return;
      if (fresh) {
        dispatch({ type: 'START', now: clock() });
        if (document.hidden) dispatch({ type: 'PAUSE', reason: 'hidden', now: clock() });
      }
    })();
    return () => {
      alive = false;
      cache.forEach((m) => m.release());
      cache.clear();
    };
  }, [ownership, sessionId, loadOne, dispatch]);

  useEffect(() => {
    const tick = setInterval(() => dispatch({ type: 'TICK', now: clock() }), 100);
    const hide = () => {
      dispatch({ type: 'PAUSE', reason: 'hidden', now: clock() });
      if (stateRef.current) persist(stateRef.current);
    };
    const visibility = () => document.hidden && hide();
    document.addEventListener('visibilitychange', visibility);
    window.addEventListener('pagehide', hide);
    return () => {
      clearInterval(tick);
      document.removeEventListener('visibilitychange', visibility);
      window.removeEventListener('pagehide', hide);
      // 화면 이동 시 시간을 멈추고 저장
      dispatch({ type: 'PAUSE', reason: 'user', now: clock() });
    };
  }, [dispatch, persist]);

  return { ownership, record, state, media, dispatch, loadOne, saveFailed };
}
