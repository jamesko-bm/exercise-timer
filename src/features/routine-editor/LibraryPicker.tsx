import { useState } from 'react';
import { useApp } from '../../app/context';
import { CATEGORY_KO, ExercisePreview, muscleNames, Thumb } from '../../components/ui';
import type { ExerciseInfo } from '../../types';
import { useExerciseReorder } from '../exercise-library/useExerciseReorder';

export function LibraryPicker({ onAdd }: { onAdd: (exercise: ExerciseInfo) => void }) {
  const { exercises } = useApp();
  const [query, setQuery] = useState('');
  const [category, setCategory] = useState('');
  const [equipment, setEquipment] = useState('');
  const [list, setList] = useState(false);
  const [preview, setPreview] = useState<ExerciseInfo | null>(null);
  const q = query.trim().toLowerCase();
  const found = exercises.filter(
    (e) =>
      (!q || e.nameKo.toLowerCase().includes(q) || e.nameEn.toLowerCase().includes(q)) &&
      (!category || e.category === category) &&
      (!equipment || e.equipmentNameKo === equipment),
  );
  const { sort } = useExerciseReorder(found);
  return (
    <div className="picker">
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
        <button type="button" aria-pressed={list} onClick={() => setList(!list)}>
          {list ? '카드로 보기' : '리스트로 보기'}
        </button>
      </div>
      {found.length === 0 && <p>검색 결과가 없습니다.</p>}
      <ul className={list ? 'cards as-list' : 'cards'} data-sort-group>
        {found.map((e, i) => (
          <li key={e.id} {...sort.item(i)}>
            <span {...sort.handle(i)} title="끌어서 순서 변경" aria-hidden="true">
              ⠿
            </span>
            <Thumb exercise={e} />
            <div>
              <strong>
                {exercises.indexOf(e) + 1}. {e.nameKo}
              </strong>
              <small>{muscleNames(e.primaryMuscles) || CATEGORY_KO[e.category]}</small>
            </div>
            <div className="actions">
              <button type="button" className="primary" aria-label={`${e.nameKo} 추가`} onClick={() => onAdd(e)}>
                추가
              </button>
              <button type="button" aria-label={`${e.nameKo} 미리보기`} onClick={() => setPreview(e)}>
                미리보기
              </button>
            </div>
          </li>
        ))}
      </ul>
      {preview && <ExercisePreview exercise={preview} onClose={() => setPreview(null)} />}
    </div>
  );
}
