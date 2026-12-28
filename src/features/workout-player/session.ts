import { initialState } from '../../core/timer/machine';
import { db } from '../../data/db';
import { newId } from '../../data/repository';
import type { ExerciseInfo, Routine, RoutineSnapshot } from '../../types';

/** 시작 시점의 불변 스냅샷. 이후 편집은 진행 중 운동에 영향이 없다. */
export function snapshot(routine: Routine, byId: ReadonlyMap<string, ExerciseInfo>): RoutineSnapshot {
  return {
    routineId: routine.id,
    name: routine.name,
    steps: routine.steps.map((s) => ({ ...s, name: byId.get(s.exerciseId)?.nameKo ?? s.exerciseId })),
  };
}

export async function createSession(plan: RoutineSnapshot): Promise<string> {
  const id = newId();
  const now = new Date().toISOString();
  await db.sessions.add({ id, plan, state: initialState, revision: 0, startedAt: now, updatedAt: now, endedAt: null });
  return id;
}
