import BillingPanel from './BillingPanel';
import SavedOriginals from './SavedOriginals';
import SavedFolders from './SavedFolders';
import SavedHistory from './SavedHistory';
import { useEffect, useRef, useState } from 'react';
import { FileText, FolderOpen, LoaderCircle, Sparkles, UploadCloud, X } from 'lucide-react';
import { fileError } from './files';
import { uploadBulk } from './bulkUpload';
const BULK_LIMIT = 10000;
import { attachOriginals, MAX_FILES, updateReview } from './screening';
import type { Candidate, Decision, ReviewCategory } from './screening';

export function CandidateCard({ candidate, onChange }: {
  candidate: Candidate;
  onChange: (changes: Partial<Pick<Candidate, 'category' | 'decision'>>) => void;
}) {
  const [originalUrl, setOriginalUrl] = useState('');
  useEffect(() => {
    const url = URL.createObjectURL(candidate.original);
    setOriginalUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [candidate.original]);
  return <article className="candidate-card">
    <div className="candidate-heading"><FileText size={18} aria-hidden="true"/><h3>{candidate.filename}</h3></div>
    <details>
      <summary>Inspect resume & evidence</summary>
      {originalUrl && <a className="original-link" href={originalUrl} download={candidate.filename}>Download original resume</a>}
      {originalUrl && /\.pdf$/i.test(candidate.filename) && <a className="original-link" href={originalUrl} target="_blank" rel="noopener noreferrer">Open original PDF</a>}
      <p className="hint">{candidate.summary}</p>
      {candidate.requirements?.map((item, index) =>
        <p className="hint" key={index}>
          <strong>{item.requirement}</strong>: {item.status.replace('_', ' ')}
          {item.evidence ? ` | Evidence: "${item.evidence}"` : ''}
        </p>
      )}
      <h4>Qualification evidence · extracted text</h4>
      <pre>{candidate.evidence}</pre>
      <p className="hint">First 2,000 characters. AI findings are review priorities, not hiring decisions. Verify all evidence against the original.</p>
    </details>
    <div className="review-controls">
      <label>Review priority<select value={candidate.category} onChange={e => onChange({ category: e.target.value as ReviewCategory })}><option>Needs Review</option><option>Review First</option></select></label>
      <label>Manual decision<select value={candidate.decision} onChange={e => onChange({ decision: e.target.value as Decision })}><option>Undecided</option><option>Shortlisted</option><option>Reviewed</option></select></label>
    </div>
  </article>;
}

export default function App({ token = '' }: { token?: string }) {
  const [files, setFiles] = useState<File[]>([]);
  const [requirements, setRequirements] = useState('');
  const [candidates, setCandidates] = useState<Candidate[]>([]);
  const [errors, setErrors] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [bulkStatus, setBulkStatus] = useState('');
  const [bulkRun, setBulkRun] = useState<{id: string; requirements: string; token: string} | null>(null);
  const activeRun = bulkRun?.token === token ? bulkRun : null;

  async function bulkAction(action: 'schedule' | 'progress') {
    if (!activeRun || busy) return;
    setBusy(true);
    setErrors([]);
    try {
      const response = await fetch(`/api/bulk/sessions/${activeRun.id}/${action}`, {
        method: 'POST', headers: {Authorization: `Bearer ${token}`, 'Content-Type': 'application/json'},
        body: JSON.stringify({requirements: activeRun.requirements}),
      });
      if (!response.ok) throw new Error('Bulk request failed. Check progress before retrying scheduling.');
      const result = await response.json();
      if (action === 'schedule') setBulkStatus(`Newly queued chunks: ${result.newly_scheduled_chunks}. Check progress for current status.`);
      else setBulkStatus(Object.entries(result.counts).map(([key, value]) => `${key}: ${value}`).join(' · '));
    } catch (error) {
      setErrors([error instanceof Error ? error.message : 'Bulk request failed.']);
    } finally {
      setBusy(false);
      await refreshCredits();
    }
  }
  const bulkEnabled = import.meta.env.VITE_ENABLE_BULK_UPLOAD === '1' && !!token;
  useEffect(() => {
    if (!bulkEnabled || !activeRun) return;
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    async function poll() {
      if (!activeRun || controller.signal.aborted) return;
      try {
        const response = await fetch(`/api/bulk/sessions/${activeRun.id}/progress`, {
          method: 'POST', headers: {Authorization: `Bearer ${token}`, 'Content-Type': 'application/json'},
          body: JSON.stringify({requirements: activeRun.requirements}), signal: controller.signal, cache: 'no-store',
        });
        if (!response.ok) throw new Error('Progress unavailable');
        const result = await response.json();
        if (!controller.signal.aborted) setBulkStatus(Object.entries(result.counts).map(([key, value]) => `${key}: ${value}`).join(' · '));
      } catch { /* Manual progress remains available. */ }
      if (!controller.signal.aborted) timer = setTimeout(poll, 5000);
    }
    timer = setTimeout(poll, 5000);
    return () => { controller.abort(); clearTimeout(timer); };
  }, [bulkEnabled, activeRun, token]);
  const selectionLimit = bulkEnabled ? BULK_LIMIT : MAX_FILES;
  const [credits, setCredits] = useState<number | null>(null);

  async function refreshCredits() {
    if (!token) return;
    try {
      const response = await fetch('/api/credits/balance', {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (response.ok) {
        const result = await response.json();
        setCredits(result.balance);
      }
    } catch {
      // Balance is informational; backend enforces all credit limits.
    }
  }

  useEffect(() => {
    void refreshCredits();
  }, [token]);
  const input = useRef<HTMLInputElement>(null);
  const folder = useRef<HTMLInputElement>(null);

  function addFiles(incoming: FileList | null) {
    if (!incoming || busy) return;
    const next = [...files], issues: string[] = [];
    Array.from(incoming).forEach(file => {
      const issue = fileError(file);
      if (issue) issues.push(issue);
      else if (!next.some(f => f.name === file.name && f.size === file.size && f.lastModified === file.lastModified && f.webkitRelativePath === file.webkitRelativePath)) next.push(file);
    });
    if (next.length > selectionLimit) issues.push(`Up to ${selectionLimit} files per batch. Extra files were not added.`);
    setFiles(next.slice(0, selectionLimit));
    setBulkStatus('');
    setBulkRun(null);
    setErrors(issues);
  }

  async function stageBulk() {
    if (!bulkEnabled || busy || !files.length || !requirements.trim()) return;
    setBulkRun(null);
    setBusy(true);
    setErrors([]);
    setBulkStatus('Uploading resumes…');
    try {
      const id = await uploadBulk([...files], token, count => setBulkStatus(`Uploaded ${count} of ${files.length} resumes`));
      setBulkRun({id, requirements, token});
      setBulkStatus('Upload verified. Ready to schedule analysis.');
    } catch (error) {
      setBulkStatus('Upload not verified.');
      setErrors([error instanceof Error ? error.message : 'Bulk upload failed.']);
    } finally {
      setBusy(false);
    }
  }

  async function analyze() {
    if (!files.length || files.length > MAX_FILES || !requirements.trim() || busy) return;
    setBusy(true);
    setErrors([]);
    const batch = [...files];
    const data = new FormData();
    batch.forEach(file => data.append('files', file));
    data.append('requirements', requirements);
    data.append('request_id', crypto.randomUUID());
    try {
      const response = await fetch('/api/analyze', {
        method: 'POST',
        body: data,
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      });
      if (!response.ok) {
        const payload = await response.json().catch(() => null);
        const message = typeof payload?.detail === 'string'
          ? payload.detail
          : 'Could not process resumes. Check the backend and upload limits.';
        throw new Error(message);
      }
      const result = await response.json();
      setCandidates(attachOriginals(result.candidates, batch));
      setErrors(result.errors.map((error: { filename: string; message: string }) => `${error.filename}: ${error.message}`));
    } catch (error) {
      setErrors([error instanceof Error ? error.message : 'Could not connect to the local API.']);
    } finally {
      setBusy(false);
      await refreshCredits();
    }
  }

  return <main className="workspace">
    <header className="brand"><span className="brand-icon"><Sparkles size={25} aria-hidden="true"/></span><h1>ResumePilot <span>AI</span></h1></header>
    <section className="inputs" aria-label="Resume screening inputs">
      {credits !== null && <p className="disclosure" role="status">
        Available AI analysis credits: <strong>{credits}</strong>
      </p>}
      {token && <BillingPanel key={token} token={token}/>}
      <label className="job-label" htmlFor="requirements">Job requirements</label>
      <textarea id="requirements" maxLength={20000} disabled={busy} value={requirements} onChange={e => setRequirements(e.target.value)} placeholder="Describe the role, essential skills, and experience…"/>
      <div className="dropzone" onDragOver={e => e.preventDefault()} onDrop={e => { e.preventDefault(); addFiles(e.dataTransfer.files); }}>
        <UploadCloud size={30} aria-hidden="true"/>
        <h2>Drop your resumes here</h2>
        <p>PDF / DOCX · 10 MB per file · Up to {selectionLimit} per batch</p>
        <div className="upload-actions">
          <button className="secondary" disabled={busy} onClick={() => input.current?.click()}><FileText size={16}/>Choose files</button>
          <button className="secondary" disabled={busy} onClick={() => folder.current?.click()}><FolderOpen size={16}/>Choose folder</button>
        </div>
        <input ref={input} aria-label="Upload resume files" type="file" multiple accept=".pdf,.docx" hidden onChange={e => { addFiles(e.target.files); e.target.value = ''; }}/>
        <input ref={folder} aria-label="Upload resume folder" type="file" multiple hidden {...{ webkitdirectory: '', directory: '' }} onChange={e => { addFiles(e.target.files); e.target.value = ''; }}/>
      </div>
      {!!files.length && <ul className="file-list" aria-label="Selected resumes">{files.map((file, index) => <li key={index}><FileText size={15} aria-hidden="true"/><span>{file.webkitRelativePath || file.name}</span><button aria-label={`Remove ${file.webkitRelativePath || file.name}`} disabled={busy} onClick={() => { setBulkRun(null); setBulkStatus(''); setFiles(current => current.filter((_, i) => i !== index)); }}><X size={16}/></button></li>)}</ul>}
      {bulkEnabled && <button className="secondary" disabled={!files.length || busy || !requirements.trim()} onClick={stageBulk}>Upload bulk resumes</button>}
      {bulkEnabled && activeRun && <div className="upload-actions">
        <button className="secondary" disabled={busy || activeRun.requirements !== requirements} onClick={() => void bulkAction('schedule')}>Schedule bulk analysis (uses credits)</button>
        <button className="secondary" disabled={busy} onClick={() => void bulkAction('progress')}>Check analysis progress</button>
      </div>}
      {bulkEnabled && bulkStatus && <p className="disclosure" role="status">{bulkStatus}</p>}
      {files.length > MAX_FILES && <p className="disclosure">Use bulk upload and scheduling for larger batches. Results are not displayed here yet.</p>}
      <button className="analyze" disabled={!files.length || files.length > MAX_FILES || !requirements.trim() || busy} onClick={analyze}>{busy ? <LoaderCircle className="spin" size={19}/> : <Sparkles size={19}/>} {busy ? 'Analyzing resumes…' : 'Analyze Resumes'}</button>
      <p className="disclosure" role="status">AI-assisted screening. Human review is required for every candidate. Enter one essential requirement per line.</p>
      {!!errors.length && <div className="errors" role="alert">{errors.map((error, i) => <p key={i}>{error}</p>)}</div>}
    </section>
    <section className="results" aria-label="Resume review results" aria-busy={busy}>
      {(['Review First', 'Needs Review'] as const).map(category => <section className={`result-category ${category === 'Review First' ? 'green' : 'red'}`} key={category} aria-label={category}>
        <h2><span className="category-dot"/>{category}</h2>
        {candidates.filter(candidate => candidate.category === category).map(candidate => <CandidateCard key={candidate.id} candidate={candidate} onChange={changes => setCandidates(current => updateReview(current, candidate.id, changes))}/>)}
        {!candidates.some(candidate => candidate.category === category) && <p className="empty">{category === 'Review First' ? 'Candidates with evidence supporting every essential requirement appear here.' : 'Candidates requiring further review appear here.'}</p>}
      </section>)}
    </section>
    {token && import.meta.env.VITE_ENABLE_LIBRARY === '1' && <SavedHistory key={token} token={token}/>}
    {token && import.meta.env.VITE_ENABLE_LIBRARY === '1' && <SavedFolders key={token} token={token}/>}
    {token && import.meta.env.VITE_ENABLE_LIBRARY === '1' && <SavedOriginals key={token} token={token}/>}
    <p className="review-note">AI suggests review priorities. You control all decisions. No automatic rejections. Unsaved local reviews reset on reload.</p>
  </main>;
}
