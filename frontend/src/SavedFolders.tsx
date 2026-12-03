import { useEffect, useRef, useState } from 'react';
type Category = 'Review First' | 'Needs Review';
type Entry = {request_id: string; position: number; category: Category};
type Cursor = [string, number];
function Folder({token, category, revision, changed}: {token: string; category: Category; revision: number; changed: () => void}) {
  const [items, setItems] = useState<Entry[]>([]);
  const [cursor, setCursor] = useState<Cursor | null>(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [detail, setDetail] = useState<{entry: Entry; value: unknown} | null>(null);
  const pending = useRef<AbortController | null>(null);
  const headers = {Authorization: `Bearer ${token}`};
  async function run(action: (signal: AbortSignal) => Promise<void>) {
    if (pending.current) return;
    const controller = new AbortController();
    pending.current = controller; setBusy(true); setError('');
    try { await action(controller.signal); }
    catch { if (!controller.signal.aborted) setError('Request failed. Refresh the folder before retrying.'); }
    finally { if (pending.current === controller) { pending.current = null; setBusy(false); } }
  }
  function load(next?: Cursor) {
    return run(async signal => {
      const query = new URLSearchParams({category, limit: '50'});
      if (next) { query.set('after_id', next[0]); query.set('after_position', String(next[1])); }
      const response = await fetch(`/api/library/folders?${query}`, {headers, signal, cache: 'no-store'});
      if (!response.ok) throw new Error('Folder unavailable');
      const data = await response.json();
      if (!Array.isArray(data.items)) throw new Error('Invalid folder');
      if (!signal.aborted) { setItems(data.items); setCursor(data.next_cursor ?? null); setDetail(null); }
    });
  }
  useEffect(() => {
    pending.current?.abort(); pending.current = null;
    setItems([]); setCursor(null); setDetail(null);
    void load();
    return () => { pending.current?.abort(); pending.current = null; };
  }, [token, category, revision]);
  function inspect(entry: Entry) {
    void run(async signal => {
      const response = await fetch(`/api/library/history/${encodeURIComponent(entry.request_id)}`, {headers, signal, cache: 'no-store'});
      if (!response.ok) throw new Error('Analysis unavailable');
      const data = await response.json();
      if (!Array.isArray(data) || !data[entry.position]) throw new Error('Candidate unavailable');
      if (!signal.aborted) setDetail({entry, value: data[entry.position]});
    });
  }
  function download(entry: Entry) {
    void run(async signal => {
      const lookup = await fetch(`/api/library/candidate-original/${encodeURIComponent(entry.request_id)}/${entry.position}`, {headers, signal, cache:'no-store'});
      if (lookup.status === 404) { setError('Original resume unavailable. Saved evidence remains accessible.'); return; }
      if (!lookup.ok) throw new Error('Original unavailable');
      const original = await lookup.json();
      const response = await fetch(`/api/library/originals/${encodeURIComponent(original.file_id)}`, {headers, signal, cache:'no-store'});
      if (!response.ok) throw new Error('Download failed');
      const blob = await response.blob();
      if (signal.aborted) return;
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url; link.download = original.filename;
      document.body.appendChild(link); link.click(); link.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    });
  }
  function move(entry: Entry) {
    void run(async signal => {
      const response = await fetch('/api/library/folders/review', {method:'POST', headers:{...headers,'Content-Type':'application/json'}, signal, body:JSON.stringify({...entry,category:category === 'Review First' ? 'Needs Review' : 'Review First'})});
      if (!response.ok) throw new Error('Review update failed');
      if (!signal.aborted) changed();
    });
  }
  return <section className={`result-category ${category === 'Review First' ? 'green' : 'red'}`} aria-label={`Saved ${category}`} aria-busy={busy}>
    <h2><span className="category-dot"/>{category}</h2>
    <button className="secondary" disabled={busy} onClick={() => void load()}>Refresh folder</button>
    {error && <p role="alert">{error}</p>}
    {!items.length && !busy && !error && <p className="empty">No saved candidates on this page.</p>}
    {items.map(entry => <article className="candidate-card" key={JSON.stringify([entry.request_id,entry.position])}>
      <h3>Candidate {entry.position + 1}</h3><p className="hint" style={{overflowWrap:'anywhere'}}>Analysis: {entry.request_id}</p>
      <button className="secondary" disabled={busy} onClick={() => inspect(entry)}>Inspect evidence</button>
      <button className="secondary" disabled={busy} onClick={() => download(entry)}>Download original</button>
      <button className="secondary" disabled={busy} onClick={() => move(entry)}>Move to {category === 'Review First' ? 'Needs Review' : 'Review First'}</button>
    </article>)}
    {cursor && <button className="secondary" disabled={busy} onClick={() => void load(cursor)}>Next page</button>}
    {detail && <article className="candidate-card"><h3>Candidate {detail.entry.position + 1} evidence</h3><pre style={{whiteSpace:'pre-wrap',overflowWrap:'anywhere'}}>{JSON.stringify(detail.value,null,2)}</pre><button className="secondary" onClick={() => setDetail(null)}>Close evidence</button></article>}
  </section>;
}
export default function SavedFolders({token}: {token: string}) {
  const [revision, setRevision] = useState(0);
  const changed = () => setRevision(value => value + 1);
  return <section aria-label="Saved candidate folders"><h2>Saved candidate folders</h2><p className="disclosure">Review priorities are saved. No automatic hiring decisions.</p><div className="results"><Folder token={token} category="Review First" revision={revision} changed={changed}/><Folder token={token} category="Needs Review" revision={revision} changed={changed}/></div></section>;
}
