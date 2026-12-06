'use client';

import { useState } from 'react';
import RevealAnimation from '@/src/components/animation/reveal-animation';
import {
  confirmCopilotAction,
  sendCopilotMessage,
  type CopilotPendingAction,
  type CopilotToolCall,
} from '@/src/lib/api/copilot';
import { resolveActiveWorkspaceId } from '@/src/lib/auth-helpers';
import {
  BotIcon,
  SparklesIcon,
  SendIcon,
  UserIcon,
} from '@/src/components/shared/icons/untitled-icons';

interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  toolCalls?: CopilotToolCall[];
  pending?: Array<CopilotPendingAction & { state: 'idle' | 'working' | 'applied' | 'dismissed' | 'failed'; error?: string }>;
  time: string;
}

const INITIAL_MESSAGES: ChatMessage[] = [
  {
    id: '1',
    role: 'assistant',
    content:
      'Welcome to Sandesh AI Copilot! I am connected directly to your workspace database and Groq AI engine. Ask me about your inbound meeting requests, important emails, top prospects by fit score, or campaign reply rates.',
    time: 'Just now',
  },
];

const PRESET_PROMPTS = [
  'Show today’s important emails & meeting requests',
  'Who are my top prospects by AI fit score?',
  'Summarize performance for active campaigns',
  'What is our total pipeline value and open deals?',
];

