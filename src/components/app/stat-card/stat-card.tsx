'use client';

import { useTheme } from '@/src/context/ThemeContext';
import { cn } from '@/src/utils/cn';
import React from 'react';

export interface StatCardProps {
  title: string;
  value: string | number;
  icon: React.ReactNode | string;
  trend?: {
    value: number;
    isPositive: boolean;
  };
  subtitle?: string;
  accentColor?: 'purple' | 'cyan' | 'green' | 'lemon' | 'red' | 'orange' | 'blue';
  className?: string;
}

const ACCENT_STYLES: Record<string, { bg: string; border: string; glow: string }> = {
  purple: {
    bg: 'bg-indigo-50 dark:bg-opai-purple/10 text-indigo-600 dark:text-opai-purple',
    border: 'border-slate-200/90 dark:border-opai-purple/20',
    glow: 'shadow-xs dark:shadow-[0_0_30px_rgba(141,89,255,0.08)]',
  },
  cyan: {
    bg: 'bg-sky-50 dark:bg-opai-cyan/10 text-sky-600 dark:text-opai-cyan',
    border: 'border-slate-200/90 dark:border-opai-cyan/20',
    glow: 'shadow-xs dark:shadow-[0_0_30px_rgba(93,220,246,0.08)]',
  },
  green: {
    bg: 'bg-emerald-50 dark:bg-opai-green/10 text-emerald-600 dark:text-opai-green',
    border: 'border-slate-200/90 dark:border-opai-green/20',
    glow: 'shadow-xs dark:shadow-[0_0_30px_rgba(9,246,71,0.08)]',
  },
  lemon: {
    bg: 'bg-purple-50 dark:bg-opai-lemon/10 text-purple-600 dark:text-opai-lemon',
    border: 'border-slate-200/90 dark:border-opai-lemon/20',
    glow: 'shadow-xs dark:shadow-[0_0_30px_rgba(208,255,0,0.08)]',
  },
  red: {
    bg: 'bg-rose-50 dark:bg-opai-red/10 text-rose-600 dark:text-opai-red',
    border: 'border-slate-200/90 dark:border-opai-red/20',
    glow: 'shadow-xs dark:shadow-[0_0_30px_rgba(255,107,81,0.08)]',
  },
  orange: {
    bg: 'bg-amber-50 dark:bg-opai-orange/10 text-amber-600 dark:text-opai-orange',
    border: 'border-slate-200/90 dark:border-opai-orange/20',
    glow: 'shadow-xs dark:shadow-[0_0_30px_rgba(255,115,0,0.08)]',
  },
  blue: {
    bg: 'bg-blue-50 dark:bg-opai-blue/10 text-blue-600 dark:text-opai-blue',
    border: 'border-slate-200/90 dark:border-opai-blue/20',
    glow: 'shadow-xs dark:shadow-[0_0_30px_rgba(34,126,255,0.08)]',
  },
};

export default function StatCard({
  title,
  value,
  icon,
  trend,
  subtitle,
  accentColor = 'purple',
  className,
}: StatCardProps) {
  const { theme } = useTheme();
  const isLight = theme === 'light';
  const accent = ACCENT_STYLES[accentColor] || ACCENT_STYLES.purple;

  const renderIcon = () => {
    if (typeof icon === 'string' && (icon.startsWith('http://') || icon.startsWith('https://') || icon.startsWith('/'))) {
      return <img src={icon} alt={title} className="size-6 object-contain" />;
    }
    return icon;
  };

  return (
    <div
      className={cn(
        'group relative rounded-2xl border p-5 transition-all duration-300',
        isLight
          ? 'bg-white hover:bg-slate-50/80 border-slate-200/90 text-slate-900 shadow-xs'
          : 'bg-background-5 hover:bg-background-4 border-white/10 text-white shadow-xl',
        accent.border,
        accent.glow,
        className
      )}
    >
      {/* Icon + Title Row */}
      <div className="flex items-center justify-between mb-3">
        <span className={`font-inter-tight text-tagline-3 font-medium ${isLight ? 'text-slate-600' : 'text-white/70'}`}>
          {title}
        </span>
        <span
          className={cn(
            'flex size-9 items-center justify-center rounded-xl text-lg transition-transform duration-300 group-hover:scale-110',
            accent.bg
          )}
        >
          {renderIcon()}
        </span>
      </div>

      {/* Value */}
      <div className="flex items-end gap-3">
        <span className={`font-instrument-serif text-3.5xl font-normal leading-none ${isLight ? 'text-slate-900' : 'text-white'}`}>
          {value}
        </span>

        {/* Trend Badge */}
        {trend && (
          <span
            className={cn(
              'flex items-center gap-0.5 rounded-lg px-2 py-0.5 font-ibm-plex-mono text-[11px] font-medium mb-0.5',
              trend.isPositive
                ? isLight
                  ? 'bg-emerald-100 text-emerald-800 border border-emerald-200'
                  : 'bg-opai-green/10 text-opai-green border border-opai-green/20'
                : isLight
                ? 'bg-rose-100 text-rose-800 border border-rose-200'
                : 'bg-opai-red/10 text-opai-red border border-opai-red/20'
            )}
          >
            {trend.isPositive ? '↑' : '↓'} {Math.abs(trend.value)}%
          </span>
        )}
      </div>

      {/* Subtitle */}
      {subtitle && (
        <span className={`font-ibm-plex-mono text-[11px] mt-2.5 block ${isLight ? 'text-slate-400' : 'text-white/40'}`}>
          {subtitle}
        </span>
      )}
    </div>
  );
}
