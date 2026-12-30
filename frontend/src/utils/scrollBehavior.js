export const SCROLL_POSITIONS_KEY = 'eh_scroll_positions';

export function getScrollAction({ navigationType, savedY }) {
    if (navigationType === 'POP' && typeof savedY === 'number' && Number.isFinite(savedY) && savedY >= 0) {
        return { mode: 'restore', y: savedY };
    }
    return { mode: 'top', y: 0 };
}

export function saveScrollPosition(key, y, storage) {
    const store = storage !== undefined
        ? storage
        : (typeof window !== 'undefined' ? window.sessionStorage : null);
    if (!store || !key || typeof y !== 'number' || !Number.isFinite(y)) return;
    try {
        const raw = store.getItem(SCROLL_POSITIONS_KEY);
        const map = raw ? JSON.parse(raw) : {};
        map[key] = Math.max(0, Math.round(y));
        const keys = Object.keys(map);
        if (keys.length > 50) {
            delete map[keys[0]];
        }
        store.setItem(SCROLL_POSITIONS_KEY, JSON.stringify(map));
    } catch {
        // Ignore storage errors (private mode / quota)
    }
}

export function loadScrollPosition(key, storage) {
    const store = storage !== undefined
        ? storage
        : (typeof window !== 'undefined' ? window.sessionStorage : null);
    if (!store || !key) return null;
    try {
        const raw = store.getItem(SCROLL_POSITIONS_KEY);
        if (!raw) return null;
        const map = JSON.parse(raw);
        const val = map?.[key];
        return typeof val === 'number' && Number.isFinite(val) && val >= 0 ? val : null;
    } catch {
        return null;
    }
}
