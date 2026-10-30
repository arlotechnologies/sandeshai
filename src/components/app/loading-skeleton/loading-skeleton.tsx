'use client';

import React from 'react';

export function SkeletonBox({ className = '' }: { className?: string }) {
  return (
    <div
      className={`animate-pulse bg-white/5 rounded-xl border border-white/5 ${className}`}
    />
  );
}

export function StatCardSkeleton() {
  return (
    <div className="p-5 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-3 animate-pulse">
      <div className="flex justify-between items-center">
        <div className="size-8 rounded-lg bg-white/10" />
        <div className="w-12 h-4 rounded bg-white/5" />
      </div>
      <div className="w-24 h-7 rounded bg-white/10" />
      <div className="w-32 h-3.5 rounded bg-white/5" />
    </div>
  );
}

export function ListSkeleton({ count = 4 }: { count?: number }) {
  return (
    <div className="space-y-3">
      {Array.from({ length: count }).map((_, idx) => (
        <div
          key={idx}
          className="p-4 rounded-xl bg-background-5 border border-stroke-1/10 animate-pulse flex items-center justify-between gap-4"
        >
          <div className="flex items-center gap-3">
            <div className="size-10 rounded-full bg-white/10" />
            <div className="space-y-1.5">
              <div className="w-32 h-4 rounded bg-white/10" />
              <div className="w-48 h-3 rounded bg-white/5" />
            </div>
          </div>
          <div className="w-16 h-6 rounded-lg bg-white/5" />
        </div>
      ))}
    </div>
  );
}

export function CardSkeleton({ className = '' }: { className?: string }) {
  return (
    <div className={`p-6 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-4 animate-pulse ${className}`}>
      <div className="flex items-center gap-4">
        <div className="size-14 rounded-2xl bg-white/10" />
        <div className="space-y-2 flex-1">
          <div className="w-48 h-5 rounded bg-white/10" />
          <div className="w-32 h-3.5 rounded bg-white/5" />
        </div>
      </div>
      <div className="space-y-2 pt-2">
        <div className="w-full h-3 rounded bg-white/5" />
        <div className="w-4/5 h-3 rounded bg-white/5" />
      </div>
    </div>
  );
}
