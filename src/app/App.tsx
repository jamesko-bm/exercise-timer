import { useCallback, useEffect, useMemo, useState } from 'react';
import { createBrowserRouter, Link, NavLink, Outlet, RouterProvider } from 'react-router-dom';
import { DownloadStatus } from '../components/DownloadStatus';
import { applyOrder, EXERCISE_ORDER_KEY, loadOrder, storeOrder } from '../core/order';
import { loadCatalog } from '../data/catalog';
import { seedOnce } from '../data/repository';
import { loadSettings, storeSettings } from '../data/settings';
import { EditorPage } from '../features/routine-editor/EditorPage';
import { RoutineListPage } from '../features/routine-editor/RoutineListPage';
import { AssetStatusPage } from '../features/exercise-library/AssetStatusPage';
import { LibraryPage } from '../features/exercise-library/LibraryPage';
import { RegisterPage } from '../features/exercise-library/RegisterPage';
import { HistoryPage } from '../features/history/HistoryPage';
import { HomePage } from '../features/home/HomePage';
import { SettingsPage } from '../features/settings/SettingsPage';
import { PreparePage } from '../features/workout-player/PreparePage';
import { SessionPage } from '../features/workout-player/SessionPage';
import type { ExerciseInfo, Settings } from '../types';
import { AppContext } from './context';

function Shell() {
  return (
    <>
      <header className="topbar">
        <Link to="/" className="brand">
          AI 운동 타이머
        </Link>
        <nav aria-label="주 메뉴">
          <NavLink to="/" end>
            운동 시작
          </NavLink>
          <NavLink to="/admin/routines">운동 프로그램 목록</NavLink>
          <NavLink to="/admin/exercises" end>
            운동 목록
          </NavLink>
          <NavLink to="/history">운동 이력</NavLink>
          <NavLink to="/settings">설정</NavLink>
        </nav>
      </header>
      <main className="page">
        <Outlet />
      </main>
    </>
  );
}

const router = createBrowserRouter([
  {
    element: <Shell />,
    children: [
      { path: '/', element: <HomePage /> },
      { path: '/admin/routines', element: <RoutineListPage /> },
      { path: '/admin/routines/new', element: <EditorPage /> },
      { path: '/admin/routines/:id', element: <EditorPage /> },
      { path: '/admin/exercises', element: <LibraryPage /> },
      { path: '/admin/exercises/register', element: <RegisterPage /> },
      { path: '/workout/:routineId', element: <PreparePage /> },
      { path: '/history', element: <HistoryPage /> },
      { path: '/settings', element: <SettingsPage /> },
      { path: '/dev/assets', element: <AssetStatusPage /> },
      { path: '*', element: <p>페이지를 찾을 수 없습니다.</p> },
    ],
  },
  { path: '/session/:sessionId', element: <SessionPage /> },
]);

export function App() {
  const [catalog, setCatalog] = useState<{ exercises: ExerciseInfo[]; error: string | null } | null>(null);
  const [settings, setSettings] = useState<Settings>(loadSettings);
  const [exerciseOrder, setOrder] = useState(() => loadOrder(EXERCISE_ORDER_KEY));
  const setExerciseOrder = useCallback((ids: string[]) => {
    storeOrder(EXERCISE_ORDER_KEY, ids);
    setOrder(ids);
  }, []);
  const [failure, setFailure] = useState<string | null>(null);

  const reloadCatalog = useCallback(async () => setCatalog(await loadCatalog()), []);

  useEffect(() => {
    seedOnce()
      .then(reloadCatalog)
      .catch(() => setFailure('브라우저 저장소(IndexedDB)를 열 수 없습니다. 사생활 보호 모드를 해제해 주세요.'));
  }, [reloadCatalog]);

  const updateSettings = useCallback((next: Partial<Settings>) => {
    setSettings((current) => {
      const merged = { ...current, ...next };
      storeSettings(merged);
      return merged;
    });
  }, []);

  // 설정만 바뀔 때 byId 가 새로 만들어지면 실행 중 세션이 다시 로드되므로 따로 메모한다.
  const byId = useMemo(() => new Map((catalog?.exercises ?? []).map((e) => [e.id, e])), [catalog]);
  const value = useMemo(
    () =>
      catalog && {
        exercises: applyOrder(catalog.exercises, exerciseOrder, 'last'),
        setExerciseOrder,
        byId,
        catalogError: catalog.error,
        reloadCatalog,
        settings,
        updateSettings,
      },
    [catalog, byId, settings, exerciseOrder, setExerciseOrder, reloadCatalog, updateSettings],
  );

  if (failure) return <p role="alert" className="page">{failure}</p>;
  if (!value) return <p className="page">불러오는 중…</p>;
  return (
    <AppContext.Provider value={value}>
      <RouterProvider router={router} />
      <DownloadStatus exercises={value.exercises} />
    </AppContext.Provider>
  );
}
