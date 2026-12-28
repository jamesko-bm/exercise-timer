/** 영상 로드·검사. 실행 전에 전부 메모리(object URL)에 올려 단계 경계에서 기다리지 않게 한다. */

export interface LoadedMedia {
  videoUrl: string;
  posterUrl: string | null;
  release: () => void;
}

export function probeVideo(url: string, timeoutMs = 15000): Promise<{ durationSec: number; video: HTMLVideoElement }> {
  return new Promise((resolve, reject) => {
    const video = document.createElement('video');
    video.muted = true;
    video.playsInline = true;
    video.preload = 'auto';
    const fail = (message: string) => {
      clearTimeout(timer);
      reject(new Error(message));
    };
    const timer = setTimeout(() => fail('영상 로드 시간이 초과되었습니다.'), timeoutMs);
    video.onloadeddata = () => {
      clearTimeout(timer);
      if (!video.videoWidth) fail('영상 화면이 없는 파일입니다.');
      else resolve({ durationSec: video.duration, video });
    };
    video.onerror = () => fail('영상을 디코딩할 수 없습니다.');
    video.src = url;
  });
}

export async function loadMedia(source: { video: string | Blob | null; poster: string | Blob | null }): Promise<LoadedMedia> {
  if (!source.video) throw new Error('영상이 없습니다.');
  const created: string[] = [];
  const release = () => created.splice(0).forEach((u) => URL.revokeObjectURL(u));
  const toUrl = async (value: string | Blob) => {
    let blob: Blob;
    if (typeof value === 'string') {
      const response = await fetch(value);
      if (!response.ok) throw new Error(`파일을 불러오지 못했습니다(${response.status}).`);
      blob = await response.blob();
    } else blob = value;
    const url = URL.createObjectURL(blob);
    created.push(url);
    return url;
  };
  try {
    const videoUrl = await toUrl(source.video);
    const { video } = await probeVideo(videoUrl);
    video.removeAttribute('src');
    video.load();
    const posterUrl = source.poster ? await toUrl(source.poster).catch(() => null) : null;
    return { videoUrl, posterUrl, release };
  } catch (error) {
    release();
    throw error;
  }
}

/** 업로드 파일의 길이와 대표 프레임 추출 */
export async function inspectUpload(file: Blob): Promise<{ durationSec: number; poster: Blob | null }> {
  const url = URL.createObjectURL(file);
  try {
    const { durationSec, video } = await probeVideo(url);
    if (Number.isFinite(durationSec) && durationSec > 0.5) {
      await new Promise<void>((resolve) => {
        const timer = setTimeout(resolve, 3000);
        video.onseeked = () => {
          clearTimeout(timer);
          resolve();
        };
        video.currentTime = durationSec / 3;
      });
    }
    const canvas = document.createElement('canvas');
    canvas.width = 640;
    canvas.height = Math.round((640 * video.videoHeight) / video.videoWidth);
    canvas.getContext('2d')?.drawImage(video, 0, 0, canvas.width, canvas.height);
    const poster = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, 'image/webp', 0.85));
    return { durationSec: Number.isFinite(durationSec) ? durationSec : 0.1, poster };
  } finally {
    URL.revokeObjectURL(url);
  }
}
