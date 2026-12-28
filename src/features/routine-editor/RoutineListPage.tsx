import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Modal } from '../../components/ui';
import { formatClock, totals } from '../../core/routine';
import { deleteRoutine, duplicateRoutine, listRoutines } from '../../data/repository';
import type { Routine } from '../../types';

export function RoutineListPage() {
  const [routines, setRoutines] = useState<Routine[] | null>(null);
  const [doomed, setDoomed] = useState<Routine | null>(null);
  const reload = useCallback(async () => setRoutines((await listRoutines()).routines), []);
  useEffect(() => void reload(), [reload]);
  if (!routines) return <p>불러오는 중…</p>;
  return (
    <section className="card">
      <div className="heading">
        <h1>운동 설계</h1>
        <Link className="btn primary" to="/admin/routines/new">
          새 프로그램
        </Link>
      </div>
      {routines.length === 0 && <p>저장된 프로그램이 없습니다.</p>}
      <ul className="manage-list">
        {routines.map((r) => (
          <li key={r.id}>
            <span>
              <strong>{r.name}</strong> · {r.steps.length}종목 · {formatClock(totals(r.steps).total)}
            </span>
            <span className="actions">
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
