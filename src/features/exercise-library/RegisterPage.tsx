import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useApp } from '../../app/context';
import { Thumb } from '../../components/ui';
import { inspectUpload } from '../../core/media';
import { addCustomExercise, removeCustomExercise, UPLOAD_LIMIT } from '../../data/catalog';

interface Row {
  key: number;
  name: string;
  file: File | null;
}

/** 화면구성.pptx 1번: No / 운동명 / 동영상 Upload / 저장 / 운동 설계 */
export function RegisterPage() {
  const { exercises, reloadCatalog } = useApp();
  const [rows, setRows] = useState<Row[]>([{ key: 1, name: '', file: null }]);
  const [messages, setMessages] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const uploads = exercises.filter((e) => e.origin === 'upload');
  const patch = (key: number, changes: Partial<Row>) => setRows((r) => r.map((row) => (row.key === key ? { ...row, ...changes } : row)));

  const save = async () => {
    setBusy(true);
    const problems: string[] = [];
    const remaining: Row[] = [];
    let added = 0;
    const names = new Set(exercises.map((e) => e.nameKo));
    for (const [i, row] of rows.entries()) {
      const name = row.name.trim();
      if (!name && !row.file) continue;
      const fail = (message: string) => {
        problems.push(`${i + 1}번: ${message}`);
        remaining.push(row);
      };
      if (!name || name.length > 80) fail('운동명을 1~80자로 입력해 주세요.');
      else if (names.has(name)) fail('같은 이름의 운동이 있습니다.');
      else if (!row.file) fail('동영상 파일을 선택해 주세요.');
      else if (!['video/mp4', 'video/webm'].includes(row.file.type)) fail('MP4 또는 WebM 파일만 올릴 수 있습니다.');
      else if (row.file.size > UPLOAD_LIMIT) fail('파일은 200MB 이하여야 합니다.');
      else {
        try {
          await addCustomExercise(name, row.file, await inspectUpload(row.file));
          names.add(name);
          added++;
        } catch (error) {
          fail(error instanceof Error ? error.message : '저장하지 못했습니다.');
        }
      }
    }
    if (added) problems.unshift(`${added}개 운동을 등록했습니다.`);
    if (!added && !problems.length) problems.push('등록할 내용이 없습니다.');
    setMessages(problems);
    setRows(remaining.length ? remaining : [{ key: Date.now(), name: '', file: null }]);
    await reloadCatalog();
    setBusy(false);
  };

  return (
    <section className="card">
      <h1>운동 등록</h1>
      <p>영상은 이 브라우저 안에만 저장되며 외부로 전송하지 않습니다. MP4/WebM, 200MB 이하. 사용 권한이 있는 영상만 올려 주세요.</p>
      <table className="register">
        <thead>
          <tr>
            <th>No</th>
            <th>운동 명</th>
            <th>동영상</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={row.key}>
              <td>{i + 1}</td>
              <td>
                <input aria-label={`${i + 1}번 운동명`} value={row.name} maxLength={80} onChange={(e) => patch(row.key, { name: e.target.value })} />
              </td>
              <td>
                <input
                  type="file"
                  aria-label={`${i + 1}번 동영상 Upload`}
                  accept="video/mp4,video/webm"
                  onChange={(e) => patch(row.key, { file: e.target.files?.[0] ?? null })}
                />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <div className="actions bottom">
        <button type="button" onClick={() => setRows([...rows, { key: Date.now(), name: '', file: null }])}>
          행 추가
        </button>
        <button type="button" className="primary" disabled={busy} onClick={() => void save()}>
          {busy ? '저장 중…' : '저장'}
        </button>
        <Link className="btn primary" to="/admin/routines/new">
          운동 설계
        </Link>
      </div>
      {messages.length > 0 && (
        <ul role="status" className="banner">
          {messages.map((m) => (
            <li key={m}>{m}</li>
          ))}
        </ul>
      )}
      {uploads.length > 0 && (
        <>
          <h2>직접 등록한 운동</h2>
          <ul className="manage-list">
            {uploads.map((e) => (
              <li key={e.id}>
                <span>
                  <Thumb exercise={e} /> <strong>{e.nameKo}</strong>
                </span>
                <button
                  type="button"
                  className="danger"
                  aria-label={`${e.nameKo} 삭제`}
                  onClick={async () => {
                    const users = await removeCustomExercise(e.id);
                    setMessages([users.length ? `사용 중이라 삭제할 수 없습니다: ${users.join(', ')}` : `${e.nameKo} 삭제됨`]);
                    await reloadCatalog();
                  }}
                >
                  삭제
                </button>
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  );
}
