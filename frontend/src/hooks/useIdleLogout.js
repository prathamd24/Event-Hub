import { useState, useEffect, useRef, useCallback } from 'react';
import { saveDraftToStorage } from '../utils/draftStorage';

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
        const fields = Array.from(document.querySelectorAll('input, textarea, select'));
        return saveDraftToStorage(sessionStorage, pathname || window.location.pathname, fields);
    } catch {
        return false;
    }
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

