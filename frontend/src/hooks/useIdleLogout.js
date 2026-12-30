import { useState, useEffect, useRef, useCallback } from 'react';

const ADMIN_PATH_PREFIXES = ['/platform-admin', '/college-panel', '/club', '/sc'];
const ADMIN_TIMEOUT_MS = 15 * 60 * 1000;   // 15 minutes for privileged roles/pages
const USER_TIMEOUT_MS = 60 * 60 * 1000;    // 60 minutes for regular users
const WARNING_WINDOW_MS = 60 * 1000;       // Warn 60 seconds before logout

export function getIdleTimeoutMs(pathname = '', role = '') {
    const onAdminRoute = ADMIN_PATH_PREFIXES.some(p => pathname.startsWith(p));
    const isAdminRole = ['PLATFORM_ADMIN', 'COLLEGE_ADMIN', 'CLUB_COORDINATOR'].includes(role);
    return (onAdminRoute || isAdminRole) ? ADMIN_TIMEOUT_MS : USER_TIMEOUT_MS;
}

/**
 * Snapshot non-sensitive text inputs on the current page into sessionStorage
 * before logging out an idle user, so their draft isn't lost.
 */
export function saveActiveDrafts(pathname = '') {
    try {
        const key = `eh_draft:${pathname || window.location.pathname}`;
        const draft = {};
        const fields = document.querySelectorAll('input, textarea, select');
        fields.forEach((el, idx) => {
            const type = (el.getAttribute('type') || '').toLowerCase();
            if (['password', 'file', 'hidden', 'submit', 'button', 'checkbox', 'radio'].includes(type)) {
                return;
            }
            const val = el.value;
            if (!val) return;
            const fieldKey = el.getAttribute('name') || el.getAttribute('id') || el.getAttribute('placeholder') || `field_${idx}`;
            // Never save obvious secret/OTP/payment ref fields
            if (/password|token|secret|otp|upi|payment/i.test(fieldKey)) return;
            draft[fieldKey] = val;
        });
        if (Object.keys(draft).length > 0) {
            sessionStorage.setItem(key, JSON.stringify({ savedAt: Date.now(), fields: draft }));
            return true;
        }
    } catch {
        // Storage unavailable — continue logout safely
    }
    return false;
}

export function useIdleLogout({ enabled, pathname, role, onIdleLogout }) {
    const [warningSeconds, setWarningSeconds] = useState(null);
    const lastActivityRef = useRef(Date.now());
    const loggedOutRef = useRef(false);

    const staySignedIn = useCallback(() => {
        lastActivityRef.current = Date.now();
        loggedOutRef.current = false;
        setWarningSeconds(null);
    }, []);

    useEffect(() => {
        if (!enabled) {
            setWarningSeconds(null);
            loggedOutRef.current = false;
            return;
        }

        lastActivityRef.current = Date.now();
        loggedOutRef.current = false;
        let lastThrottle = 0;

        const recordActivity = () => {
            const now = Date.now();
            if (now - lastThrottle < 1000) return;
            lastThrottle = now;
            lastActivityRef.current = now;
            setWarningSeconds(null);
        };

        const events = ['mousemove', 'mousedown', 'keydown', 'scroll', 'touchstart'];
        events.forEach(ev => window.addEventListener(ev, recordActivity, { passive: true }));

        const timer = setInterval(() => {
            const timeoutMs = getIdleTimeoutMs(pathname, role);
            const remainingMs = timeoutMs - (Date.now() - lastActivityRef.current);

            if (remainingMs <= 0 && !loggedOutRef.current) {
                loggedOutRef.current = true;
                setWarningSeconds(null);
                const saved = saveActiveDrafts(pathname);
                onIdleLogout({ draftSaved: saved });
            } else if (remainingMs <= WARNING_WINDOW_MS && remainingMs > 0) {
                setWarningSeconds(Math.ceil(remainingMs / 1000));
            } else {
                setWarningSeconds(null);
            }
        }, 1000);

        return () => {
            events.forEach(ev => window.removeEventListener(ev, recordActivity));
            clearInterval(timer);
        };
    }, [enabled, pathname, role, onIdleLogout]);

    return { warningSeconds, staySignedIn };
}

