import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useApp } from '../../app/context';
import { UpDown, useDragSort } from '../../components/Sortable';
import { Modal } from '../../components/ui';
import { applyOrder, loadOrder, ROUTINE_ORDER_KEY, storeOrder } from '../../core/order';
import { formatClock, move, totals } from '../../core/routine';
import { deleteRoutine, duplicateRoutine, listRoutines } from '../../data/repository';
import type { Routine } from '../../types';
import { unlockAudio } from '../workout-player/audio';
import { createSession, snapshot } from '../workout-player/session';

export function RoutineListPage() {
  const [routines, setRoutines] = useState<Routine[] | null>(null);
  const [doomed, setDoomed] = useState<Routine | null>(null);
  const reload = useCallback(async () => setRoutines(applyOrder((await listRoutines()).routines, loadOrder(ROUTINE_ORDER_KEY), 'first')), []);
  useEffect(() => void reload(), [reload]);
  const reorder = (from: number, to: number) => {
    if (!routines) return;
    const next = move(routines, from, to);
    storeOrder(ROUTINE_ORDER_KEY, next.map((r) => r.id));
    setRoutines(next);
  };
  const sort = useDragSort(reorder);
  const { byId, settings } = useApp();
  const navigate = useNavigate();
  const [starting, setStarting] = useState(false);
  // 운동 시작 화면의 [시작]과 같이 확인 화면 없이 바로 시작한다.
  const start = async (routine: Routine) => {
    setStarting(true);
    unlockAudio();
    if (settings.fullscreenOnStart) await document.documentElement.requestFullscreen?.().catch(() => undefined);
    navigate(`/session/${await createSession(snapshot(routine, byId))}`);
  };
  if (!routines) return <p>불러오는 중…</p>;
  return (
    <section className="card">
      <div className="heading">
        <h1>운동 프로그램 목록</h1>
        <Link className="btn primary" to="/admin/routines/new">
          새 운동 등록
        </Link>
      </div>
      {routines.length === 0 && <p>저장된 프로그램이 없습니다.</p>}
      <ul className="manage-list" data-sort-group>
        {routines.map((r, i) => (
          <li key={r.id} {...sort.item(i)}>
            <span {...sort.handle(i)} title="끌어서 순서 변경" aria-hidden="true">
              ⠿
            </span>
            <span className="routine-name">
              {i + 1}. <strong>{r.name}</strong> · {r.steps.length}종목 · {formatClock(totals(r.steps).total)}
              {r.description && <small className="routine-memo">{r.description}</small>}
            </span>
            <span className="actions">
              <button
                type="button"
                className="primary"
                aria-label={`${r.name} 시작`}
                disabled={starting || r.steps.some((s) => !byId.get(s.exerciseId)?.video)}
                onClick={() => void start(r)}
              >
                시작
              </button>
              <UpDown name={r.name} index={i} count={routines.length} onMove={reorder} />
              <Link className="btn" to={`/admin/routines/${r.id}`}>
                편집
              </Link>
              <button type="button" onClick={async () => (await duplicateRoutine(r), reload())}>
                복제
              </button>
              <button type="button" className="danger" onClick={() => setDoomed(r)}>
                삭제
              </button>
            </span>
          </li>
        ))}
      </ul>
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
    </section>
  );
}
