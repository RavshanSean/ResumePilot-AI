// First-party, best-effort audience estimates; no account or resume data.
export function startAudience() {
  try {
    if (navigator.doNotTrack === '1' || (navigator as Navigator & {globalPrivacyControl?: boolean}).globalPrivacyControl) return;
    let id = localStorage.getItem('rp_audience_v1');
    if (!id || !/^[a-f0-9]{32}$/.test(id)) {
      id = Array.from(crypto.getRandomValues(new Uint8Array(16)), n => n.toString(16).padStart(2,'0')).join('');
      localStorage.setItem('rp_audience_v1', id);
    }
    const host = document.referrer ? new URL(document.referrer).hostname : '';
    const source = !host || host === location.hostname ? 'direct' : /(^|\.)(google\.[a-z.]+|bing\.com|duckduckgo\.com)$/.test(host) ? 'search' : /(^|\.)(linkedin\.com|facebook\.com|instagram\.com|tiktok\.com|reddit\.com|youtube\.com|x\.com)$/.test(host) ? 'social' : 'other';
    const ping = (event: string) => { if (document.visibilityState === 'visible') void fetch('/api/audience/ping', {method:'POST',credentials:'omit',headers:{'X-Audience-Id':id!, 'X-Audience-Source':source,'X-Audience-Event':event}}).catch(()=>{}); };
    ping('view'); window.setInterval(()=>ping('heartbeat'),120000);
  } catch { /* analytics must never block the application */ }
}
