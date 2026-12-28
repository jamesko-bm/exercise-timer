import { z } from 'zod';
import { routineSchema } from '../core/routine';
import type { Settings } from '../types';
import { type AppDb, db as defaultDb } from './db';
import { settingsSchema } from './settings';

export const MAX_BACKUP_BYTES = 5 * 1024 * 1024;

const exerciseMeta = z.strictObject({
  id: z.string().regex(/^custom-[a-z0-9-]{1,60}$/),
  nameKo: z.string().trim().min(1).max(80),
  durationSec: z.number().positive().nullable(),
  createdAt: z.string().max(40),
  updatedAt: z.string().max(40),
});

const backupSchema = z.strictObject({
  app: z.literal('exercise-timer'),
  schemaVersion: z.literal(1),
  exportedAt: z.string().max(40),
  routines: z.array(routineSchema).max(1000),
  exercises: z.array(exerciseMeta).max(500),
  settings: settingsSchema,
});

export type Backup = z.infer<typeof backupSchema>;

export async function exportBackup(settings: Settings, db: AppDb = defaultDb): Promise<Backup> {
  const exercises = (await db.exercises.toArray()).map(({ id, nameKo, durationSec, createdAt, updatedAt }) => ({
    id,
    nameKo,
    durationSec,
    createdAt,
    updatedAt,
  }));
  return {
    app: 'exercise-timer',
    schemaVersion: 1,
    exportedAt: new Date().toISOString(),
    routines: await db.routines.toArray(),
    exercises,
    settings,
  };
}

export function parseBackup(text: string): Backup {
  if (new Blob([text]).size > MAX_BACKUP_BYTES) throw new Error('백업 파일이 너무 큽니다(최대 5MB).');
  let data: unknown;
  try {
    data = JSON.parse(text);
  } catch {
    throw new Error('JSON 형식이 아닙니다.');
  }
  const parsed = backupSchema.safeParse(data);
  if (!parsed.success) throw new Error('이 앱의 백업 형식이 아니거나 지원하지 않는 버전·값입니다.');
  const ids = parsed.data.routines.map((r) => r.id);
  if (new Set(ids).size !== ids.length) throw new Error('백업 안에 프로그램 ID 가 중복됩니다.');
  return parsed.data;
}

export async function findConflicts(backup: Backup, db: AppDb = defaultDb): Promise<string[]> {
  const existing = await db.routines.bulkGet(backup.routines.map((r) => r.id));
  return existing.flatMap((r) => (r ? [r.name] : []));
}

/** 한 트랜잭션으로 가져온다. 실패하면 전부 되돌린다. 업로드 영상 Blob 은 유지한다. */
export async function importBackup(backup: Backup, db: AppDb = defaultDb): Promise<void> {
  await db.transaction('rw', db.routines, db.exercises, async () => {
    await db.routines.bulkPut(backup.routines);
    for (const meta of backup.exercises) {
      const current = await db.exercises.get(meta.id);
      await db.exercises.put({ ...current, ...meta });
    }
  });
}
