'use client';

import Link from 'next/link';
import { useState } from 'react';
import RevealAnimation from '@/src/components/animation/reveal-animation';

const API = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1';

const SNIPPETS: Record<string, (k: string) => string> = {
  send: (k) => `curl -X POST ${API}/emails \\
  -H "X-API-Key: ${k}" \\
  -H "Content-Type: application/json" \\
  -H "Idempotency-Key: order-4821" \\
  -d '{
    "from": "Acme <login@mail.yourcompany.com>",
    "to": ["user@example.com"],
    "cc": ["audit@yourcompany.com"],
    "subject": "Welcome {{first_name}}",
    "html": "<p>Hello <b>{{first_name}}</b>, your receipt is attached.</p>",
    "variables": { "first_name": "Alex" },
    "tags": [{ "name": "category", "value": "onboarding" }],
    "headers": { "X-Entity-Ref-ID": "order-4821" },
    "attachments": [{
      "filename": "receipt.txt",
      "content": "UmVjZWlwdCAjNDgyMQ==",
      "content_type": "text/plain"
    }],
    "track_opens": true,
    "track_clicks": true
  }'`,
  batch: (k) => `curl -X POST ${API}/emails/batch \\
  -H "X-API-Key: ${k}" \\
  -H "Content-Type: application/json" \\
  -d '[
    { "from": "Acme <noreply@mail.yourcompany.com>", "to": "a@example.com", "subject": "Hi A", "text": "Hello!" },
    { "from": "Acme <noreply@mail.yourcompany.com>", "to": "b@example.com", "subject": "Hi B", "text": "Hello!" }
  ]'`,
  schedule: (k) => `# Schedule for future delivery
curl -X POST ${API}/emails \\
  -H "X-API-Key: ${k}" \\
  -H "Content-Type: application/json" \\
  -d '{
    "from": "Acme <noreply@mail.yourcompany.com>",
    "to": "user@example.com",
    "subject": "Tomorrow reminder",
    "text": "Don'\''t forget our call!",
    "scheduled_at": "2027-01-15T10:00:00Z"
  }'

# Reschedule or cancel before it sends
curl -X PATCH ${API}/emails/<EMAIL_ID> -H "X-API-Key: ${k}" -H "Content-Type: application/json" -d '{"scheduled_at": "2027-01-16T10:00:00Z"}'
curl -X POST ${API}/emails/<EMAIL_ID>/cancel -H "X-API-Key: ${k}"`,
  audiences: (k) => `# Create an audience & add contacts
curl -X POST ${API}/audiences \\
  -H "X-API-Key: ${k}" \\
  -H "Content-Type: application/json" \\
  -d '{ "name": "Newsletter" }'

curl -X POST ${API}/audiences/<AUDIENCE_ID>/contacts \\
  -H "X-API-Key: ${k}" \\
  -H "Content-Type: application/json" \\
  -d '{ "email": "alice@example.com", "first_name": "Alice" }'`,
  broadcast: (k) => `# Create & send a broadcast to an audience
curl -X POST ${API}/broadcasts \\
  -H "X-API-Key: ${k}" \\
  -H "Content-Type: application/json" \\
  -d '{
    "audience_id": "<AUDIENCE_ID>",
    "name": "Product Launch",
    "from": "Acme <news@mail.yourcompany.com>",
    "subject": "Introducing v2.0, {{first_name}}",
    "html": "<p>Hi {{first_name}}, we just launched!</p>"
  }'

curl -X POST ${API}/broadcasts/<BROADCAST_ID>/send -H "X-API-Key: ${k}"`,
  node: (k) => `const res = await fetch("${API}/emails", {
  method: "POST",
  headers: { "X-API-Key": "${k}", "Content-Type": "application/json", "Idempotency-Key": "otp-4821" },
  body: JSON.stringify({
    from: "Acme <login@mail.yourcompany.com>",
    to: "user@example.com",
    subject: "Your login code",
    text: "Your code is 482913. It expires in 10 minutes.",
    tags: [{ name: "type", value: "otp" }],
  }),
});
console.log(await res.json());`,
  python: (k) => `import requests
r = requests.post("${API}/emails",
    headers={"X-API-Key": "${k}", "Idempotency-Key": "otp-4821"},
    json={
        "from": "Acme <login@mail.yourcompany.com>",
        "to": "user@example.com",
        "subject": "Your login code",
        "text": "Your code is 482913.",
        "tags": [{"name": "type", "value": "otp"}],
    })
print(r.json())`,
};

