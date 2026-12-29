import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Modal } from '../../components/ui';
import { formatClock } from '../../core/routine';
import { db, type SessionRecord } from '../../data/db';

const when = (iso: string) => new Date(iso).toLocaleString('ko-KR', { dateStyle: 'medium', timeStyle: 'short' });

/** 끝난 운동(완료·중단)의 기록. 번호는 오래된 것부터 매기고 최근 것을 위에 보여 준다. */
export function HistoryPage() {
  const [items, setItems] = useState<{ records: SessionRecord[]; programs: Set<string> } | null>(null);
  const [doomed, setDoomed] = useState<SessionRecord | null>(null);
  const reload = useCallback(async () => {
    const records = (await db.sessions.toArray())
      .filter((s) => s.endedAt !== null)
      .sort((a, b) => a.startedAt.localeCompare(b.startedAt));
    setItems({ records, programs: new Set(await db.routines.toCollection().primaryKeys()) });
  }, []);
  useEffect(() => void reload(), [reload]);
  if (!items) return <p>불러오는 중…</p>;
  const { records, programs } = items;
  return (
    <section className="card">
      <h1>운동 이력</h1>
      {records.length === 0 && <p>아직 마친 운동이 없습니다.</p>}
      <ul className="manage-list">
        {records
          .map((r, i) => (
            <li key={r.id} data-testid="history">
              <span className="routine-name">
                {i + 1}. <strong>{r.plan.name}</strong>
                {r.state.status === 'stopped' && ' (중단)'}
                <small className="routine-memo">
                  {when(r.startedAt)} · 소요시간 {formatClock((r.state.actualWorkMs + r.state.actualRestMs) / 1000)}
                </small>
              </span>
              <span className="actions">
                {programs.has(r.plan.routineId) ? (
                  <Link className="btn" to={`/admin/routines/${r.plan.routineId}`} aria-label={`${i + 1}번 프로그램으로 이동`}>
                    프로그램으로 이동
                  </Link>
                ) : (
                  <small>삭제된 프로그램</small>
                )}
                <button type="button" className="danger" aria-label={`${i + 1}번 이력 삭제`} onClick={() => setDoomed(r)}>
                  삭제
                </button>
              </span>
            </li>
          ))
          .reverse()}
      </ul>
      {doomed && (
        <Modal title="이력 삭제" onClose={() => setDoomed(null)}>
          <p>
            {when(doomed.startedAt)}의 ‘{doomed.plan.name}’ 기록을 삭제할까요? 되돌릴 수 없습니다.
          </p>
          <div className="actions">
            <button
              type="button"
              className="danger"
              onClick={async () => {
                await db.sessions.delete(doomed.id);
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
