import { useApp } from '../../app/context';
import { useDragSort } from '../../components/Sortable';
import { move } from '../../core/routine';
import type { ExerciseInfo } from '../../types';

/** 운동 목록의 순서 바꾸기. found는 화면에 보이는(검색·필터된) 목록이다. */
export function useExerciseReorder(found: ExerciseInfo[]) {
  const { exercises, setExerciseOrder } = useApp();
  const places = (from: number, to: number) => {
    const ids = exercises.map((e) => e.id);
    return { ids, a: ids.indexOf(found[from]!.id), b: ids.indexOf(found[to]!.id) };
  };
  // ↑↓: 화면에 보이는 이웃과 자리를 바꾼다
  const swap = (from: number, to: number) => {
    const { ids, a, b } = places(from, to);
    [ids[a], ids[b]] = [ids[b]!, ids[a]!];
    setExerciseOrder(ids);
  };
  // 끌기: 놓은 항목의 자리로 옮기고 나머지는 밀린다
  const sort = useDragSort((from, to) => {
    const { ids, a, b } = places(from, to);
    setExerciseOrder(move(ids, a, b));
  });
  return { swap, sort };
}
