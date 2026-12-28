import { createContext, useContext } from 'react';
import type { ExerciseInfo, Settings } from '../types';

export interface AppData {
  exercises: ExerciseInfo[];
  byId: Map<string, ExerciseInfo>;
  catalogError: string | null;
  reloadCatalog: () => Promise<void>;
  settings: Settings;
  updateSettings: (next: Partial<Settings>) => void;
}

export const AppContext = createContext<AppData | null>(null);

export function useApp(): AppData {
  const value = useContext(AppContext);
  if (!value) throw new Error('AppContext 없음');
  return value;
}
