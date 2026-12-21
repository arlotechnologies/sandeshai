'use client';

import Link from 'next/link';
import { useState } from 'react';
import RevealAnimation from '@/src/components/animation/reveal-animation';

const API = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1';

const SNIPPETS: Record<string, (k: string) => string> = {
  curl: (k) => `curl -X POST ${API}/emails \\
  -H "X-API-Key: ${k}" \\
  -H "Content-Type: application/json" \\
  -H "Idempotency-Key: otp-4821" \\
  -d '{
    "from": "Acme <login@mail.yourcompany.com>",
    "to": "user@example.com",
    "subject": "Your login code",
    "text": "Your code is 482913. It expires in 10 minutes."
  }'`,
  node: (k) => `const res = await fetch("${API}/emails", {
  method: "POST",
  headers: { "X-API-Key": "${k}", "Content-Type": "application/json", "Idempotency-Key": "otp-4821" },
  body: JSON.stringify({
    from: "Acme <login@mail.yourcompany.com>",
    to: "user@example.com",
    subject: "Your login code",
    text: "Your code is 482913. It expires in 10 minutes.",
  }),
});
console.log(await res.json());`,
  python: (k) => `import requests
r = requests.post("${API}/emails",
    headers={"X-API-Key": "${k}", "Idempotency-Key": "otp-4821"},
    json={"from": "Acme <login@mail.yourcompany.com>", "to": "user@example.com",
          "subject": "Your login code", "text": "Your code is 482913."})
print(r.json())`,
};

const ENDPOINTS = [
  ['POST', '/emails', 'emails:send', 'Send one email. Transactional priority: jumps ahead of bulk queues. Supports Idempotency-Key.'],
  ['GET', '/emails/{id}', 'emails:read', 'Status of a message.'],
  ['GET', '/emails/{id}/events', 'emails:read', 'Delivery timeline: sent, delivered, bounced, opened, clicked.'],
];

export default function DevelopersPage() {
  const [lang, setLang] = useState('curl');
  const [key, setKey] = useState('nx_live_your_key');
  return (
    <div className="space-y-6 max-w-5xl mx-auto pb-12">
      <RevealAnimation delay={0.05} instant>
        <div className="border-b border-stroke-1/10 pb-6">
          <h2 className="font-instrument-serif text-3xl text-white font-normal">Developers: Email API</h2>
          <p className="font-inter-tight text-tagline-3 text-white/60 mt-0.5">
            Send OTPs, password resets and receipts from your own verified domain. Create a key with the <code>emails:send</code> scope in{' '}
            <Link href="/settings/api" className="text-opai-purple underline">Settings → API</Link>, and verify a domain under <Link href="/domains" className="text-opai-purple underline">Sending Domains</Link>.
          </p>
        </div>
      </RevealAnimation>

      <RevealAnimation delay={0.08}>
        <div className="p-6 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-3 font-ibm-plex-mono text-tagline-4">
          <div className="flex flex-wrap items-center gap-2">
            {Object.keys(SNIPPETS).map((l) => (
              <button key={l} onClick={() => setLang(l)} className={`px-3 py-1.5 rounded-lg font-bold ${lang === l ? 'bg-opai-purple text-white' : 'bg-background-6 text-white/60'}`}>{l}</button>
            ))}
            <input value={key} onChange={(e) => setKey(e.target.value)} className="ml-auto px-2 py-1.5 rounded-lg bg-background-6 border border-stroke-1/15 text-white w-60" aria-label="API key placeholder" />
          </div>
          <pre className="p-4 rounded-xl bg-background-6 text-white/80 overflow-x-auto">{SNIPPETS[lang](key)}</pre>
          <button onClick={() => navigator.clipboard.writeText(SNIPPETS[lang](key))} className="px-3 py-1.5 rounded-lg bg-opai-cyan/20 text-opai-cyan border border-opai-cyan/30 font-bold">Copy</button>
        </div>
      </RevealAnimation>

      <RevealAnimation delay={0.1}>
        <div className="p-6 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-3 font-ibm-plex-mono text-tagline-4">
          <h3 className="font-inter-tight text-tagline-2 font-bold text-white">Endpoints</h3>
          {ENDPOINTS.map(([m, p, s, d]) => (
            <div key={p + m} className="p-3 rounded-lg bg-background-6 space-y-1">
              <div><span className="text-opai-green font-bold">{m}</span> <span className="text-white">{p}</span> <span className="text-white/40">scope {s}</span></div>
              <div className="text-white/60">{d}</div>
            </div>
          ))}
          <p className="text-white/50">Webhook events (configure under Settings → Webhooks): email.sent, email.delivered, email.bounced, email.complained, email.failed, email.opened, email.clicked.</p>
        </div>
      </RevealAnimation>
    </div>
  );
}
