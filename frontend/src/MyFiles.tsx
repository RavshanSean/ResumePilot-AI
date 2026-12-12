import { useState } from 'react';
import { FolderOpen, Files, History } from 'lucide-react';
import SavedFolders from './SavedFolders';
import SavedOriginals from './SavedOriginals';
import SavedHistory from './SavedHistory';

type View = 'candidates' | 'originals' | 'history';

export default function MyFiles({token}: {token: string}) {
  const [view, setView] = useState<View>('candidates');

  return <section className="pilot-library" aria-label="My Files">
    <header className="pilot-library-heading">
      <FolderOpen size={28} aria-hidden="true"/>
      <h1>My Files</h1>
    </header>

    <p className="pilot-description">
      Access your saved candidates, original resumes and analysis history.
    </p>

    <nav className="pilot-library-tabs" aria-label="File categories">
      <button
        aria-pressed={view === 'candidates'}
        onClick={() => setView('candidates')}
      >
        <FolderOpen size={17} aria-hidden="true"/>
        Candidates
      </button>

      <button
        aria-pressed={view === 'originals'}
        onClick={() => setView('originals')}
      >
        <Files size={17} aria-hidden="true"/>
        Originals
      </button>

      <button
        aria-pressed={view === 'history'}
        onClick={() => setView('history')}
      >
        <History size={17} aria-hidden="true"/>
        History
      </button>
    </nav>

    <div className="pilot-library-content">
      {view === 'candidates' && <SavedFolders token={token}/>}
      {view === 'originals' && <SavedOriginals token={token}/>}
      {view === 'history' && <SavedHistory token={token}/>}
    </div>
  </section>;
}
