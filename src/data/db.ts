import Dexie, { type Table } from 'dexie';
import type { TimerState } from '../core/timer/machine';
import type { CustomExercise, Routine, RoutineSnapshot } from '../types';

export interface SessionRecord {
  id: string;
  plan: RoutineSnapshot;
  state: TimerState;
  revision: number;
  startedAt: string;
  updatedAt: string;
  endedAt: string | null;
}

export class AppDb extends Dexie {
  routines!: Table<Routine, string>;
  exercises!: Table<CustomExercise, string>;
  sessions!: Table<SessionRecord, string>;
  meta!: Table<{ key: string; value: string }, string>;

  constructor(name = 'exercise-timer') {
    super(name);
    this.version(1).stores({ routines: 'id, updatedAt', exercises: 'id', sessions: 'id, updatedAt', meta: 'key' });
  }
}

export const db = new AppDb();
