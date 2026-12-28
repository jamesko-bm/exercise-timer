import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useApp } from '../../app/context';
import { Thumb } from '../../components/ui';
import { formatClock, totals } from '../../core/routine';
import { isFinished } from '../../core/timer/machine';
import { db, type SessionRecord } from '../../data/db';
import { listRoutines } from '../../data/repository';
import type { Routine } from '../../types';
import { unlockAudio } from '../workout-player/audio';
import { createSession, snapshot } from '../workout-player/session';

export function HomePage() {
  const { byId, catalogError, settings } = useApp();
  const [starting, setStarting] = useState(false);
  const navigate = useNavigate();
  const [data, setData] = useState<{ routines: Routine[]; invalid: number } | null>(null);
  const [openId, setOpenId] = useState<string | null>(null);
  const [unfinished, setUnfinished] = useState<SessionRecord | null>(null);

  const reload = useCallback(async () => {
    setData(await listRoutines());
    const latest = await db.sessions.orderBy('updatedAt').last();
    setUnfinished(latest && !isFinished(latest.state) && latest.state.status !== 'idle' ? latest : null);
  }, []);
  useEffect(() => void reload(), [reload]);

  // 확인 화면 없이 바로 시작. 영상 로드와 오류 처리는 실행 화면이 맡는다.
  const start = async (routine: Routine) => {
    setStarting(true);
    unlockAudio();
    if (settings.fullscreenOnStart) await document.documentElement.requestFullscreen?.().catch(() => undefined);
    navigate(`/session/${await createSession(snapshot(routine, byId))}`);
  };

  if (!data) return <p>불러오는 중…</p>;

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
      {data.routines.length === 0 ? (
        <section className="empty">
          <h1>저장된 프로그램이 없습니다</h1>
          <p>운동을 골라 시간과 순서를 정하면 여기에서 시작할 수 있습니다.</p>
          <Link className="btn primary" to="/admin/routines/new">
            새 운동 등록
          </Link>
        </section>
      ) : (
        <section aria-label="프로그램 목록" className="card">
          <h1>운동 프로그램</h1>
          <ul className="program-list">
            {data.routines.map((r, i) => {
              const t = totals(r.steps);
              const open = r.id === openId;
              const missing = r.steps.filter((s) => !byId.get(s.exerciseId)?.video);
              return (
                <li key={r.id}>
                  <div className="program-head">
                    <button type="button" className="program-toggle" aria-expanded={open} onClick={() => setOpenId(open ? null : r.id)}>
                      <span aria-hidden="true">{open ? '▼' : '▶'}</span>
                      <span>
                        <strong>
                          {i + 1}. {r.name}
                        </strong>
                        <small>
                          {r.steps.length}종목 · 총 {formatClock(t.total)} · {new Date(r.updatedAt).toLocaleDateString('ko-KR')} 수정
                        </small>
                      </span>
                    </button>
                    <button type="button" className="primary" disabled={missing.length > 0 || starting} onClick={() => void start(r)}>
                      시작
                    </button>
                  </div>
                  {missing.length > 0 && (
                    <p role="alert" className="banner warn">
                      영상이 없는 종목: {missing.map((s) => byId.get(s.exerciseId)?.nameKo ?? s.exerciseId).join(', ')} — 해결한 뒤 시작할 수 있습니다.
                    </p>
                  )}
                  {open && (
                    <div className="program-body">
                      {r.description && <p className="routine-memo">{r.description}</p>}
                      <ol className="step-preview">
                        {r.steps.map((s, n) => (
                          <li key={s.id}>
                            <b>{n + 1}.</b>
                            <Thumb exercise={byId.get(s.exerciseId)} />
                            <span>
                              <strong>{byId.get(s.exerciseId)?.nameKo ?? '알 수 없는 종목'}</strong>
                              <br />
                              운동 {s.workSec}초{s.restSec > 0 ? ` · 휴식 ${s.restSec}초` : ''}
                              {s.memo && <small className="routine-memo">{s.memo}</small>}
                            </span>
                          </li>
                        ))}
                      </ol>
                      <p className="totals">
                        운동 {t.work}초 · 휴식 {t.rest}초 · 전체 {t.total}초
                      </p>
                    </div>
                  )}
                </li>
              );
            })}
          </ul>
        </section>
      )}
    </>
  );
}
