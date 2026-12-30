import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import {
    getScrollAction,
    saveScrollPosition,
    loadScrollPosition,
} from '../src/utils/scrollBehavior.js';

const __dirname = path.dirname(fileURLToPath(import.meta.url));

function createMemoryStorage() {
    const map = new Map();
    return {
        getItem: (k) => (map.has(k) ? map.get(k) : null),
        setItem: (k, v) => map.set(k, String(v)),
    };
}

test('new pages open at top while POP restores saved scroll position', () => {
    const storage = createMemoryStorage();
    saveScrollPosition('key-events', 640, storage);

    assert.equal(loadScrollPosition('key-events', storage), 640);
    assert.deepEqual(getScrollAction({ navigationType: 'PUSH', savedY: 640 }), { mode: 'top', y: 0 });
    assert.deepEqual(getScrollAction({ navigationType: 'REPLACE', savedY: 640 }), { mode: 'top', y: 0 });
    assert.deepEqual(getScrollAction({ navigationType: 'POP', savedY: 640 }), { mode: 'restore', y: 640 });
    assert.deepEqual(getScrollAction({ navigationType: 'POP', savedY: null }), { mode: 'top', y: 0 });
});

test('PrivacyPolicy and TermsOfService do not render duplicate Navbar and use a fixed date', () => {
    for (const file of ['PrivacyPolicy.jsx', 'TermsOfService.jsx']) {
        const src = fs.readFileSync(path.resolve(__dirname, '../src/pages/public', file), 'utf8');
        assert.doesNotMatch(src, /<Navbar\s*\/>/, `${file} should not render a second Navbar`);
        assert.doesNotMatch(src, /new Date\(\)\.toLocaleDateString/, `${file} should use a fixed date`);
        assert.match(src, /LAST_UPDATED\s*=\s*'December 31, 2026'/);
    }
});
