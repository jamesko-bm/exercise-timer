import { z } from 'zod';
import type { Routine, RoutineStep } from '../../types';

export const LIMITS = { nameMax: 80, workMin: 1, workMax: 3600, restMin: 0, restMax: 3600, memoMax: 200 } as const;

export const stepSchema = z.object({
  id: z.string().min(1).max(100),
  exerciseId: z.string().regex(/^[a-z0-9-]{1,80}$/),
  workSec: z.number().int().min(LIMITS.workMin).max(LIMITS.workMax),
  restSec: z.number().int().min(LIMITS.restMin).max(LIMITS.restMax),
  memo: z.string().max(LIMITS.memoMax).optional(),
  restMemo: z.string().max(LIMITS.memoMax).optional(),
});

export const routineSchema = z.object({
  id: z.string().min(1).max(100),
  name: z.string().trim().min(1).max(LIMITS.nameMax),
  description: z.string().max(500),
  createdAt: z.string().max(40),
  updatedAt: z.string().max(40),
  schemaVersion: z.literal(1),
  steps: z.array(stepSchema).min(1).max(200),
});

export function validateRoutine(routine: Routine, knownIds: ReadonlySet<string>, others: readonly Routine[]): string[] {
  const errors: string[] = [];
  const name = routine.name.trim();
  if (name.length < 1 || name.length > LIMITS.nameMax) errors.push(`프로그램명은 1~${LIMITS.nameMax}자로 입력해 주세요.`);
  else if (others.some((o) => o.id !== routine.id && o.name.trim() === name))
    errors.push('같은 이름의 프로그램이 있습니다. 다른 이름을 사용해 주세요.');
  if (routine.steps.length === 0) errors.push('운동을 1개 이상 추가해 주세요.');
  routine.steps.forEach((step, i) => {
    const no = `${i + 1}번 운동`;
    if (!knownIds.has(step.exerciseId)) errors.push(`${no}: 등록되지 않은 종목입니다.`);
    if (!stepSchema.shape.workSec.safeParse(step.workSec).success)
      errors.push(`${no}: 운동 시간은 ${LIMITS.workMin}~${LIMITS.workMax}초 정수여야 합니다.`);
    if (!stepSchema.shape.restSec.safeParse(step.restSec).success)
      errors.push(`${no}: 준비 시간은 ${LIMITS.restMin}~${LIMITS.restMax}초 정수여야 합니다.`);
  });
  return errors;
}

export function totals(steps: readonly Pick<RoutineStep, 'workSec' | 'restSec'>[]) {
  const work = steps.reduce((sum, s) => sum + (Number.isFinite(s.workSec) ? s.workSec : 0), 0);
  const rest = steps.reduce((sum, s) => sum + (Number.isFinite(s.restSec) ? s.restSec : 0), 0);
  return { work, rest, total: work + rest };
}

export function formatClock(totalSec: number): string {
  const sec = Math.max(0, Math.round(totalSec));
  const mm = String(Math.floor(sec / 60)).padStart(2, '0');
  return `${mm}:${String(sec % 60).padStart(2, '0')}`;
}

export function move<T>(list: readonly T[], from: number, to: number): T[] {
  if (from === to || from < 0 || to < 0 || from >= list.length || to >= list.length) return [...list];
  const next = [...list];
  const [item] = next.splice(from, 1);
  next.splice(to, 0, item as T);
  return next;
}
