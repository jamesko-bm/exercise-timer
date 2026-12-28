import { useApp } from '../../app/context';

export function AssetStatusPage() {
  const { exercises } = useApp();
  return (
    <section className="card">
      <h1>개발용 에셋 상태</h1>
      <p>파일 해시·코덱 검증은 <code>npm run validate:assets</code> 결과를 기준으로 합니다.</p>
      <table className="register">
        <thead>
          <tr>
            <th>id</th>
            <th>등록</th>
            <th>영상</th>
            <th>상태</th>
          </tr>
        </thead>
        <tbody>
          {exercises.map((e) => (
            <tr key={e.id}>
              <td>{e.id}</td>
              <td>{e.origin === 'builtin' ? '기본' : '업로드'}</td>
              <td>{e.video ? '있음' : '없음'}</td>
              <td>{e.status}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
