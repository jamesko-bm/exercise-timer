import { useState } from 'react';
import { useApp } from '../../app/context';
import { UpDown } from '../../components/Sortable';
import { CATEGORY_KO, ExercisePreview, muscleNames, Thumb } from '../../components/ui';
import type { ExerciseInfo } from '../../types';

export function LibraryPage() {
  const { exercises, catalogError, setExerciseOrder } = useApp();
  const [query, setQuery] = useState('');
  const [category, setCategory] = useState('');
  const [equipment, setEquipment] = useState('');
  const [status, setStatus] = useState('');
  const [preview, setPreview] = useState<{ exercise: ExerciseInfo; play: boolean } | null>(null);
  const q = query.trim().toLowerCase();
  const found = exercises.filter(
    (e) =>
      (!q || `${e.nameKo} ${e.nameEn}`.toLowerCase().includes(q)) &&
      (!category || e.category === category) &&
      (!equipment || e.equipmentNameKo === equipment) &&
      (!status || (status === 'ready') === (e.status === 'ready')),
  );
  // 검색·필터 중에는 화면에 보이는 이웃과 자리를 바꾼다
  const reorder = (from: number, to: number) => {
    const ids = exercises.map((e) => e.id);
    const a = ids.indexOf(found[from]!.id);
    const b = ids.indexOf(found[to]!.id);
    [ids[a], ids[b]] = [ids[b]!, ids[a]!];
    setExerciseOrder(ids);
  };
  return (
    <section className="card">
      <div className="heading">
        <h1>운동 목록</h1>
      </div>
      {catalogError && <p role="alert" className="banner warn">{catalogError}</p>}
      <div className="filters">
        <input aria-label="운동 검색" placeholder="운동명 검색(한/영)" value={query} onChange={(e) => setQuery(e.target.value)} />
        <select aria-label="부위" value={category} onChange={(e) => setCategory(e.target.value)}>
          <option value="">모든 부위</option>
          {[...new Set(exercises.map((e) => e.category))].map((c) => (
            <option key={c} value={c}>
              {CATEGORY_KO[c] ?? c}
            </option>
          ))}
        </select>
        <select aria-label="운동기구" value={equipment} onChange={(e) => setEquipment(e.target.value)}>
          <option value="">모든 기구</option>
          {[...new Set(exercises.map((e) => e.equipmentNameKo))].map((n) => (
            <option key={n}>{n}</option>
          ))}
        </select>
        <select aria-label="영상 상태" value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="">모든 영상 상태</option>
          <option value="ready">재생 가능</option>
          <option value="pending">준비 중·오류</option>
        </select>
      </div>
      {found.length === 0 && <p>검색 결과가 없습니다.</p>}
      <ul className="cards large">
        {found.map((e, i) => (
          <li key={e.id}>
            <Thumb exercise={e} />
            <div>
              <strong>
                {exercises.indexOf(e) + 1}. {e.nameKo}
              </strong>{' '}
              <small>{e.nameEn}</small>
              <small>
                {e.equipmentNameKo} · {muscleNames(e.primaryMuscles) || CATEGORY_KO[e.category]}
              </small>
              <small>
                {e.durationSec ? `영상 ${e.durationSec.toFixed(1)}초` : '길이 미확인'} · {e.status === 'ready' ? '재생 가능' : e.status === 'error' ? '영상 누락' : '준비 중'}
              </small>
            </div>
            <div className="card-actions">
              <button type="button" aria-label={`${e.nameKo} 재생`} disabled={!e.video} onClick={() => setPreview({ exercise: e, play: true })}>
                ▶ 재생
              </button>
              <button type="button" aria-label={`${e.nameKo} 상세`} onClick={() => setPreview({ exercise: e, play: false })}>
                상세 보기
              </button>
              <UpDown name={e.nameKo} index={i} count={found.length} onMove={reorder} />
            </div>
          </li>
        ))}
      </ul>
      {preview && <ExercisePreview exercise={preview.exercise} autoPlay={preview.play} onClose={() => setPreview(null)} />}
    </section>
  );
}
