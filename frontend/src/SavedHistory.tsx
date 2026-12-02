import { useEffect, useRef, useState } from 'react';
type Entry = {request_id: string; completed_at: number};
type Cursor = [number, string];
export default function SavedHistory({token}: {token: string}) {
  const [items, setItems] = useState<Entry[]>([]);
  const [cursor, setCursor] = useState<Cursor | null>(null);
  const [detail, setDetail] = useState<unknown>(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const pending = useRef<AbortController | null>(null);
  useEffect(() => () => pending.current?.abort(), []);
  async function load(id?: string, next?: Cursor) {
    if (pending.current) return;
    const controller = new AbortController();
    pending.current = controller;
    setBusy(true); setError(''); setDetail(null);
    try {
      const query = new URLSearchParams({limit: '50'});
      if (next) { query.set('before_time', String(next[0])); query.set('before_id', next[1]); }
      const path = id === undefined ? `/api/library/history?${query}` : `/api/library/history/${encodeURIComponent(id)}`;
      const response = await fetch(path, {headers: {Authorization: `Bearer ${token}`}, signal: controller.signal, cache: 'no-store'});
      if (!response.ok) throw new Error('Saved history unavailable.');
      const data = await response.json();
      if (controller.signal.aborted) return;
      if (id !== undefined) setDetail(data);
      else { if (!Array.isArray(data.items)) throw new Error('Invalid history response.'); setItems(data.items); setCursor(data.next_cursor ?? null); }
    } catch { if (!controller.signal.aborted) setError('Could not load saved analysis history.'); }
    finally { pending.current = null; if (!controller.signal.aborted) setBusy(false); }
  }
  return <section className="inputs" aria-label="Saved analysis history">
    <h2>Saved analysis history</h2>
    <button className="secondary" disabled={busy} onClick={() => void load()}>Load history</button>
    {error && <p role="alert">{error}</p>}
    {items.map(item => <article className="candidate-card" key={item.request_id}>
      <p>{new Date(item.completed_at * 1000).toLocaleString()}</p>
      <button className="secondary" disabled={busy} onClick={() => void load(item.request_id)}>View analysis</button>
    </article>)}
    {cursor && <button className="secondary" disabled={busy} onClick={() => void load(undefined, cursor)}>Next page</button>}
    {detail !== null && <article className="candidate-card"><h3>Saved analysis evidence</h3><pre style={{whiteSpace:'pre-wrap',overflowWrap:'anywhere'}}>{JSON.stringify(detail, null, 2)}</pre><button className="secondary" onClick={() => setDetail(null)}>Close analysis</button></article>}
  </section>;
}
