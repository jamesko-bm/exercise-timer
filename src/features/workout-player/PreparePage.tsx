import { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { useApp } from '../../app/context';
import { Thumb } from '../../components/ui';
import { loadMedia } from '../../core/media';
import { formatClock, totals } from '../../core/routine';
import { db } from '../../data/db';
import type { Routine } from '../../types';
import { unlockAudio } from './audio';
import { createSession, snapshot } from './session';

export function PreparePage() {
  const { routineId } = useParams();
  const { byId, settings } = useApp();
  const navigate = useNavigate();
  const [routine, setRoutine] = useState<Routine | null | undefined>(undefined);
  const [check, setCheck] = useState<{ done: boolean; failures: string[] }>({ done: false, failures: [] });
  const [attempt, setAttempt] = useState(0);
  const [starting, setStarting] = useState(false);

  useEffect(() => void db.routines.get(routineId ?? '').then((r) => setRoutine(r ?? null)), [routineId]);

  useEffect(() => {
    if (!routine) return;
    let alive = true;
    setCheck({ done: false, failures: [] });
    void (async () => {
      const failures: string[] = [];
      for (const id of new Set(routine.steps.map((s) => s.exerciseId))) {
        const exercise = byId.get(id);
        try {
          if (!exercise) throw new Error('등록되지 않은 종목입니다.');
          (await loadMedia(exercise)).release();
        } catch (error) {
          failures.push(`${exercise?.nameKo ?? id}: ${error instanceof Error ? error.message : '로드 실패'}`);
        }
      }
      if (alive) setCheck({ done: true, failures });
    })();
    return () => {
      alive = false;
    };
  }, [routine, byId, attempt]);

  if (routine === undefined) return <p>불러오는 중…</p>;
  if (routine === null) return <p>프로그램을 찾을 수 없습니다. <Link to="/">홈으로</Link></p>;

  const start = async () => {
    setStarting(true);
    unlockAudio();
    if (settings.fullscreenOnStart) await document.documentElement.requestFullscreen?.().catch(() => undefined);
    navigate(`/session/${await createSession(snapshot(routine, byId))}`);
  };
  const sum = totals(routine.steps);

  return (
    <section className="card">
      <h1>{routine.name}</h1>
      <p className="totals">
        {routine.steps.length}종목 · 운동 {sum.work}초 · 준비 {sum.rest}초 · 전체 {formatClock(sum.total)}
      </p>
      <ol className="step-preview">
        {routine.steps.map((s) => (
          <li key={s.id}>
            <Thumb exercise={byId.get(s.exerciseId)} />
            <span>
              {byId.get(s.exerciseId)?.nameKo ?? s.exerciseId} · 운동 {s.workSec}초{s.restSec > 0 ? ` · 준비 ${s.restSec}초` : ''}
            </span>
          </li>
        ))}
      </ol>
      {!check.done && <p role="status">영상 확인 중…</p>}
      {check.failures.length > 0 && (
        <div role="alert" className="banner warn">
          <ul>
            {check.failures.map((f) => (
              <li key={f}>{f}</li>
            ))}
          </ul>
          <button type="button" onClick={() => setAttempt((n) => n + 1)}>
            다시 확인
          </button>
        </div>
      )}
      <div className="actions bottom">
        <button type="button" className="primary big" disabled={!check.done || check.failures.length > 0 || starting} onClick={() => void start()}>
          시작
        </button>
        <Link className="btn" to="/">
          뒤로
        </Link>
      </div>
    </section>
  );
}
