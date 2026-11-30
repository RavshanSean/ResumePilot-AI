// Opt-in upload client. Does not submit analysis or reserve credits.
export async function uploadBulk(files: readonly File[], token: string, onProgress: (count: number) => void = () => {}, request: typeof fetch = fetch) {
  if (!token || files.length < 1 || files.length > 10000 || files.some(f => f.size < 1 || f.size > 10 * 1024 * 1024)) throw new Error('Invalid bulk upload.');
  const headers = { Authorization: `Bearer ${token}` };
  const start = await request('/api/bulk/sessions', { method: 'POST', headers: {...headers, 'Content-Type': 'application/json'}, body: JSON.stringify({sizes: files.map(f => f.size)}) });
  if (!start.ok) throw new Error('Could not create bulk session.');
  const session = await start.json();
  if (typeof session.session_id !== 'string' || !/^[a-f0-9]{48}$/.test(session.session_id) || !Array.isArray(session.chunks)) throw new Error('Invalid session response.');
  let cursor = 0;
  for (const range of session.chunks) {
    if (!Array.isArray(range) || range.length !== 2 || range[0] !== cursor || !Number.isInteger(range[1]) || range[1] <= cursor || range[1] > files.length || range[1] - cursor > 30 || files.slice(cursor, range[1]).reduce((n,f) => n+f.size,0) > 32*1024*1024) throw new Error('Invalid chunk plan.');
    cursor = range[1];
  }
  if (cursor !== files.length) throw new Error('Incomplete chunk plan.');
  const path = `/api/bulk/sessions/${session.session_id}`;
  for (let i = 0; i < session.chunks.length; i++) {
    const [start, end] = session.chunks[i];
    const body = new FormData();
    files.slice(start,end).forEach(f => body.append('files',f));
    const response = await request(`${path}/chunks/${i}`, {method:'POST',headers,body});
    if (!response.ok) throw new Error(`Upload stopped at chunk ${i+1}.`);
    onProgress(end);
  }
  const response = await request(path,{headers});
  if (!response.ok) throw new Error('Could not verify upload.');
  const status = await response.json();
  if (status.ready !== true || status.uploaded_count !== files.length || status.file_count !== files.length) throw new Error('Upload incomplete.');
  return session.session_id as string;
}
