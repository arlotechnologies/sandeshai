'use client';

import { useEffect, useMemo, useRef, useState } from 'react';
import { useRouter } from 'next/navigation';
import { useTheme } from '@/src/context/ThemeContext';
import {
  BarChartIcon,
  BotIcon,
  BriefcaseIcon,
  BuildingIcon,
  FileTextIcon,
  FlaskIcon,
  InboxIcon,
  LayersIcon,
  MoonIcon,
  PlugIcon,
  PlusIcon,
  SearchIcon,
  SendIcon,
  SettingsIcon,
  SparklesIcon,
  SunIcon,
  TrendingUpIcon,
  UsersIcon,
} from '@/src/components/shared/icons/untitled-icons';

interface CommandItem {
  id: string;
  label: string;
  section: 'Navigation' | 'Quick Actions';
  keywords: string;
  shortcut?: string;
  icon: React.ComponentType<{ className?: string }>;
  action: () => void;
}

export default function CommandPalette() {
  const router = useRouter();
  const { theme, toggleTheme } = useTheme();
  const isLight = theme === 'light';

  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState('');
  const [activeIndex, setActiveIndex] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);

  const items: CommandItem[] = useMemo(
    () => [
      { id: 'nav-dashboard', label: 'Command Center', section: 'Navigation', keywords: 'dashboard home overview', icon: BarChartIcon, action: () => router.push('/dashboard') },
      { id: 'nav-copilot', label: 'Sandesh AI Copilot', section: 'Navigation', keywords: 'ai assistant chat copilot', icon: BotIcon, action: () => router.push('/copilot') },
      { id: 'nav-leads', label: 'Prospect Directory (Leads)', section: 'Navigation', keywords: 'leads prospects contacts crm', icon: UsersIcon, action: () => router.push('/leads') },
      { id: 'nav-campaigns', label: 'Outreach Campaigns', section: 'Navigation', keywords: 'campaigns outreach email', icon: SendIcon, action: () => router.push('/campaigns') },
      { id: 'nav-inbox', label: 'Unified Inbox', section: 'Navigation', keywords: 'inbox replies messages mail', icon: InboxIcon, action: () => router.push('/inbox') },
      { id: 'nav-sequences', label: 'Sequences', section: 'Navigation', keywords: 'sequences steps cadence', icon: LayersIcon, action: () => router.push('/sequences') },
      { id: 'nav-crm', label: 'CRM Deal Pipeline', section: 'Navigation', keywords: 'crm deals kanban pipeline revenue', icon: BriefcaseIcon, action: () => router.push('/crm') },
      { id: 'nav-companies', label: 'Target Accounts (Companies)', section: 'Navigation', keywords: 'companies accounts organizations', icon: BuildingIcon, action: () => router.push('/companies') },
      { id: 'nav-icp', label: 'AI & ICP Builder', section: 'Navigation', keywords: 'icp persona ai scoring', icon: SparklesIcon, action: () => router.push('/ai/icp') },
      { id: 'nav-experiments', label: 'A/B Experiments', section: 'Navigation', keywords: 'ab testing experiments variants', icon: FlaskIcon, action: () => router.push('/experiments') },
      { id: 'nav-templates', label: 'Email Templates', section: 'Navigation', keywords: 'templates copy email', icon: FileTextIcon, action: () => router.push('/templates') },
      { id: 'nav-analytics', label: 'Analytics & Reporting', section: 'Navigation', keywords: 'analytics metrics stats', icon: TrendingUpIcon, action: () => router.push('/analytics') },
      { id: 'nav-automations', label: 'Automations & n8n', section: 'Navigation', keywords: 'automations workflows webhooks n8n', icon: PlugIcon, action: () => router.push('/automations') },
      { id: 'nav-insights', label: 'AI Insights', section: 'Navigation', keywords: 'ai insights scores intent', icon: SparklesIcon, action: () => router.push('/ai/insights') },
      { id: 'nav-domains', label: 'Sending Domains', section: 'Navigation', keywords: 'domains dns dkim spf dmarc warmup', icon: PlugIcon, action: () => router.push('/domains') },
      { id: 'nav-email-logs', label: 'Email Logs', section: 'Navigation', keywords: 'logs delivery bounces opens clicks', icon: InboxIcon, action: () => router.push('/email-logs') },
      { id: 'nav-agent', label: 'AI Reply Agent', section: 'Navigation', keywords: 'agent autonomous reply policy', icon: BotIcon, action: () => router.push('/agent') },
      { id: 'nav-developers', label: 'Developers & API', section: 'Navigation', keywords: 'api keys docs webhooks transactional', icon: FileTextIcon, action: () => router.push('/developers') },
      { id: 'nav-onboarding', label: 'Onboarding Setup', section: 'Navigation', keywords: 'onboarding setup wizard', icon: SettingsIcon, action: () => router.push('/onboarding') },
      { id: 'nav-settings', label: 'Workspace Settings', section: 'Navigation', keywords: 'settings billing members api', icon: SettingsIcon, action: () => router.push('/settings') },
      { id: 'act-new-campaign', label: 'Create New Campaign', section: 'Quick Actions', keywords: 'new campaign create outreach', shortcut: 'C', icon: PlusIcon, action: () => router.push('/campaigns/new') },
      { id: 'act-import-leads', label: 'Import Leads from CSV', section: 'Quick Actions', keywords: 'import csv upload leads', shortcut: 'I', icon: PlusIcon, action: () => router.push('/leads/import') },
      { id: 'act-new-automation', label: 'Build New Automation', section: 'Quick Actions', keywords: 'new automation workflow', icon: PlugIcon, action: () => router.push('/automations/new') },
      {
        id: 'act-toggle-theme',
        label: `Switch to ${isLight ? 'Dark Obsidian' : 'Bright Light'} Theme`,
        section: 'Quick Actions',
        keywords: 'theme dark light appearance mode',
        shortcut: 'T',
        icon: isLight ? MoonIcon : SunIcon,
        action: () => toggleTheme(),
      },
    ],
    [router, isLight, toggleTheme]
  );

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return items;
    return items.filter(
      (item) =>
        item.label.toLowerCase().includes(q) ||
        item.keywords.toLowerCase().includes(q) ||
        item.section.toLowerCase().includes(q)
    );
  }, [items, query]);

  useEffect(() => {
    setActiveIndex(0);
  }, [query, open]);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        setOpen((prev) => !prev);
      } else if (e.key === 'Escape' && open) {
        setOpen(false);
      }
    };
    const onCustomOpen = () => setOpen(true);

    window.addEventListener('keydown', onKeyDown);
    window.addEventListener('open-command-palette', onCustomOpen);
    return () => {
      window.removeEventListener('keydown', onKeyDown);
      window.removeEventListener('open-command-palette', onCustomOpen);
    };
  }, [open]);

  useEffect(() => {
    if (open) {
      setQuery('');
      const timer = setTimeout(() => inputRef.current?.focus(), 10);
      return () => clearTimeout(timer);
    }
  }, [open]);

  if (!open) return null;

  const runItem = (item: CommandItem) => {
    setOpen(false);
    item.action();
  };

  const handleInputKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'ArrowDown') {
      e.preventDefault();
      setActiveIndex((prev) => (filtered.length > 0 ? (prev + 1) % filtered.length : 0));
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      setActiveIndex((prev) => (filtered.length > 0 ? (prev - 1 + filtered.length) % filtered.length : 0));
    } else if (e.key === 'Enter' && filtered[activeIndex]) {
      e.preventDefault();
      runItem(filtered[activeIndex]);
    }
  };

  return (
    <div
      className="fixed inset-0 z-[90] flex items-start justify-center pt-[14vh] px-4 bg-black/60 backdrop-blur-sm"
      onClick={() => setOpen(false)}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Command Palette"
        onClick={(e) => e.stopPropagation()}
        className={`w-full max-w-xl rounded-2xl border shadow-2xl overflow-hidden transition-all ${
          isLight
            ? 'bg-white border-slate-200 text-slate-900'
            : 'bg-[#10141f] border-white/15 text-white'
        }`}
      >
        <div
          className={`flex items-center gap-3 px-4 py-3.5 border-b ${
            isLight ? 'border-slate-200' : 'border-white/10'
          }`}
        >
          <SearchIcon className={`size-4.5 shrink-0 ${isLight ? 'text-indigo-600' : 'text-opai-purple'}`} />
          <input
            ref={inputRef}
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={handleInputKeyDown}
            placeholder="Jump to page or run an action…"
            className={`w-full bg-transparent font-inter-tight text-tagline-2 focus:outline-none ${
              isLight ? 'text-slate-900 placeholder:text-slate-400' : 'text-white placeholder:text-white/40'
            }`}
          />
          <kbd
            className={`font-ibm-plex-mono text-[10px] px-1.5 py-0.5 rounded font-semibold ${
              isLight ? 'bg-slate-100 text-slate-500' : 'bg-white/10 text-white/50'
            }`}
          >
            ESC
          </kbd>
        </div>

        <div className="max-h-80 overflow-y-auto p-2 space-y-1">
          {filtered.length === 0 ? (
            <div className={`py-10 text-center font-inter-tight text-tagline-3 ${isLight ? 'text-slate-500' : 'text-white/50'}`}>
              No matching commands for &ldquo;{query}&rdquo;
            </div>
          ) : (
            filtered.map((item, idx) => {
              const Icon = item.icon;
              const active = idx === activeIndex;
              return (
                <button
                  key={item.id}
                  type="button"
                  onMouseEnter={() => setActiveIndex(idx)}
                  onClick={() => runItem(item)}
                  className={`w-full flex items-center justify-between gap-3 px-3 py-2.5 rounded-xl text-left transition-colors cursor-pointer ${
                    active
                      ? isLight
                        ? 'bg-indigo-50 text-indigo-700'
                        : 'bg-white/10 text-white'
                      : isLight
                      ? 'text-slate-700 hover:bg-slate-50'
                      : 'text-white/75 hover:bg-white/5'
                  }`}
                >
                  <div className="flex items-center gap-3 min-w-0">
                    <Icon
                      className={`size-4 shrink-0 ${
                        active
                          ? isLight
                            ? 'text-indigo-600'
                            : 'text-opai-green'
                          : isLight
                          ? 'text-slate-400'
                          : 'text-white/45'
                      }`}
                    />
                    <span className="font-inter-tight text-tagline-3 font-medium truncate">{item.label}</span>
                  </div>
                  <span
                    className={`font-ibm-plex-mono text-[10px] px-1.5 py-0.5 rounded shrink-0 ${
                      isLight ? 'bg-slate-100 text-slate-500' : 'bg-white/5 text-white/40'
                    }`}
                  >
                    {item.section}
                  </span>
                </button>
              );
            })
          )}
        </div>

        <div
          className={`flex items-center justify-between px-4 py-2.5 border-t font-ibm-plex-mono text-[10px] ${
            isLight ? 'border-slate-200 bg-slate-50 text-slate-500' : 'border-white/10 bg-white/[0.02] text-white/40'
          }`}
        >
          <span>↑↓ Navigate · ↵ Select</span>
          <span>⌘K / Ctrl+K to toggle</span>
        </div>
      </div>
    </div>
  );
}
