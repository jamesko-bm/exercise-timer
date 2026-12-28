import { useEffect, useRef, useState } from 'react';
import { Link, useBlocker, useNavigate, useParams } from 'react-router-dom';
import { useApp } from '../../app/context';
import { useDragSort } from '../../components/Sortable';
import { Modal, Thumb } from '../../components/ui';
import { formatClock, LIMITS, move, totals, validateRoutine } from '../../core/routine';
import { db } from '../../data/db';
import { blankRoutine, listRoutines, newId, saveRoutine } from '../../data/repository';
import type { ExerciseInfo, Routine, RoutineStep } from '../../types';
import { LibraryPicker } from './LibraryPicker';

function Seconds({ label, value, min, max, onChange }: { label: string; value: number; min: number; max: number; onChange: (v: number) => void }) {
  const step = (d: number) => onChange(Math.min(max, Math.max(min, (Number.isFinite(value) ? value : min) + d)));
  return (
    <div className="seconds">
      <button type="button" aria-label={`${label} 1초 줄이기`} onClick={() => step(-1)}>
        −
      </button>
      <input
        type="number"
        inputMode="numeric"
        aria-label={label}
        min={min}
        max={max}
        step={1}
        value={Number.isFinite(value) ? value : ''}
        onChange={(e) => onChange(e.target.value === '' ? NaN : Number(e.target.value))}
      />
      <button type="button" aria-label={`${label} 1초 늘리기`} onClick={() => step(1)}>
        ＋
      </button>
      <small>{Number.isFinite(value) ? formatClock(value) : '--:--'}</small>
    </div>
  );
}

