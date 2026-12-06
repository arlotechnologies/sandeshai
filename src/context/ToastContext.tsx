'use client';

import { createContext, useCallback, useContext, useState, ReactNode } from 'react';
import { useTheme } from '@/src/context/ThemeContext';
import { CheckCircleIcon, AlertCircleIcon, SparklesIcon, XIcon } from '@/src/components/shared/icons/untitled-icons';

type ToastVariant = 'success' | 'error' | 'info';

interface ToastItem {
  id: string;
  variant: ToastVariant;
  title: string;
  description?: string;
}

interface ToastContextValue {
  showToast: (variant: ToastVariant, title: string, description?: string) => void;
  success: (title: string, description?: string) => void;
  error: (title: string, description?: string) => void;
  info: (title: string, description?: string) => void;
}

const ToastContext = createContext<ToastContextValue | null>(null);

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const { theme } = useTheme();
  const isLight = theme === 'light';

  const dismiss = useCallback((id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const showToast = useCallback(
    (variant: ToastVariant, title: string, description?: string) => {
      const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
      setToasts((prev) => [...prev.slice(-4), { id, variant, title, description }]);
      setTimeout(() => dismiss(id), 4200);
    },
    [dismiss]
  );

  const value: ToastContextValue = {
    showToast,
    success: useCallback((title, desc) => showToast('success', title, desc), [showToast]),
    error: useCallback((title, desc) => showToast('error', title, desc), [showToast]),
    info: useCallback((title, desc) => showToast('info', title, desc), [showToast]),
  };

  return (
    <ToastContext.Provider value={value}>
      {children}
      <div
        aria-live="polite"
        className="fixed bottom-5 right-5 z-[100] flex flex-col gap-2.5 max-w-sm w-full pointer-events-none px-4 sm:px-0"
      >
        {toasts.map((t) => {
          const icon =
            t.variant === 'success' ? (
              <CheckCircleIcon className="size-4.5 text-emerald-400 shrink-0 mt-0.5" />
            ) : t.variant === 'error' ? (
              <AlertCircleIcon className="size-4.5 text-rose-400 shrink-0 mt-0.5" />
            ) : (
              <SparklesIcon className="size-4.5 text-indigo-400 shrink-0 mt-0.5" />
            );

          const accentBorder =
            t.variant === 'success'
              ? 'border-emerald-500/30'
              : t.variant === 'error'
              ? 'border-rose-500/30'
              : 'border-indigo-500/30';

          return (
            <div
              key={t.id}
              role="status"
              className={`pointer-events-auto flex items-start gap-3 rounded-2xl border p-4 shadow-2xl backdrop-blur-xl transition-all duration-200 ${accentBorder} ${
                isLight
                  ? 'bg-white/95 text-slate-900 shadow-slate-900/10'
                  : 'bg-[#121622]/95 text-white shadow-black/50'
              }`}
            >
              {icon}
              <div className="flex-1 min-w-0">
                <p className="font-inter-tight text-tagline-3 font-semibold leading-snug">{t.title}</p>
                {t.description && (
                  <p
                    className={`font-inter-tight text-tagline-4 mt-0.5 leading-snug ${
                      isLight ? 'text-slate-600' : 'text-white/60'
                    }`}
                  >
                    {t.description}
                  </p>
                )}
              </div>
              <button
                type="button"
                onClick={() => dismiss(t.id)}
                aria-label="Dismiss notification"
                className={`p-1 rounded-lg transition-colors cursor-pointer ${
                  isLight ? 'text-slate-400 hover:text-slate-700 hover:bg-slate-100' : 'text-white/40 hover:text-white hover:bg-white/10'
                }`}
              >
                <XIcon className="size-3.5" />
              </button>
            </div>
          );
        })}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast(): ToastContextValue {
  const ctx = useContext(ToastContext);
  if (!ctx) {
    throw new Error('useToast must be used within a ToastProvider');
  }
  return ctx;
}
