'use client';

import { cn } from '@/src/utils/cn';
import { useState } from 'react';

// ───────────────── Types ─────────────────

export interface Column<T> {
  key: string;
  label: string;
  sortable?: boolean;
  width?: string;
  render?: (row: T, index: number) => React.ReactNode;
}

export interface DataTableProps<T> {
  columns: Column<T>[];
  data: T[];
  onRowClick?: (row: T) => void;
  selectable?: boolean;
  onSelectionChange?: (rows: T[]) => void;
  emptyMessage?: string;
  emptyIcon?: string;
  className?: string;
  pageSize?: number;
}

// ───────────────── Component ─────────────────

export default function DataTable<T extends Record<string, unknown>>({
  columns,
  data,
  onRowClick,
  selectable = false,
  onSelectionChange,
  emptyMessage = 'No data found',
  emptyIcon = '📭',
  className,
  pageSize = 10,
}: DataTableProps<T>) {
  const [selectedRows, setSelectedRows] = useState<Set<number>>(new Set());
  const [sortKey, setSortKey] = useState<string | null>(null);
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('asc');
  const [currentPage, setCurrentPage] = useState(1);
  const [search, setSearch] = useState('');

  // ── Search filter ──
  const filtered = data.filter((row) => {
    if (!search) return true;
    return Object.values(row).some((val) =>
      String(val).toLowerCase().includes(search.toLowerCase())
    );
  });

  // ── Sort ──
  const sorted = [...filtered].sort((a, b) => {
    if (!sortKey) return 0;
    const aVal = String(a[sortKey] ?? '');
    const bVal = String(b[sortKey] ?? '');
    const cmp = aVal.localeCompare(bVal, undefined, { numeric: true });
    return sortDir === 'asc' ? cmp : -cmp;
  });

  // ── Pagination ──
  const totalPages = Math.max(1, Math.ceil(sorted.length / pageSize));
  const paginated = sorted.slice((currentPage - 1) * pageSize, currentPage * pageSize);

  // ── Handlers ──
  const handleSort = (key: string) => {
    if (sortKey === key) {
      setSortDir((d) => (d === 'asc' ? 'desc' : 'asc'));
    } else {
      setSortKey(key);
      setSortDir('asc');
    }
  };

  const toggleRow = (idx: number) => {
    setSelectedRows((prev) => {
      const next = new Set(prev);
      if (next.has(idx)) next.delete(idx);
      else next.add(idx);
      if (onSelectionChange) {
        const selectedObjects = Array.from(next).map((i) => paginated[i]).filter(Boolean);
        onSelectionChange(selectedObjects);
      }
      return next;
    });
  };

  const toggleAll = () => {
    if (selectedRows.size === paginated.length) {
      setSelectedRows(new Set());
      if (onSelectionChange) onSelectionChange([]);
    } else {
      const allIndexes = new Set(paginated.map((_, i) => i));
      setSelectedRows(allIndexes);
      if (onSelectionChange) onSelectionChange(paginated);
    }
  };

  // ── Empty State ──
  if (data.length === 0 && !search) {
    return (
      <div className="flex flex-col items-center justify-center py-20 text-center">
        <span className="text-5xl mb-4">{emptyIcon}</span>
        <p className="font-inter-tight text-tagline-2 text-white/50">{emptyMessage}</p>
      </div>
    );
  }

  return (
    <div className={cn('space-y-4', className)}>
      {/* Search Bar */}
      <div className="flex items-center gap-3">
        <div className="relative flex-1 max-w-sm">
          <span className="absolute left-3 top-1/2 -translate-y-1/2 text-white/40 text-sm">🔍</span>
          <input
            type="text"
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setCurrentPage(1);
            }}
            placeholder="Filter records…"
            className="w-full bg-background-5 border border-stroke-1/10 rounded-xl pl-9 pr-4 py-2.5 font-inter-tight text-tagline-3 text-white placeholder:text-white/40 focus:outline-none focus:border-opai-purple/40 transition-colors"
          />
        </div>
        {selectable && selectedRows.size > 0 && (
          <span className="font-ibm-plex-mono text-tagline-4 text-opai-purple bg-opai-purple/10 px-3 py-1.5 rounded-lg">
            {selectedRows.size} selected
          </span>
        )}
      </div>

      {/* Table */}
      <div className="overflow-x-auto rounded-xl border border-stroke-1/10 bg-background-5">
        <table className="w-full text-left">
          {/* Head */}
          <thead>
            <tr className="border-b border-stroke-1/10">
              {selectable && (
                <th className="w-12 px-4 py-3">
                  <input
                    type="checkbox"
                    checked={selectedRows.size === paginated.length && paginated.length > 0}
                    onChange={toggleAll}
                    className="size-4 rounded border-stroke-1/20 bg-background-3 accent-opai-purple cursor-pointer"
                  />
                </th>
              )}
              {columns.map((col) => (
                <th
                  key={col.key}
                  className={cn(
                    'px-4 py-3 font-ibm-plex-mono text-[11px] uppercase tracking-wider text-white/40 font-medium',
                    col.sortable && 'cursor-pointer select-none hover:text-white/60 transition-colors'
                  )}
                  style={col.width ? { width: col.width } : undefined}
                  onClick={() => col.sortable && handleSort(col.key)}
                >
                  <div className="flex items-center gap-1">
                    {col.label}
                    {col.sortable && sortKey === col.key && (
                      <span className="text-opai-purple text-xs">
                        {sortDir === 'asc' ? '↑' : '↓'}
                      </span>
                    )}
                  </div>
                </th>
              ))}
            </tr>
          </thead>

          {/* Body */}
          <tbody>
            {paginated.length === 0 ? (
              <tr>
                <td
                  colSpan={columns.length + (selectable ? 1 : 0)}
                  className="px-4 py-12 text-center font-inter-tight text-tagline-3 text-white/40"
                >
                  No matching records found.
                </td>
              </tr>
            ) : (
              paginated.map((row, idx) => (
                <tr
                  key={idx}
                  className={cn(
                    'border-b border-stroke-1/5 transition-colors',
                    onRowClick && 'cursor-pointer hover:bg-background-4',
                    selectedRows.has(idx) && 'bg-opai-purple/5'
                  )}
                  onClick={() => onRowClick?.(row)}
                >
                  {selectable && (
                    <td className="px-4 py-3" onClick={(e) => e.stopPropagation()}>
                      <input
                        type="checkbox"
                        checked={selectedRows.has(idx)}
                        onChange={() => toggleRow(idx)}
                        className="size-4 rounded border-stroke-1/20 bg-background-3 accent-opai-purple cursor-pointer"
                      />
                    </td>
                  )}
                  {columns.map((col) => (
                    <td
                      key={col.key}
                      className="px-4 py-3 font-inter-tight text-tagline-3 text-white/80"
                    >
                      {col.render
                        ? col.render(row, idx)
                        : (String(row[col.key] ?? '') || '—')}
                    </td>
                  ))}
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {/* Pagination */}
      {totalPages > 1 && (
        <div className="flex items-center justify-between pt-2">
          <span className="font-ibm-plex-mono text-tagline-4 text-white/40">
            Showing {(currentPage - 1) * pageSize + 1}–{Math.min(currentPage * pageSize, sorted.length)} of{' '}
            {sorted.length}
          </span>
          <div className="flex items-center gap-1">
            <button
              type="button"
              onClick={() => setCurrentPage((p) => Math.max(1, p - 1))}
              disabled={currentPage === 1}
              className="px-3 py-1.5 rounded-lg font-ibm-plex-mono text-tagline-4 text-white/50 hover:text-white hover:bg-background-4 disabled:opacity-30 disabled:cursor-not-allowed transition-colors cursor-pointer"
            >
              ← Prev
            </button>
            {Array.from({ length: Math.min(totalPages, 5) }, (_, i) => {
              let page: number;
              if (totalPages <= 5) {
                page = i + 1;
              } else if (currentPage <= 3) {
                page = i + 1;
              } else if (currentPage >= totalPages - 2) {
                page = totalPages - 4 + i;
              } else {
                page = currentPage - 2 + i;
              }
              return (
                <button
                  key={page}
                  type="button"
                  onClick={() => setCurrentPage(page)}
                  className={cn(
                    'size-8 rounded-lg font-ibm-plex-mono text-tagline-4 transition-colors cursor-pointer',
                    currentPage === page
                      ? 'bg-opai-purple/20 text-white border border-opai-purple/30'
                      : 'text-white/40 hover:text-white hover:bg-background-4'
                  )}
                >
                  {page}
                </button>
              );
            })}
            <button
              type="button"
              onClick={() => setCurrentPage((p) => Math.min(totalPages, p + 1))}
              disabled={currentPage === totalPages}
              className="px-3 py-1.5 rounded-lg font-ibm-plex-mono text-tagline-4 text-white/50 hover:text-white hover:bg-background-4 disabled:opacity-30 disabled:cursor-not-allowed transition-colors cursor-pointer"
            >
              Next →
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
