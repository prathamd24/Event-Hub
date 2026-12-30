export const THEME_STORAGE_KEY = 'theme';

export function isValidTheme(value) {
    return value === 'dark' || value === 'light';
}

export function getSavedTheme(storage) {
    const store = storage !== undefined
        ? storage
        : (typeof window !== 'undefined' ? window.localStorage : null);
    if (!store) return null;
    try {
        const value = store.getItem(THEME_STORAGE_KEY);
        return isValidTheme(value) ? value : null;
    } catch {
        return null;
    }
}

export function getSystemPrefersLight(matchMediaFn) {
    const mm = matchMediaFn !== undefined
        ? matchMediaFn
        : (typeof window !== 'undefined' && typeof window.matchMedia === 'function'
            ? window.matchMedia.bind(window)
            : null);
    if (!mm) return false;
    try {
        return Boolean(mm('(prefers-color-scheme: light)')?.matches);
    } catch {
        return false;
    }
}

export function resolveInitialTheme({ storage, matchMedia } = {}) {
    const saved = getSavedTheme(storage);
    if (saved) return saved;
    return getSystemPrefersLight(matchMedia) ? 'light' : 'dark';
}

export function saveThemePreference(theme, storage) {
    if (!isValidTheme(theme)) return;
    const store = storage !== undefined
        ? storage
        : (typeof window !== 'undefined' ? window.localStorage : null);
    if (!store) return;
    try {
        store.setItem(THEME_STORAGE_KEY, theme);
    } catch {
        // Ignore storage errors (private mode / blocked storage)
    }
}
