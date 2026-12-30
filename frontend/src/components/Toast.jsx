import { useState, useEffect, useRef, useCallback } from 'react';
import { createToastEntry } from '../utils/toastConfig';

// Toast store
let toastFn = null;
let dismissFn = null;

export function toast(message, typeOrOptions = 'success') {
    if (toastFn) return toastFn(message, typeOrOptions);
    return null;
}

export function dismissToast(id) {
    if (dismissFn) dismissFn(id);
}

export default function ToastContainer() {
    const [toasts, setToasts] = useState([]);
    const timersRef = useRef(new Map());

    const clearTimer = useCallback((id) => {
        const timer = timersRef.current.get(id);
        if (timer) {
            clearTimeout(timer);
            timersRef.current.delete(id);
        }
    }, []);

    const removeToast = useCallback((id, { fromTimeout = false } = {}) => {
        clearTimer(id);
        setToasts((prev) => {
            const target = prev.find((t) => t.id === id);
            if (target?.onDismiss) {
                target.onDismiss({ fromTimeout });
            }
            return prev.filter((t) => t.id !== id);
        });
    }, [clearTimer]);

    useEffect(() => {
        toastFn = (message, typeOrOptions = 'success') => {
            const entry = createToastEntry(message, typeOrOptions);
            setToasts((prev) => [...prev, entry]);

            if (!entry.sticky && entry.duration > 0) {
                const timer = setTimeout(() => {
                    removeToast(entry.id, { fromTimeout: true });
                }, entry.duration);
                timersRef.current.set(entry.id, timer);
            }
            return entry.id;
        };
        dismissFn = (id) => removeToast(id, { fromTimeout: false });

        return () => {
            toastFn = null;
            dismissFn = null;
            timersRef.current.forEach((timer) => clearTimeout(timer));
            timersRef.current.clear();
        };
    }, [removeToast]);

    const styles = {
        success: 'bg-emerald-950/90 border-emerald-500/40 text-emerald-300',
        error: 'bg-red-950/95 border-red-500/50 text-red-200',
        info: 'bg-indigo-950/90 border-indigo-500/40 text-indigo-200',
    };

    const icons = {
        success: (
            <svg className="w-5 h-5 shrink-0" aria-hidden="true" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M5 13l4 4L19 7" />
            </svg>
        ),
        error: (
            <svg className="w-5 h-5 shrink-0" aria-hidden="true" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M12 9v4m0 4h.01M10.29 3.86l-8.4 14.55A1 1 0 002.75 20h18.5a1 1 0 00.86-1.59l-8.4-14.55a1 1 0 00-1.72 0z" />
            </svg>
        ),
        info: (
            <svg className="w-5 h-5 shrink-0" aria-hidden="true" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
            </svg>
        ),
    };

    return (
        <div
            className="fixed bottom-4 right-4 left-4 sm:left-auto z-[100] flex flex-col gap-3 pointer-events-none items-end"
            aria-relevant="additions text"
        >
            {toasts.map((t) => (
                <div
                    key={t.id}
                    role={t.role}
                    aria-live={t.ariaLive}
                    aria-atomic="true"
                    className={`${styles[t.type] || styles.info} backdrop-blur-xl border pl-4 pr-2 py-2 rounded-2xl shadow-2xl w-full sm:min-w-[300px] sm:max-w-sm pointer-events-auto flex items-center gap-3 animate-fadeIn`}
                >
                    <div className="shrink-0">{icons[t.type] || icons.info}</div>
                    <span className="text-sm font-medium leading-snug flex-1 min-w-0 break-words">{t.message}</span>
                    {t.actionLabel && t.onAction && (
                        <button
                            type="button"
                            onClick={() => {
                                const action = t.onAction;
                                clearTimer(t.id);
                                setToasts((prev) => prev.filter((item) => item.id !== t.id));
                                action();
                            }}
                            className="min-h-[44px] px-3 rounded-xl bg-white/15 hover:bg-white/25 text-white text-xs font-black uppercase tracking-wider shrink-0 transition-colors"
                        >
                            {t.actionLabel}
                        </button>
                    )}
                    <button
                        type="button"
                        onClick={() => removeToast(t.id, { fromTimeout: false })}
                        aria-label="Dismiss notification"
                        className="min-w-[44px] min-h-[44px] flex items-center justify-center rounded-xl hover:bg-white/10 text-current opacity-80 hover:opacity-100 shrink-0 transition-colors"
                    >
                        <svg className="w-4 h-4" aria-hidden="true" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M6 18L18 6M6 6l12 12" />
                        </svg>
                    </button>
                </div>
            ))}
        </div>
    );
}
