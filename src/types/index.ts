export type ExerciseStatus = 'draft' | 'rendering' | 'ready' | 'error';

export interface ExerciseInfo {
  id: string;
  nameKo: string;
  nameEn: string;
  category: string;
  equipmentNameKo: string;
  primaryMuscles: string[];
  secondaryMuscles: string[];
  descriptionKo: string;
  status: ExerciseStatus;
  origin: 'builtin' | 'upload';
  durationSec: number | null;
  /** builtin: 상대 URL, upload: IndexedDB Blob. null 이면 영상 누락. */
  video: string | Blob | null;
  poster: string | Blob | null;
  /** builtin: 45도 간격 회전 시점 영상(기본 시점 제외 7개) */
  views?: string[];
}

export interface CustomExercise {
  id: string;
  nameKo: string;
  videoBlob?: Blob;
  posterBlob?: Blob;
  durationSec: number | null;
  createdAt: string;
  updatedAt: string;
}

export interface RoutineStep {
  id: string;
  exerciseId: string;
  workSec: number;
  restSec: number;
  /** 운동 진행 화면의 안내 패널 아래쪽에 표시하는 메모 */
  memo?: string;
  /** 이 단계의 준비 중에 표시하는 메모 */
  restMemo?: string;
}

export interface Routine {
  id: string;
  name: string;
  description: string;
  createdAt: string;
  updatedAt: string;
  schemaVersion: 1;
  steps: RoutineStep[];
}

export interface SnapshotStep extends RoutineStep {
  name: string;
}

export interface RoutineSnapshot {
  routineId: string;
  name: string;
  steps: SnapshotStep[];
}

export interface Settings {
  sound: boolean;
  wakeLock: boolean;
  fullscreenOnStart: boolean;
  timeFormat: 'seconds' | 'mmss';
  timerStyle: TimerStyle;
}

export type TimerStyle = 'ring' | 'flip' | 'digital';
