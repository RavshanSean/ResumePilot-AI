import { useState } from 'react';
import type { FormEvent } from 'react';
import { Headset, Send, ShieldCheck, LoaderCircle } from 'lucide-react';
import './support.css';

const categories = [
  'Technical problem',
  'Payment or billing',
  'Missing credits',
  'Account issue',
  'Resume analysis issue',
  'Feature suggestion',
  'Other',
];

export default function SupportPanel({ token }: { token: string }) {
  const [category, setCategory] = useState('');
  const [subject, setSubject] = useState('');
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState('');
  const [success, setSuccess] = useState(false);

  const enabled = import.meta.env.VITE_ENABLE_SUPPORT === '1';

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    if (!enabled || busy || !category ||
        !subject.trim() || !message.trim()) return;

    setBusy(true);
    setStatus('');
    setSuccess(false);

    try {
      const response = await fetch('/api/support/requests', {
        method: 'POST',
        headers: {
          Authorization: `Bearer ${token}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          category,
          subject: subject.trim(),
          message: message.trim(),
        }),
      });

      if (!response.ok) {
        if (response.status === 429) {
          throw new Error('Too many requests. Please try again later.');
        }

        if (response.status === 401) {
          throw new Error('Your session has expired. Please sign in again.');
        }

        throw new Error('Unable to submit your request. Please try again later.');
      }

      setSuccess(true);
      setStatus('Thank you for choosing ResumePilot AI! Your support request has been received. Please allow us some time to review your issue. We appreciate your patience.');
      setCategory('');
      setSubject('');
      setMessage('');
    } catch (error) {
      setStatus(error instanceof Error
        ? error.message
        : 'Unable to connect to customer support.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="pilot-support">
      <h1>Customer Support</h1>

      <p className="pilot-description">
        Experiencing an issue? Send us a message and
        we'll help you resolve it.
      </p>

      <form className="pilot-support-card" onSubmit={submit}>
        <div className="pilot-support-heading">
          <Headset size={23} aria-hidden="true"/>
          <h2>Submit a support request</h2>
        </div>

        <label htmlFor="support-category">Issue category</label>
        <select
          id="support-category"
          value={category}
          required
          disabled={busy}
          onChange={event => setCategory(event.target.value)}
        >
          <option value="">Select an issue</option>
          {categories.map(item =>
            <option key={item} value={item}>{item}</option>
          )}
        </select>

        <label htmlFor="support-subject">Subject</label>
        <input
          id="support-subject"
          value={subject}
          maxLength={150}
          required
          disabled={busy}
          placeholder="Briefly describe your issue"
          onChange={event => setSubject(event.target.value)}
        />

        <label htmlFor="support-message">Message</label>
        <textarea
          id="support-message"
          value={message}
          maxLength={3000}
          required
          disabled={busy}
          rows={6}
          placeholder="Tell us what happened..."
          onChange={event => setMessage(event.target.value)}
        />

        <span className="pilot-support-counter">
          {message.length}/3000
        </span>

        <div className="pilot-support-privacy">
          <ShieldCheck size={20} aria-hidden="true"/>
          <p>
            Your account will be identified automatically.
            Please do not include passwords, payment card
            details or confidential resume information.
          </p>
        </div>

        {!enabled && (
          <p className="pilot-support-notice" role="status">
            Support delivery is not connected yet.
          </p>
        )}

        {status && (
          <p
            className={success
              ? 'pilot-support-success'
              : 'pilot-support-error'}
            role={success ? 'status' : 'alert'}
          >
            {status}
          </p>
        )}

        <button
          className="pilot-support-submit"
          type="submit"
          disabled={!enabled || busy || !category ||
            !subject.trim() || !message.trim()}
        >
          {busy
            ? <LoaderCircle size={18} className="spin"/>
            : <Send size={18}/>}
          {busy ? 'Sending...' : 'Send message'}
        </button>
      </form>
    </section>
  );
}
