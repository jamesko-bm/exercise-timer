import { useState } from 'react';
import { useApp } from '../../app/context';
import { Modal, MuscleLegend } from '../../components/ui';
import type { TimerStyle } from '../../types';
import { type Backup, exportBackup, findConflicts, importBackup, MAX_BACKUP_BYTES, parseBackup } from '../../data/backup';

// 사용자 요청으로 화면에서 숨김. 기능은 남겨 두었으며 true 로 바꾸면 다시 보인다.
const SHOW_BACKUP: boolean = false;

export function SettingsPage() {
  const { settings, updateSettings, reloadCatalog } = useApp();
  const [message, setMessage] = useState('');
  const [pending, setPending] = useState<{ backup: Backup; conflicts: string[] } | null>(null);
  const wakeSupported = 'wakeLock' in navigator;

  const download = async () => {
    const url = URL.createObjectURL(new Blob([JSON.stringify(await exportBackup(settings), null, 2)], { type: 'application/json' }));
    const a = document.createElement('a');
    a.href = url;
    a.download = `exercise-timer-backup-${new Date().toISOString().slice(0, 10)}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const apply = async (backup: Backup) => {
    try {
      await importBackup(backup);
      updateSettings(backup.settings);
      await reloadCatalog();
      setMessage(`프로그램 ${backup.routines.length}개를 가져왔습니다.`);
    } catch {
      setMessage('가져오기에 실패했습니다. 기존 데이터는 그대로입니다.');
    }
    setPending(null);
  };

  const read = async (file: File) => {
    try {
      if (file.size > MAX_BACKUP_BYTES) throw new Error('백업 파일이 너무 큽니다(최대 5MB).');
      const backup = parseBackup(await file.text());
      const conflicts = await findConflicts(backup);
      if (conflicts.length) setPending({ backup, conflicts });
      else await apply(backup);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : '가져오기에 실패했습니다.');
    }
  };

  return (
    <section className="card settings">
      <h1>설정</h1>
      <label>
        <input type="checkbox" checked={settings.sound} onChange={(e) => updateSettings({ sound: e.target.checked })} /> 효과음(시작·3·2·1·완료)
      </label>
      <label>
        <input type="checkbox" checked disabled /> 영상 음소거(항상)
      </label>
      <label>
        <input type="checkbox" checked={settings.wakeLock && wakeSupported} disabled={!wakeSupported} onChange={(e) => updateSettings({ wakeLock: e.target.checked })} /> 화면 꺼짐 방지
        {!wakeSupported && ' (이 브라우저는 지원하지 않음)'}
      </label>
      <label>
        <input type="checkbox" checked={settings.fullscreenOnStart} onChange={(e) => updateSettings({ fullscreenOnStart: e.target.checked })} /> 시작할 때 전체 화면
      </label>
      <label>
        타이머 모양
        <select value={settings.timerStyle} onChange={(e) => updateSettings({ timerStyle: e.target.value as TimerStyle })}>
          <option value="ring">원형 (아날로그)</option>
          <option value="flip">플립 시계</option>
          <option value="digital">디지털 숫자</option>
        </select>
      </label>
      <label>
        타이머 숫자
        <select value={settings.timeFormat} onChange={(e) => updateSettings({ timeFormat: e.target.value as 'seconds' | 'mmss' })}>
          <option value="seconds">1분 미만은 초만 (18)</option>
          <option value="mmss">분:초 (00:18)</option>
        </select>
      </label>
      <p>탭을 숨기거나 화면을 잠그면 타이머는 자동으로 일시정지합니다. 돌아와서 ‘재개’를 눌러 주세요.</p>
      <h2>메모: 근육 색상 안내</h2>
      <p>운동 영상의 근육 색은 자세에 따라 바뀝니다. 힘이 많이 들어가는 자세일수록 진해집니다.</p>
      <MuscleLegend />
      {SHOW_BACKUP && (
        <>
          <h2>백업과 복원</h2>
          <p>프로그램·운동 이름·설정을 저장합니다. 업로드한 영상 파일은 백업에 포함되지 않습니다.</p>
          <div className="actions">
            <button type="button" onClick={() => void download()}>
              백업 내려받기
            </button>
            <label className="btn">
              백업 가져오기
              <input
                type="file"
                accept="application/json,.json"
                aria-label="백업 파일"
                className="visually-hidden"
                onChange={(e) => {
                  const file = e.target.files?.[0];
                  e.target.value = '';
                  if (file) void read(file);
                }}
              />
            </label>
          </div>
        </>
      )}
      {message && <p role="status" className="banner">{message}</p>}
      {pending && (
        <Modal title="기존 데이터 덮어쓰기" onClose={() => setPending(null)}>
          <p>다음 프로그램을 백업 내용으로 덮어씁니다: {pending.conflicts.join(', ')}</p>
          <div className="actions">
            <button type="button" className="danger" onClick={() => void apply(pending.backup)}>
              덮어쓰기
            </button>
            <button type="button" onClick={() => setPending(null)}>
              취소
            </button>
          </div>
        </Modal>
      )}
    </section>
  );
}
