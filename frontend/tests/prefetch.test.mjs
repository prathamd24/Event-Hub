import test from 'node:test';
import assert from 'node:assert/strict';
import { canPrefetch, prefetchRoute } from '../src/utils/prefetch.js';

test('canPrefetch respects saveData and slow connections', () => {
    assert.equal(canPrefetch({ saveData: true, effectiveType: '4g' }), false);
    assert.equal(canPrefetch({ saveData: false, effectiveType: '2g' }), false);
    assert.equal(canPrefetch({ saveData: false, effectiveType: 'slow-2g' }), false);
    assert.equal(canPrefetch({ saveData: false, effectiveType: '4g' }), true);
    assert.equal(canPrefetch(undefined), true);
});

test('prefetchRoute loads once on fast connection and skips on slow/saveData', () => {
    let calls = 0;
    const loaders = { '/events': async () => { calls += 1; } };
    const cache = new Set();

    assert.equal(prefetchRoute('/events', { connection: { saveData: true }, loaders, cache }), false);
    assert.equal(calls, 0);

    assert.equal(prefetchRoute('/events', { connection: { effectiveType: '4g' }, loaders, cache }), true);
    assert.equal(calls, 1);

    // Deduplicated
    assert.equal(prefetchRoute('/events', { connection: { effectiveType: '4g' }, loaders, cache }), false);
    assert.equal(calls, 1);
});