export default function CopilotPage() {
  const [messages, setMessages] = useState<ChatMessage[]>(INITIAL_MESSAGES);
  const [inputPrompt, setInputPrompt] = useState('');
  const [loading, setLoading] = useState(false);
  const [sessionId, setSessionId] = useState<string | undefined>(undefined);

  const handleSend = async (promptToSend?: string) => {
    const query = (promptToSend || inputPrompt).trim();
    if (!query || loading) return;

    const userMsg: ChatMessage = {
      id: Date.now().toString(),
      role: 'user',
      content: query,
      time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    };

    setMessages((prev) => [...prev, userMsg]);
    if (!promptToSend) setInputPrompt('');
    setLoading(true);

    try {
      // Send query to backend AI Copilot grounded in real workspace data
      const workspaceId = await resolveActiveWorkspaceId();
      const res = await sendCopilotMessage({
        workspace_id: workspaceId,
        prompt: query,
        session_id: sessionId,
      });

      if (res.session_id) {
        setSessionId(res.session_id);
      }

      const asstMsg: ChatMessage = {
        id: (Date.now() + 1).toString(),
        role: 'assistant',
        content: res.response?.content || 'No response generated.',
        toolCalls: res.response?.tool_calls ?? [],
        pending: (res.response?.pending_actions ?? []).map((a) => ({ ...a, state: 'idle' as const })),
        time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      };

      setMessages((prev) => [...prev, asstMsg]);
    } catch (e: any) {
      setMessages((prev) => [
        ...prev,
        {
          id: (Date.now() + 1).toString(),
          role: 'assistant',
          content: `Unable to process query: ${e?.message || 'Please check backend connection.'}`,
          time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  const setActionState = (msgId: string, token: string, state: 'idle' | 'working' | 'applied' | 'dismissed' | 'failed', error?: string) =>
    setMessages((prev) =>
      prev.map((m) =>
        m.id === msgId ? { ...m, pending: m.pending?.map((a) => (a.token === token ? { ...a, state, error } : a)) } : m
      )
    );

  const handleConfirm = async (msgId: string, token: string) => {
    setActionState(msgId, token, 'working');
    try {
      const workspaceId = await resolveActiveWorkspaceId();
      await confirmCopilotAction(workspaceId, token);
      setActionState(msgId, token, 'applied');
    } catch (e: any) {
      setActionState(msgId, token, 'failed', e?.message || 'Could not apply this action.');
    }
  };

  return (
    <div className="space-y-6 max-w-full mx-auto pb-12">
      {/* Page Header */}
      <RevealAnimation delay={0.02} instant>
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 max-w-7xl">
          <div>
            <div className="flex items-center gap-2">
              <h1 className="font-instrument-serif text-3.5xl text-white font-normal">
                Sandesh AI Copilot
              </h1>
              <span className="font-ibm-plex-mono text-[10px] bg-opai-purple/20 text-opai-purple px-2 py-0.5 rounded border border-opai-purple/30 font-medium uppercase">
                Grounded in Real Workspace Data
              </span>
            </div>
            <p className="font-inter-tight text-tagline-3 text-white/60 mt-0.5">
              Query your live database of prospects, synchronized mailbox conversations, and sequence analytics.
            </p>
          </div>
        </div>
      </RevealAnimation>

      {/* Main Chat Container */}
      <RevealAnimation delay={0.05} instant>
        <div
          className="flex flex-col rounded-3xl border border-stroke-1/10 bg-background-5 overflow-hidden shadow-2xl max-w-7xl"
          style={{ height: 'calc(100vh - 220px)', minHeight: '560px' }}
        >
          {/* Preset Prompts Bar */}
          <div className="p-3 border-b border-stroke-1/10 flex items-center gap-2 overflow-x-auto no-scrollbar bg-white/[0.01]">
            <span className="font-ibm-plex-mono text-[10px] text-white/40 uppercase tracking-wider shrink-0 pl-1">
              Suggested:
            </span>
            {PRESET_PROMPTS.map((p, idx) => (
              <button
                key={idx}
                type="button"
                onClick={() => handleSend(p)}
                disabled={loading}
                className="px-3 py-1 rounded-xl bg-white/[0.03] border border-white/10 text-white/70 hover:text-white hover:bg-white/[0.08] font-inter-tight text-[12px] whitespace-nowrap transition-all cursor-pointer shrink-0 disabled:opacity-50"
              >
                {p}
              </button>
            ))}
          </div>

          {/* Messages Area */}
          <div className="flex-1 overflow-y-auto p-6 space-y-6">
            {messages.map((m) => (
              <div
                key={m.id}
                className={`flex gap-4 ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}
              >
                {m.role === 'assistant' && (
                  <div className="size-9 rounded-2xl bg-opai-purple/20 border border-opai-purple/30 flex items-center justify-center text-opai-purple shrink-0 mt-0.5">
                    <BotIcon className="size-4.5" />
                  </div>
                )}

                <div
                  className={`max-w-2xl p-4 sm:p-5 rounded-2xl space-y-2 ${
                    m.role === 'user'
                      ? 'bg-opai-purple text-white'
                      : 'bg-white/[0.03] border border-white/10 text-white/90'
                  }`}
                >
                  <div className="flex items-center justify-between gap-4 border-b border-white/5 pb-1 text-[11px] font-ibm-plex-mono text-white/40">
                    <span>{m.role === 'user' ? 'You' : 'Sandesh AI Copilot'}</span>
                    <span>{m.time}</span>
                  </div>

                  <div className="font-inter-tight text-tagline-3 leading-relaxed whitespace-pre-wrap">
                    {m.content}
                  </div>

                  {m.toolCalls && m.toolCalls.length > 0 && (
                    <div className="flex flex-wrap gap-1.5 pt-1">
                      {m.toolCalls.map((t, i) => (
                        <span
                          key={i}
                          title={t.summary}
                          className={`font-ibm-plex-mono text-[10px] px-2 py-0.5 rounded border ${
                            t.ok === false
                              ? 'border-red-400/30 bg-red-400/10 text-red-300'
                              : 'border-white/10 bg-white/[0.04] text-white/50'
                          }`}
                        >
                          {t.tool}
                          {t.summary ? ` · ${t.summary}` : ''}
                        </span>
                      ))}
                    </div>
                  )}

                  {m.pending && m.pending.length > 0 && (
                    <div className="space-y-2 pt-2">
                      {m.pending.map((a) => (
                        <div key={a.token} className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-opai-purple/30 bg-opai-purple/10 px-3 py-2">
                          <span className="font-inter-tight text-[13px] text-white/90">{a.label}</span>
                          {a.state === 'applied' ? (
                            <span className="font-ibm-plex-mono text-[11px] text-opai-green">Applied</span>
                          ) : a.state === 'dismissed' ? (
                            <span className="font-ibm-plex-mono text-[11px] text-white/40">Dismissed</span>
                          ) : (
                            <div className="flex items-center gap-2">
                              {a.state === 'failed' && <span className="text-[11px] text-red-300">{a.error}</span>}
                              <button
                                type="button"
                                disabled={a.state === 'working'}
                                onClick={() => handleConfirm(m.id, a.token)}
                                className="px-3 py-1 rounded-lg bg-opai-green text-black text-[12px] font-semibold disabled:opacity-50 cursor-pointer"
                              >
                                {a.state === 'working' ? 'Applying…' : 'Confirm'}
                              </button>
                              <button
                                type="button"
                                disabled={a.state === 'working'}
                                onClick={() => setActionState(m.id, a.token, 'dismissed')}
                                className="px-3 py-1 rounded-lg border border-white/15 text-white/70 text-[12px] cursor-pointer"
                              >
                                Dismiss
                              </button>
                            </div>
                          )}
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                {m.role === 'user' && (
                  <div className="size-9 rounded-2xl bg-white/10 border border-white/20 flex items-center justify-center text-white shrink-0 mt-0.5">
                    <UserIcon className="size-4" />
                  </div>
                )}
              </div>
            ))}

            {loading && (
              <div className="flex items-center gap-3 text-white/50 font-ibm-plex-mono text-[12px] p-2">
                <span className="size-2 rounded-full bg-opai-purple animate-ping" />
                <span>Thinking and checking your workspace data...</span>
              </div>
            )}
          </div>

          {/* Input Bar */}
          <div className="p-4 border-t border-stroke-1/10 bg-background-5">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                handleSend();
              }}
              className="flex items-center gap-3"
            >
              <input
                type="text"
                placeholder="Ask Copilot anything about your live workspace data..."
                value={inputPrompt}
                onChange={(e) => setInputPrompt(e.target.value)}
                disabled={loading}
                className="flex-1 px-4 py-3 rounded-2xl bg-white/[0.03] border border-white/10 text-white placeholder-white/40 font-inter-tight text-tagline-3 focus:outline-none focus:border-opai-purple transition-all"
              />
              <button
                type="submit"
                disabled={loading || !inputPrompt.trim()}
                className="flex items-center gap-2 px-6 py-3 rounded-2xl bg-opai-green text-black font-inter-tight text-tagline-3 font-semibold hover:bg-opai-green/90 transition-all shadow-md active:scale-95 disabled:opacity-50 cursor-pointer"
              >
                <SendIcon className="size-4" />
                <span>Send</span>
              </button>
            </form>
          </div>
        </div>
      </RevealAnimation>
    </div>
  );
}
