import { z } from 'zod';
import type { CustomExercise, ExerciseInfo } from '../types';
import { type AppDb, db as defaultDb } from './db';
import { newId } from './repository';

const BASE = '/assets/exercises/';
const assetPath = z.string().regex(/^[a-z0-9-]+\/[a-z0-9-]+\.(mp4|webp)$/);

const manifestSchema = z.object({
  schemaVersion: z.literal(1),
  exercises: z.array(
    z.object({
      id: z.string().regex(/^[a-z0-9-]{1,80}$/),
      nameKo: z.string(),
      nameEn: z.string(),
      category: z.string(),
      equipmentNameKo: z.string(),
      primaryMuscles: z.array(z.string()),
      secondaryMuscles: z.array(z.string()),
      descriptionKo: z.string(),
      status: z.enum(['draft', 'rendering', 'ready', 'error']),
      media: z.object({
        videoPath: assetPath,
        posterPath: assetPath,
        durationSec: z.number(),
        assetVersion: z.string().regex(/^[a-f0-9]+$/),
        views: z.array(z.object({ path: assetPath, checksum: z.string() })).length(7).optional(),
      }),
    }),
  ),
});

export function parseManifest(data: unknown): ExerciseInfo[] {
  return manifestSchema.parse(data).exercises.map(({ media, ...rest }) => ({
    ...rest,
    origin: 'builtin' as const,
    durationSec: media.durationSec,
    video: `${BASE}${media.videoPath}?v=${media.assetVersion}`,
    poster: `${BASE}${media.posterPath}?v=${media.assetVersion}`,
    ...(media.views ? { views: media.views.map((view) => `${BASE}${view.path}?v=${view.checksum.slice(0, 12)}`) } : {}),
  }));
}

function fromCustom(e: CustomExercise): ExerciseInfo {
  return {
    id: e.id,
    nameKo: e.nameKo,
    nameEn: '',
    category: 'custom',
    equipmentNameKo: '직접 등록',
    primaryMuscles: [],
    secondaryMuscles: [],
    descriptionKo: '사용자가 올린 영상입니다. 앱이 내용이나 정확성을 검수하지 않습니다.',
    status: e.videoBlob ? 'ready' : 'error',
    origin: 'upload',
    durationSec: e.durationSec,
    video: e.videoBlob ?? null,
    poster: e.posterBlob ?? null,
  };
}

export async function loadCatalog(db: AppDb = defaultDb): Promise<{ exercises: ExerciseInfo[]; error: string | null }> {
  let builtin: ExerciseInfo[] = [];
  let error: string | null = null;
  try {
    const response = await fetch(`${BASE}manifest.json`);
    if (!response.ok) throw new Error(String(response.status));
    builtin = parseManifest(await response.json());
  } catch {
    error = '기본 운동 목록(manifest)을 불러오지 못했습니다.';
  }
  const custom = (await db.exercises.toArray()).map(fromCustom);
  return { exercises: [...builtin, ...custom], error };
}

export const UPLOAD_LIMIT = 200 * 1024 * 1024;

export async function addCustomExercise(
  nameKo: string,
  video: Blob,
  info: { durationSec: number; poster: Blob | null },
  db: AppDb = defaultDb,
): Promise<void> {
  const now = new Date().toISOString();
  await db.exercises.add({
    id: `custom-${newId()}`,
    nameKo: nameKo.trim(),
    videoBlob: video,
    ...(info.poster ? { posterBlob: info.poster } : {}),
    durationSec: info.durationSec,
    createdAt: now,
    updatedAt: now,
  });
}

/** 프로그램에서 쓰는 종목은 삭제하지 않고 사용 중인 프로그램명을 돌려준다. */
export async function removeCustomExercise(id: string, db: AppDb = defaultDb): Promise<string[]> {
  return db.transaction('rw', db.routines, db.exercises, async () => {
    const users = (await db.routines.toArray()).filter((r) => r.steps.some((s) => s.exerciseId === id)).map((r) => r.name);
    if (users.length === 0) await db.exercises.delete(id);
    return users;
  });
}
