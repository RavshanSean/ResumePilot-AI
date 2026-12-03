import { useEffect, useRef, useState } from 'react';
type Original = {file_id: string; filename: string; byte_count: number};
export default function SavedOriginals({token}: {token: string}) {
  const [items, setItems] = useState<Original[]>([]);
  const [next, setNext] = useState('');
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');
  const pending = useRef<AbortController | null>(null);
  useEffect(() => () => pending.current?.abort(), []);
  async function run(action: 'list' | 'download' | 'delete', item?: Original, after = '') {
    if (pending.current) return;
    if (action === 'delete' && !window.confirm('Delete this archived original? Analysis evidence, temporary copies and backups are not deleted by this action.')) return;
    const controller = new AbortController();
    pending.current = controller;
    setBusy(true); setMessage('');
    try {
      const path = action === 'list' ? `/api/library/originals?${new URLSearchParams({after, limit: '100'})}` : `/api/library/originals/${encodeURIComponent(item!.file_id)}`;
      const response = await fetch(path, {method: action === 'delete' ? 'DELETE' : 'GET', headers: {Authorization: `Bearer ${token}`}, cache: 'no-store', signal: controller.signal});
      if (!response.ok) throw new Error('Request failed');
      if (action === 'list') {
        const data = await response.json();
        if (!Array.isArray(data.items)) throw new Error('Invalid response');
        if (controller.signal.aborted) return;
        setItems(data.items); setNext(data.items.length === 100 ? data.items[99].file_id : '');
      } else if (action === 'download') {
        const blob = await response.blob();
        if (controller.signal.aborted) return;
        const url = URL.createObjectURL(blob);
        const link = document.createElement('a');
        link.href = url; link.download = item!.filename;
        document.body.appendChild(link); link.click(); link.remove();
        window.setTimeout(() => URL.revokeObjectURL(url), 30000);
      } else {
        if (controller.signal.aborted) return;
        setItems(current => current.filter(row => row.file_id !== item!.file_id));
        setMessage('Archived original deleted.');
      }
    } catch { if (!controller.signal.aborted) setMessage('Original request failed. Refresh the list before retrying.'); }
    finally { pending.current = null; if (!controller.signal.aborted) setBusy(false); }
  }
  return <section className="inputs" aria-label="Saved original resumes">
    <h2>Saved original resumes</h2>
    <button className="secondary" disabled={busy} onClick={() => void run('list')}>Load originals</button>
    {message && <p role="status">{message}</p>}
    {items.map(item => <article className="candidate-card" key={item.file_id}>
      <h3>{item.filename}</h3><p className="hint">{Math.ceil(item.byte_count / 1024)} KB</p>
      <div className="upload-actions">
        <button className="secondary" disabled={busy} onClick={() => void run('download', item)}>Download original</button>
        <button className="secondary" disabled={busy} onClick={() => void run('delete', item)}>Delete archived original</button>
      </div>
    </article>)}
    {next && <button className="secondary" disabled={busy} onClick={() => void run('list', undefined, next)}>Next page</button>}
  </section>;
}
