import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useApp } from '../../app/context';
import { UpDown, useDragSort } from '../../components/Sortable';
import { Modal, Thumb } from '../../components/ui';
import { applyOrder, loadOrder, ROUTINE_ORDER_KEY, storeOrder } from '../../core/order';
import { formatClock, move, totals } from '../../core/routine';
import { isFinished } from '../../core/timer/machine';
import { db, type SessionRecord } from '../../data/db';
import { deleteRoutine, duplicateRoutine, listRoutines } from '../../data/repository';
import type { Routine } from '../../types';
import { unlockAudio } from '../workout-player/audio';
import { createSession, snapshot } from '../workout-player/session';

export function RoutineListPage() {
  const { byId, catalogError, settings } = useApp();
  const [starting, setStarting] = useState(false);
  const navigate = useNavigate();
  const [data, setData] = useState<{ routines: Routine[]; invalid: number } | null>(null);
  const [openId, setOpenId] = useState<string | null>(null);
  const [doomed, setDoomed] = useState<Routine | null>(null);
  const [unfinished, setUnfinished] = useState<SessionRecord | null>(null);

  const reload = useCallback(async () => {
    const listed = await listRoutines();
    setData({ ...listed, routines: applyOrder(listed.routines, loadOrder(ROUTINE_ORDER_KEY), 'first') });
    const latest = await db.sessions.orderBy('updatedAt').last();
    setUnfinished(latest && !isFinished(latest.state) && latest.state.status !== 'idle' ? latest : null);
  }, []);
  useEffect(() => void reload(), [reload]);

  const reorder = (from: number, to: number) => {
    if (!data) return;
    const routines = move(data.routines, from, to);
    storeOrder(ROUTINE_ORDER_KEY, routines.map((r) => r.id));
    setData({ ...data, routines });
  };
  const sort = useDragSort(reorder);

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
          <div className="heading">
            <h1>운동 프로그램 목록</h1>
            <Link className="btn primary" to="/admin/routines/new">
              새 운동 등록
            </Link>
          </div>
          <ul className="program-list" data-sort-group>
            {data.routines.map((r, i) => {
              const t = totals(r.steps);
              const open = r.id === openId;
              const missing = r.steps.filter((s) => !byId.get(s.exerciseId)?.video);
              return (
                <li key={r.id} {...sort.item(i)}>
                  <div className="program-head">
                    <span {...sort.handle(i)} title="끌어서 순서 변경" aria-hidden="true">
                      ⠿
                    </span>
                    <button type="button" className="program-toggle" aria-expanded={open} onClick={() => setOpenId(open ? null : r.id)}>
                      <span aria-hidden="true">{open ? '▼' : '▶'}</span>
                      <span>
                        <strong>
                          {i + 1}. {r.name}
                        </strong>
                        <small>
                          {r.steps.length}종목 · 총 {formatClock(t.total)} · {new Date(r.updatedAt).toLocaleDateString('ko-KR')} 수정
                        </small>
                        {r.description && <small className="routine-memo">{r.description}</small>}
                      </span>
                    </button>
                  </div>
                  <div className="program-actions">
                    <button type="button" className="primary" disabled={missing.length > 0 || starting} onClick={() => void start(r)}>
                      시작
                    </button>
                    <UpDown name={r.name} index={i} count={data.routines.length} onMove={reorder} />
                    <Link className="btn" to={`/admin/routines/${r.id}`}>
                      편집
                    </Link>
                    <button type="button" onClick={async () => (await duplicateRoutine(r), reload())}>
                      복제
                    </button>
                    <button type="button" className="danger" onClick={() => setDoomed(r)}>
                      삭제
                    </button>
                  </div>
                  {missing.length > 0 && (
                    <p role="alert" className="banner warn">
                      영상이 없는 종목: {missing.map((s) => byId.get(s.exerciseId)?.nameKo ?? s.exerciseId).join(', ')} — 해결한 뒤 시작할 수 있습니다.
                    </p>
                  )}
                  {open && (
                    <div className="program-body">
                      <ol className="step-preview">
                        {r.steps.map((s, n) => (
                          <li key={s.id}>
                            <b>{n + 1}.</b>
                            <Thumb exercise={byId.get(s.exerciseId)} />
                            <span>
                              <strong>{byId.get(s.exerciseId)?.nameKo ?? '알 수 없는 종목'}</strong>
                              <br />
                              운동 {s.workSec}초{s.restSec > 0 ? ` · 준비 ${s.restSec}초` : ''}
                              {s.memo && <small className="routine-memo">{s.memo}</small>}
                              {s.restSec > 0 && s.restMemo && <small className="routine-memo">준비: {s.restMemo}</small>}
                            </span>
                          </li>
                        ))}
                      </ol>
                      <p className="totals">
                        운동 {t.work}초 · 준비 {t.rest}초 · 전체 {t.total}초
                      </p>
                    </div>
                  )}
                </li>
              );
            })}
          </ul>
        </section>
      )}
      {doomed && (
        <Modal title="프로그램 삭제" onClose={() => setDoomed(null)}>
          <p>‘{doomed.name}’ 프로그램을 삭제할까요? 되돌릴 수 없습니다.</p>
          <div className="actions">
            <button
              type="button"
              className="danger"
              onClick={async () => {
                await deleteRoutine(doomed.id);
                setDoomed(null);
                await reload();
              }}
            >
              삭제 확인
            </button>
            <button type="button" onClick={() => setDoomed(null)}>
              취소
            </button>
          </div>
        </Modal>
      )}
    </>
  );
}