const ENDPOINTS = [
  ['POST', '/emails', 'emails:send', 'Send transactional email with cc, bcc, reply_to, headers, tags, attachments, template_id, scheduled_at & Idempotency-Key.'],
  ['POST', '/emails/batch', 'emails:send', 'Send up to 100 emails in a single API call with per-item idempotency.'],
  ['GET', '/emails', 'emails:read', 'List workspace emails with status, category, tag & pagination filters.'],
  ['GET', '/emails/{id}', 'emails:read', 'Retrieve email status, recipients, tags, scheduled_at, opens & clicks.'],
  ['PATCH', '/emails/{id}', 'emails:send', 'Reschedule a queued/scheduled email before dispatch.'],
  ['POST', '/emails/{id}/cancel', 'emails:send', 'Cancel a queued or scheduled email before it sends.'],
  ['POST', '/emails/{id}/resend', 'emails:send', 'Re-queue a fresh copy of a sent, failed, bounced, or cancelled email.'],
  ['GET', '/emails/{id}/events', 'emails:read', 'Delivery timeline: sent, delivered, bounced, complained, opened, clicked.'],
  ['POST/GET/DELETE', '/audiences', 'audiences:read/write', 'Create, list, inspect & delete contact audiences.'],
  ['POST/GET/PATCH/DELETE', '/audiences/{id}/contacts', 'audiences:read/write', 'Upsert, bulk import (/contacts/bulk), update, unsubscribe & delete contacts.'],
  ['POST/GET/PATCH/DELETE', '/broadcasts', 'broadcasts:read/write', 'Create, schedule, send (/send), cancel (/cancel) & inspect live broadcast stats.'],
  ['GET/POST', '/webhooks/{id}/deliveries & /replay', 'JWT', 'Inspect outgoing webhook delivery logs & replay failed events.'],
  ['POST', '/domains/{id}/rotate-dkim', 'JWT', 'Rotate 2048-bit RSA DKIM signing keypair for a sender domain.'],
  ['GET/POST', '/pipelines/status & /pipelines/run', 'JWT', 'Inspect telemetry across all 7 engine pipelines and trigger manual ticks.'],
];

export default function DevelopersPage() {
  const [tab, setTab] = useState('send');
  const [key, setKey] = useState('nx_live_your_key');
  const [copied, setCopied] = useState(false);

  const copyCode = () => {
    navigator.clipboard.writeText(SNIPPETS[tab](key));
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  return (
    <div className="space-y-6 max-w-5xl mx-auto pb-12">
      <RevealAnimation delay={0.05} instant>
        <div className="border-b border-stroke-1/10 pb-6">
          <h2 className="font-instrument-serif text-3xl text-white font-normal">Developers: Resend-Compatible Email API</h2>
          <p className="font-inter-tight text-tagline-3 text-white/60 mt-0.5">
            Transactional emails, batch sending, attachments, scheduling, audiences, broadcasts, and webhooks. Create scoped API keys in{' '}
            <Link href="/settings/api" className="text-opai-purple underline">Settings → API Keys</Link>, verify sender domains in{' '}
            <Link href="/domains" className="text-opai-purple underline">Sending Domains</Link>, or inspect queues in{' '}
            <Link href="/pipelines" className="text-opai-purple underline">Engine Pipelines</Link>.
          </p>
        </div>
      </RevealAnimation>

      <RevealAnimation delay={0.08}>
        <div className="p-6 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-3 font-ibm-plex-mono text-tagline-4">
          <div className="flex flex-wrap items-center gap-2">
            {Object.keys(SNIPPETS).map((l) => (
              <button
                key={l}
                onClick={() => setTab(l)}
                className={`px-3 py-1.5 rounded-lg font-bold cursor-pointer ${tab === l ? 'bg-opai-purple text-white' : 'bg-background-6 text-white/60 hover:text-white'}`}
              >
                {l}
              </button>
            ))}
            <input value={key} onChange={(e) => setKey(e.target.value)} className="ml-auto px-2 py-1.5 rounded-lg bg-background-6 border border-stroke-1/15 text-white w-60" aria-label="API key placeholder" />
          </div>
          <pre className="p-4 rounded-xl bg-background-6 text-white/80 overflow-x-auto">{SNIPPETS[tab](key)}</pre>
          <button onClick={copyCode} className="px-3 py-1.5 rounded-lg bg-opai-cyan/20 text-opai-cyan border border-opai-cyan/30 font-bold cursor-pointer">
            {copied ? 'Copied!' : 'Copy'}
          </button>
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
          <p className="text-white/50">Webhook events (Settings → Webhooks): email.sent, email.delivered, email.bounced, email.complained, email.failed, email.opened, email.clicked.</p>
        </div>
      </RevealAnimation>
    </div>
  );
}
