'use client';

import React from 'react';
import Link from 'next/link';

export interface EmptyStateAction {
  label: string;
  href?: string;
  onClick?: () => void;
}

export interface EmptyStateProps {
  icon?: React.ReactNode;
  title: string;
  description: string;
  actionText?: string;
  actionHref?: string;
  onAction?: () => void;
  action?: EmptyStateAction;
  className?: string;
}

export default function EmptyState({
  icon,
  title,
  description,
  actionText,
  actionHref,
  onAction,
  action,
  className = '',
}: EmptyStateProps) {
  const finalActionLabel = action?.label || actionText;
  const finalActionHref = action?.href || actionHref;
  const finalOnAction = action?.onClick || onAction;

  return (
    <div
      className={`flex flex-col items-center justify-center p-8 sm:p-12 text-center rounded-2xl border border-dashed border-stroke-1/20 bg-background-5/50 ${className}`}
    >
      {icon && (
        <div className="size-12 rounded-2xl bg-opai-green/10 border border-opai-green/20 flex items-center justify-center text-opai-green mb-4 shadow-sm">
          {icon}
        </div>
      )}
      <h3 className="font-instrument-serif text-2xl text-white font-normal mb-1.5">{title}</h3>
      <p className="font-inter-tight text-tagline-3 text-white/60 max-w-md mb-6 leading-relaxed">
        {description}
      </p>

      {finalActionLabel && finalActionHref && (
        <Link
          href={finalActionHref}
          className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-opai-green text-black font-inter-tight text-tagline-3 font-semibold hover:bg-opai-green/90 transition-all shadow-md active:scale-95"
        >
          {finalActionLabel}
        </Link>
      )}

      {finalActionLabel && !finalActionHref && finalOnAction && (
        <button
          type="button"
          onClick={finalOnAction}
          className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-opai-green text-black font-inter-tight text-tagline-3 font-semibold hover:bg-opai-green/90 transition-all shadow-md active:scale-95 cursor-pointer"
        >
          {finalActionLabel}
        </button>
      )}
    </div>
  );
}
