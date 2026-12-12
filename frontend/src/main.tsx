import React from 'react';
import { createRoot } from 'react-dom/client';
import AuthGate from './AuthGate';
import './style.css';
import { startAudience } from './audience';
startAudience();

createRoot(document.getElementById('root')!).render(<React.StrictMode><AuthGate/></React.StrictMode>);
