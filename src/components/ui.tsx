import { type ReactNode, useEffect, useRef, useState } from 'react';
import type { ExerciseInfo } from '../types';
import { OrbitFrame, useOrbit } from './Orbit';

export const MUSCLE_KO: Record<string, string> = {
  quadriceps: '대퇴사두근',
  abs: '복근',
  pectoralis_major: '대흉근',
  triceps: '상완삼두근',
  anterior_deltoid: '전면 삼각근',
  latissimus_dorsi: '광배근',
  biceps: '상완이두근',
  upper_back: '등 상부',
  gluteus: '둔근',
  hamstrings: '햄스트링',
  calves: '종아리',
};
export const CATEGORY_KO: Record<string, string> = { lower: '하체', chest: '가슴', back: '등', cardio: '유산소', arms: '팔', shoulders: '어깨', core: '코어', stretch: '스트레칭', custom: '직접 등록' };
export const muscleNames = (ids: string[]) => ids.map((id) => MUSCLE_KO[id] ?? id).join(', ');

export function useMediaUrl(source: string | Blob | null | undefined): string | null {
  const [url, setUrl] = useState<string | null>(null);
  useEffect(() => {
    if (!source) return setUrl(null);
    if (typeof source === 'string') return setUrl(source);
    const created = URL.createObjectURL(source);
    setUrl(created);
    return () => URL.revokeObjectURL(created);
  }, [source]);
  return url;
}

export function Thumb({ exercise, className = 'thumb' }: { exercise: ExerciseInfo | undefined; className?: string }) {
  const url = useMediaUrl(exercise?.poster);
  return url ? (
    <img className={className} src={url} alt={`${exercise?.nameKo} 대표 화면`} />
  ) : (
    <span className={`${className} thumb-empty`}>영상 없음</span>
  );
}

export function Modal({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const dialog = ref.current;
    if (dialog && !dialog.open) dialog.showModal();
    return () => dialog?.close();
  }, []);
  return (
    <dialog
      ref={ref}
      className="modal"
      aria-label={title}
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
    >
      <header>
        <h2>{title}</h2>
        <button type="button" onClick={onClose}>
          닫기
        </button>
      </header>
      {children}
    </dialog>
  );
}

export function MuscleLegend() {
  return (
    <p className="legend">
      <span>길어짐(옅음)</span>
      <span className="legend-bar" aria-hidden="true" />
      <span>짧아짐(진함)</span>
      <small>근육 상대 길이의 교육용 근사 표현 · 실제 활성도·힘·EMG 아님</small>
    </p>
  );
}

export function ExercisePreview({ exercise, onClose, autoPlay = false }: { exercise: ExerciseInfo; onClose: () => void; autoPlay?: boolean }) {
  const video = useMediaUrl(exercise.video);
  const poster = useMediaUrl(exercise.poster);
  const [time, setTime] = useState(0);
  const [error, setError] = useState(false);
  const element = useRef<HTMLVideoElement>(null);
  const orbit = useOrbit(element, video ?? undefined, exercise.views);
  return (
    <Modal title={`${exercise.nameKo} ${exercise.nameEn}`} onClose={onClose}>
      {video && !error ? (
        <>
          <OrbitFrame orbit={orbit}>
            <video
              ref={element}
              className="preview-video"
              src={orbit.src}
              poster={poster ?? undefined}
              controls
              autoPlay={autoPlay}
              loop
              muted
              playsInline
              onTimeUpdate={(e) => setTime(e.currentTarget.currentTime)}
              onError={() => setError(true)}
            />
          </OrbitFrame>
          <p>
            진행 {time.toFixed(1)}초 / {exercise.durationSec?.toFixed(1) ?? '?'}초
          </p>
        </>
      ) : (
        <p role="alert">{error ? '영상을 재생할 수 없습니다.' : '영상이 없습니다.'}</p>
      )}
      {exercise.origin === 'builtin' && (
        <>
          <p>
            <b>주 근육</b> {muscleNames(exercise.primaryMuscles)}
            <br />
            <b>보조 근육</b> {muscleNames(exercise.secondaryMuscles) || '없음'}
          </p>
          <p>
            <small>3D 인체 모델: BodyParts3D, © The Database Center for Life Science, CC BY 4.0 (자세·재질·일부 근육을 이 앱에서 수정·추가)</small>
          </p>
        </>
      )}
      <p>{exercise.descriptionKo}</p>
    </Modal>
  );
}
