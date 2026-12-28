import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useApp } from '../../app/context';
import { Thumb } from '../../components/ui';
import { formatClock, totals } from '../../core/routine';
import { isFinished } from '../../core/timer/machine';
import { db, type SessionRecord } from '../../data/db';
import { duplicateRoutine, listRoutines } from '../../data/repository';
import type { Routine } from '../../types';

export function HomePage() {
  const { byId, catalogError } = useApp();
  const navigate = useNavigate();
  const [data, setData] = useState<{ routines: Routine[]; invalid: number } | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [unfinished, setUnfinished] = useState<SessionRecord | null>(null);

  const reload = useCallback(async () => {
    setData(await listRoutines());
    const latest = await db.sessions.orderBy('updatedAt').last();
    setUnfinished(latest && !isFinished(latest.state) && latest.state.status !== 'idle' ? latest : null);
  }, []);
  useEffect(() => void reload(), [reload]);

  if (!data) return <p>불러오는 중…</p>;
  const selected = data.routines.find((r) => r.id === selectedId) ?? data.routines[0];
  const missing = selected ? selected.steps.filter((s) => !byId.get(s.exerciseId)?.video) : [];

  return (
    <>
      {catalogError && <p role="alert" className="banner warn">{catalogError}</p>}
      {data.invalid > 0 && <p role="alert" className="banner warn">손상된 프로그램 {data.invalid}개를 목록에서 제외했습니다(데이터는 보존).</p>}
      {unfinished && (
        <p className="banner">
          끝나지 않은 운동이 있습니다: <b>{unfinished.plan.name}</b>
          <Link className="btn" to={`/session/${unfinished.id}`}>
            이어하기
          </Link>
          <button
            type="button"
            onClick={async () => {
              await db.sessions.delete(unfinished.id);
              await reload();
            }}
          >
            기록 지우기
          </button>
        </p>
      )}
      {!selected ? (
        <section className="empty">
          <h1>저장된 프로그램이 없습니다</h1>
          <p>운동을 골라 시간과 순서를 정하면 여기에서 시작할 수 있습니다.</p>
          <Link className="btn primary" to="/admin/routines/new">
            새 운동 설계
          </Link>
        </section>
      ) : (
        <div className="split">
          <section aria-label="프로그램 목록" className="card">
            <h1>운동 프로그램</h1>
            <ul className="routine-list">
              {data.routines.map((r) => {
                const t = totals(r.steps);
                return (
                  <li key={r.id}>
                    <button type="button" aria-pressed={r.id === selected.id} onClick={() => setSelectedId(r.id)}>
                      <strong>{r.name}</strong>
                      <span>
                        {r.steps.length}종목 · 총 {formatClock(t.total)} · {new Date(r.updatedAt).toLocaleDateString('ko-KR')} 수정
                      </span>
                    </button>
                  </li>
                );
              })}
            </ul>
          </section>
          <section aria-label="선택한 프로그램" className="card">
            <h2>{selected.name}</h2>
            <p>{selected.description}</p>
            <ol className="step-preview">
              {selected.steps.map((s) => (
                <li key={s.id}>
                  <Thumb exercise={byId.get(s.exerciseId)} />
                  <span>
                    <strong>{byId.get(s.exerciseId)?.nameKo ?? '알 수 없는 종목'}</strong>
                    <br />
                    운동 {s.workSec}초{s.restSec > 0 ? ` · 휴식 ${s.restSec}초` : ''}
                  </span>
                </li>
              ))}
            </ol>
            <p className="totals">
              운동 {totals(selected.steps).work}초 · 휴식 {totals(selected.steps).rest}초 · 전체 {totals(selected.steps).total}초
            </p>
            {missing.length > 0 && (
              <p role="alert" className="banner warn">
                영상이 없는 종목: {missing.map((s) => byId.get(s.exerciseId)?.nameKo ?? s.exerciseId).join(', ')} — 해결한 뒤 시작할 수 있습니다.
              </p>
            )}
            <div className="actions">
              <button type="button" className="primary" disabled={missing.length > 0} onClick={() => navigate(`/workout/${selected.id}`)}>
                시작
              </button>
              <Link className="btn" to={`/admin/routines/${selected.id}`}>
                운동 설계
              </Link>
              <button
                type="button"
                onClick={async () => {
                  const copy = await duplicateRoutine(selected);
                  await reload();
                  setSelectedId(copy.id);
                }}
              >
                설계 복제
              </button>
              <Link className="btn" to="/admin/exercises">
                운동 목록
              </Link>
            </div>
          </section>
        </div>
      )}
    </>
  );
}
