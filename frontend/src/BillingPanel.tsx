import { useEffect, useState } from 'react';
type Package = {id: string; credits: number; cents: number};
export default function BillingPanel({token}: {token: string}) {
  const [packages, setPackages] = useState<Package[]>([]);
  const [enabled, setEnabled] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  useEffect(() => {
    const controller = new AbortController();
    fetch('/api/billing/packages', {signal: controller.signal, cache: 'no-store'})
      .then(r => {if (!r.ok) throw new Error(); return r.json();})
      .then(p => {setPackages(p.packages); setEnabled(p.checkout_enabled === true);})
      .catch(() => {if (!controller.signal.aborted) setError('Credit packages unavailable.');});
    return () => controller.abort();
  }, []);
  async function buy(id: string) {
    if (busy || !enabled) return;
    setBusy(true); setError('');
    try {
      const r = await fetch('/api/billing/checkout', {method: 'POST', headers: {Authorization: `Bearer ${token}`, 'Content-Type': 'application/json'}, body: JSON.stringify({package: id})});
      if (!r.ok) throw new Error();
      const p = await r.json();
      const url = new URL(p.checkout_url);
      if (url.origin !== 'https://checkout.stripe.com') throw new Error();
      window.location.assign(url.href);
    } catch {setError('Checkout unavailable. No credits have been granted.');}
    finally {setBusy(false);}
  }
  return <details open><summary>Buy analysis credits (test mode)</summary>
    <p className="hint">Test payments only. Prices are provisional. Credits are granted after verified payment.</p>
    {packages.map(p => <button className="secondary" key={p.id} disabled={!enabled || busy} onClick={() => void buy(p.id)}>{p.credits} credits · ${(p.cents / 100).toFixed(2)}</button>)}
    {error && <p role="alert">{error}</p>}
  </details>;
}
