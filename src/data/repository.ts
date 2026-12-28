import { routineSchema } from '../core/routine';
import type { Routine } from '../types';
import { type AppDb, db as defaultDb, type SessionRecord } from './db';

export const SAMPLE_STEPS = [
  { exerciseId: 'leg-extension', workSec: 30, restSec: 10 },
  { exerciseId: 'chest-press', workSec: 30, restSec: 10 },
  { exerciseId: 'lat-pulldown', workSec: 30, restSec: 0 },
];

export function newId(): string {
  return crypto.randomUUID();
}

export function blankRoutine(): Routine {
  const now = new Date().toISOString();
  return { id: newId(), name: '', description: '', createdAt: now, updatedAt: now, schemaVersion: 1, steps: [] };
}

/** 샘플은 최초 1회만 만든다. 사용자가 지우면 다시 생기지 않는다. */
export async function seedOnce(db: AppDb = defaultDb): Promise<void> {
  await db.transaction('rw', db.meta, db.routines, async () => {
    if (await db.meta.get('seeded')) return;
    await db.routines.add({
      ...blankRoutine(),
      name: '기구 운동 샘플',
      description: '앱 기능 확인용 예시이며 운동 처방이 아닙니다.',
      steps: SAMPLE_STEPS.map((s) => ({ ...s, id: newId() })),
    });
    await db.meta.put({ key: 'seeded', value: new Date().toISOString() });
  });
}

/** 저장된 값도 신뢰하지 않고 검증한다. 손상된 항목은 지우지 않고 목록에서만 제외. */
export async function listRoutines(db: AppDb = defaultDb): Promise<{ routines: Routine[]; invalid: number }> {
  const rows = await db.routines.toArray();
  const routines: Routine[] = [];
  for (const row of rows) {
    const parsed = routineSchema.safeParse(row);
    if (parsed.success) routines.push(parsed.data);
  }
  routines.sort((a, b) => b.updatedAt.localeCompare(a.updatedAt));
  return { routines, invalid: rows.length - routines.length };
}

export async function saveRoutine(routine: Routine, db: AppDb = defaultDb): Promise<Routine> {
  const saved = routineSchema.parse({ ...routine, updatedAt: new Date().toISOString() });
  await db.routines.put(saved);
  return saved;
}

export async function duplicateRoutine(source: Routine, db: AppDb = defaultDb): Promise<Routine> {
  const { routines } = await listRoutines(db);
  const names = new Set(routines.map((r) => r.name));
  const base = source.name.slice(0, 70);
  let name = `${base} 복사본`;
  for (let n = 2; names.has(name); n++) name = `${base} 복사본 ${n}`;
  const now = new Date().toISOString();
  return saveRoutine(
    { ...source, id: newId(), name, createdAt: now, steps: source.steps.map((s) => ({ ...s, id: newId() })) },
    db,
  );
}

export const deleteRoutine = (id: string, db: AppDb = defaultDb) => db.routines.delete(id);

/** 더 새로운 revision 이 있으면 덮어쓰지 않는다. */
export async function saveSession(record: SessionRecord, db: AppDb = defaultDb): Promise<void> {
  await db.transaction('rw', db.sessions, async () => {
    const existing = await db.sessions.get(record.id);
    if (existing && existing.revision >= record.revision) return;
    await db.sessions.put(record);
  });
}
