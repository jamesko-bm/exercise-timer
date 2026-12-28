/** 단순 효과음. AudioContext 는 사용자 클릭(시작) 안에서 unlockAudio 로 만든다. */
let context: AudioContext | null = null;

export function unlockAudio(): void {
  try {
    context ??= new AudioContext();
    void context.resume();
  } catch {
    context = null;
  }
}

export function beep(frequency: number, ms = 140): void {
  if (!context || context.state !== 'running') return;
  const osc = context.createOscillator();
  const gain = context.createGain();
  osc.frequency.value = frequency;
  gain.gain.setValueAtTime(0.12, context.currentTime);
  gain.gain.exponentialRampToValueAtTime(0.001, context.currentTime + ms / 1000);
  osc.connect(gain).connect(context.destination);
  osc.start();
  osc.stop(context.currentTime + ms / 1000);
}
