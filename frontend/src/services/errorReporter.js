import api from './api';

const APP_VERSION = import.meta.env.VITE_APP_VERSION || 'dev';

function scrub(text = '') {
    return String(text)
        .replace(/Bearer\s+[A-Za-z0-9\-_.=]+/gi, 'Bearer [REDACTED]')
        .replace(/[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/g, '[REDACTED_EMAIL]')
        .slice(0, 1500);
}

/**
 * Send non-personal frontend crash metadata to the backend structured logger.
 * Never throws or blocks rendering.
 */
export function reportClientError({ message, stack = '', source = 'window' }) {
    try {
        api.post('/api/telemetry/client-error', {
            message: scrub(message),
            stack: scrub(stack),
            source,
            route: window.location.pathname,
            version: APP_VERSION,
        }).catch(() => {});
    } catch {
        // Never crash inside an error handler
    }
}

let initialized = false;
export function initGlobalErrorHandlers() {
    if (initialized || typeof window === 'undefined') return;
    initialized = true;

    window.addEventListener('error', (event) => {
        reportClientError({
            message: event.message || 'Uncaught error',
            stack: event.error?.stack || `${event.filename || ''}:${event.lineno || 0}`,
            source: 'window.error',
        });
    });

    window.addEventListener('unhandledrejection', (event) => {
        const reason = event.reason;
        reportClientError({
            message: reason?.message || String(reason || 'Unhandled rejection'),
            stack: reason?.stack || '',
            source: 'unhandledrejection',
        });
    });
}