export function EditorPage() {
  const { id } = useParams();
  const { byId } = useApp();
  const navigate = useNavigate();
  const [routine, setRoutine] = useState<Routine | null>(null);
  const [saved, setSaved] = useState('');
  const [missing, setMissing] = useState(false);
  const [errors, setErrors] = useState<string[]>([]);
  const [notice, setNotice] = useState('');
  const [picking, setPicking] = useState(false);
  const [previewing, setPreviewing] = useState(false);
  const [openRest, setOpenRest] = useState<ReadonlySet<string>>(new Set());
  const sort = useDragSort((from, to) => routine && patch({ steps: move(routine.steps, from, to) }));
  const skipGuard = useRef(false);

  useEffect(() => {
    let alive = true;
    void (async () => {
      const found = id ? await db.routines.get(id) : blankRoutine();
      if (!alive) return;
      if (!found) return setMissing(true);
      setRoutine(found);
      setSaved(JSON.stringify(found));
    })();
    return () => {
      alive = false;
    };
  }, [id]);

  const dirty = routine !== null && JSON.stringify(routine) !== saved;
  const blocker = useBlocker(({ currentLocation, nextLocation }) => dirty && !skipGuard.current && currentLocation.pathname !== nextLocation.pathname);
  useEffect(() => {
    if (!dirty) return;
    const warn = (e: BeforeUnloadEvent) => e.preventDefault();
    window.addEventListener('beforeunload', warn);
    return () => window.removeEventListener('beforeunload', warn);
  }, [dirty]);

  if (missing) return <p>프로그램을 찾을 수 없습니다. <Link to="/admin/routines">목록으로</Link></p>;
  if (!routine) return <p>불러오는 중…</p>;

  const patch = (changes: Partial<Routine>) => {
    setNotice('');
    setRoutine({ ...routine, ...changes });
  };
  const patchStep = (index: number, changes: Partial<RoutineStep>) =>
    patch({ steps: routine.steps.map((s, i) => (i === index ? { ...s, ...changes } : s)) });
  const add = (exercise: ExerciseInfo) => {
    patch({ steps: [...routine.steps, { id: newId(), exerciseId: exercise.id, workSec: 30, restSec: 0 }] });
    setPicking(false);
  };
  const sum = totals(routine.steps);

  const save = async (): Promise<Routine | null> => {
    const { routines } = await listRoutines();
    const problems = validateRoutine(routine, new Set(byId.keys()), routines);
    setErrors(problems);
    if (problems.length) return null;
    try {
      const stored = await saveRoutine(routine);
      skipGuard.current = true;
      setRoutine(stored);
      setSaved(JSON.stringify(stored));
      setNotice('저장했습니다.');
      if (!id) navigate(`/admin/routines/${stored.id}`, { replace: true });
      setTimeout(() => (skipGuard.current = false), 0);
      return stored;
    } catch {
      setErrors(['저장하지 못했습니다. 저장 공간과 입력값을 확인해 주세요.']);
      return null;
    }
  };

  const start = async () => {
    const stored = dirty || !id ? await save() : routine;
    if (!stored) return;
    skipGuard.current = true;
    navigate(`/workout/${stored.id}`);
  };

  return (
    <div className="editor">
      <aside className="card library-panel" aria-label="운동 목록">
        <h2>운동 목록</h2>
        <LibraryPicker onAdd={add} />
      </aside>
      <section className="card design-panel">
        <h1>운동 설계</h1>
        <label>
          프로그램명
          <input value={routine.name} maxLength={LIMITS.nameMax} onChange={(e) => patch({ name: e.target.value })} />
        </label>
        <label>
          메모
          <textarea rows={3} value={routine.description} maxLength={500} onChange={(e) => patch({ description: e.target.value })} />
        </label>
        <p className="totals" data-testid="totals">
          운동 {sum.work}초 · 준비 {sum.rest}초 · 전체 {sum.total}초 ({formatClock(sum.total)})
        </p>
        <button type="button" className="only-narrow primary" onClick={() => setPicking(true)}>
          운동 추가
        </button>

        <table className="steps" data-sort-group>
          <thead>
            <tr>
              <th>No</th>
              <th>운동명</th>
              <th>소요 시간(초)</th>
              <th>준비 삽입</th>
              <th>작업</th>
            </tr>
          </thead>
          {routine.steps.map((step, i) => {
            const exercise = byId.get(step.exerciseId);
            const name = exercise?.nameKo ?? '알 수 없는 종목';
            const showRest = step.restSec !== 0 || openRest.has(step.id);
            const isLast = i === routine.steps.length - 1;
            const label = `${i + 1}번`;
            return (
              <tbody
                key={step.id}
                data-testid="step"
                {...sort.item(i)}
              >
                <tr>
                  <td rowSpan={showRest ? 2 : 1} className="no">
                    <span {...sort.handle(i)} title="끌어서 순서 변경" aria-hidden="true">
                      ⠿
                    </span>
                    {i + 1}
                  </td>
                  <td className="name">
                    <Thumb exercise={exercise} />
                    <strong>{name}</strong>
                    <textarea
                      className="memo-input"
                      aria-label={`${label} 메모`}
                      placeholder="메모 (예: 40kg, 15회)"
                      rows={2}
                      maxLength={LIMITS.memoMax}
                      value={step.memo ?? ''}
                      onChange={(e) => patchStep(i, { memo: e.target.value })}
                    />
                  </td>
                  <td>
                    <Seconds label={`${label} 운동 시간`} value={step.workSec} min={LIMITS.workMin} max={LIMITS.workMax} onChange={(workSec) => patchStep(i, { workSec })} />
                  </td>
                  <td>
                    <button
                      type="button"
                      aria-label={`${label} 준비 삽입`}
                      disabled={showRest}
                      onClick={() => {
                        setOpenRest(new Set([...openRest, step.id]));
                        patchStep(i, { restSec: 10 });
                      }}
                    >
                      [＋] 준비
                    </button>
                  </td>
                  <td className="actions">
                    <button type="button" aria-label={`${label} 위로`} disabled={i === 0} onClick={() => patch({ steps: move(routine.steps, i, i - 1) })}>
                      ↑
                    </button>
                    <button type="button" aria-label={`${label} 아래로`} disabled={isLast} onClick={() => patch({ steps: move(routine.steps, i, i + 1) })}>
                      ↓
                    </button>
                    <button
                      type="button"
                      aria-label={`${label} 복제`}
                      onClick={() => patch({ steps: [...routine.steps.slice(0, i + 1), { ...step, id: newId() }, ...routine.steps.slice(i + 1)] })}
                    >
                      복제
                    </button>
                    <button type="button" className="danger" aria-label={`${label} 삭제`} onClick={() => patch({ steps: routine.steps.filter((s) => s.id !== step.id) })}>
                      삭제
                    </button>
                  </td>
                </tr>
                {showRest && (
                  <tr className="rest-row">
                    <td className="name">
                      {isLast ? '마무리 준비' : '준비'}
                      <textarea
                        className="memo-input"
                        aria-label={`${label} 준비 메모`}
                        placeholder="준비 메모 (예: 물 마시기)"
                        rows={2}
                        maxLength={LIMITS.memoMax}
                        value={step.restMemo ?? ''}
                        onChange={(e) => patchStep(i, { restMemo: e.target.value })}
                      />
                    </td>
                    <td>
                      <Seconds label={`${label} 준비 시간`} value={step.restSec} min={LIMITS.restMin} max={LIMITS.restMax} onChange={(restSec) => patchStep(i, { restSec })} />
                    </td>
                    <td colSpan={2}>
                      <button
                        type="button"
                        aria-label={`${label} 준비 삭제`}
                        onClick={() => {
                          setOpenRest(new Set([...openRest].filter((x) => x !== step.id)));
                          patchStep(i, { restSec: 0, restMemo: undefined });
                        }}
                      >
                        준비 삭제
                      </button>
                    </td>
                  </tr>
                )}
              </tbody>
            );
          })}
        </table>
        {routine.steps.length === 0 && <p>운동 목록에서 운동을 추가해 주세요.</p>}

        {errors.length > 0 && (
          <ul role="alert" className="banner warn">
            {errors.map((e) => (
              <li key={e}>{e}</li>
            ))}
          </ul>
        )}
        {notice && <p role="status" className="banner">{notice}</p>}
        <div className="actions bottom">
          <button type="button" onClick={() => navigate('/admin/routines')}>
            취소
          </button>
          <button type="button" onClick={() => setPreviewing(true)} disabled={routine.steps.length === 0}>
            미리보기
          </button>
          <button type="button" className="primary" onClick={() => void save()}>
            저장
          </button>
          <button type="button" className="primary" onClick={() => void start()}>
            운동 시작
          </button>
        </div>
      </section>

      {picking && (
        <Modal title="운동 선택" onClose={() => setPicking(false)}>
          <LibraryPicker onAdd={add} />
        </Modal>
      )}
      {previewing && (
        <Modal title="프로그램 미리보기" onClose={() => setPreviewing(false)}>
          <ol className="step-preview">
            {routine.steps.map((s) => (
              <li key={s.id}>
                <Thumb exercise={byId.get(s.exerciseId)} />
                <span>
                  {byId.get(s.exerciseId)?.nameKo} · 운동 {s.workSec}초{s.restSec > 0 ? ` → 준비 ${s.restSec}초` : ''}
                </span>
              </li>
            ))}
          </ol>
        </Modal>
      )}
      {blocker.state === 'blocked' && (
        <Modal title="저장하지 않은 변경" onClose={() => blocker.reset()}>
          <p>저장하지 않은 변경 사항이 있습니다. 나가면 사라집니다.</p>
          <div className="actions">
            <button type="button" className="primary" onClick={() => blocker.reset()}>
              계속 편집
            </button>
            <button type="button" className="danger" onClick={() => blocker.proceed()}>
              저장하지 않고 나가기
            </button>
          </div>
        </Modal>
      )}
    </div>
  );
}
