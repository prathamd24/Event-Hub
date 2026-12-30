import test from 'node:test';
import assert from 'node:assert/strict';
import {
    THEME_STORAGE_KEY,
    resolveInitialTheme,
    saveThemePreference,
} from '../src/utils/theme.js';

function createMemoryStorage(initial = {}) {
    const map = new Map(Object.entries(initial));
    return {
        getItem: (k) => (map.has(k) ? map.get(k) : null),
        setItem: (k, v) => map.set(k, String(v)),
    };
}

test('saved user theme overrides system preference', () => {
    const lightSaved = createMemoryStorage({ [THEME_STORAGE_KEY]: 'light' });
    assert.equal(resolveInitialTheme({ storage: lightSaved, matchMedia: () => ({ matches: false }) }), 'light');

    const darkSaved = createMemoryStorage({ [THEME_STORAGE_KEY]: 'dark' });
    assert.equal(resolveInitialTheme({ storage: darkSaved, matchMedia: () => ({ matches: true }) }), 'dark');
});

test('falls back to system prefers-color-scheme when no valid preference is saved', () => {
    const empty = createMemoryStorage();
    assert.equal(resolveInitialTheme({ storage: empty, matchMedia: () => ({ matches: true }) }), 'light');
    assert.equal(resolveInitialTheme({ storage: empty, matchMedia: () => ({ matches: false }) }), 'dark');

    const invalid = createMemoryStorage({ [THEME_STORAGE_KEY]: 'neon' });
    assert.equal(resolveInitialTheme({ storage: invalid, matchMedia: () => ({ matches: true }) }), 'light');
});

test('saveThemePreference persists only valid theme values', () => {
    const storage = createMemoryStorage();
    saveThemePreference('light', storage);
    assert.equal(storage.getItem(THEME_STORAGE_KEY), 'light');
    saveThemePreference('bogus', storage);
    assert.equal(storage.getItem(THEME_STORAGE_KEY), 'light');
});
