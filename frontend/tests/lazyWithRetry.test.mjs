import test from 'node:test';
import assert from 'node:assert/strict';
import {
    isChunkLoadError,
    getReloadFlagKey,
    clearChunkReloadFlag,
    lazyLoadWithRetry,
} from '../src/utils/lazyWithRetry.js';

function createMemoryStorage() {
    const map = new Map();
    return {
        getItem: (k) => (map.has(k) ? map.get(k) : null),
        setItem: (k, v) => map.set(k, String(v)),
        removeItem: (k) => map.delete(k),
    };
}

test('isChunkLoadError detects Vite/webpack chunk load failures only', () => {
    assert.equal(isChunkLoadError(new TypeError('Failed to fetch dynamically imported module: https://example.com/assets/Events-abc.js')), true);
    assert.equal(isChunkLoadError(Object.assign(new Error('boom'), { name: 'ChunkLoadError' })), true);
    assert.equal(isChunkLoadError(new Error('Importing a module script failed.')), true);
    assert.equal(isChunkLoadError(new Error('Loading chunk 42 failed.')), true);
    assert.equal(isChunkLoadError(new Error('Unable to preload CSS for /assets/app.css')), true);

    assert.equal(isChunkLoadError(new Error('Cannot read properties of undefined')), false);
    assert.equal(isChunkLoadError(null), false);
});

test('lazyLoadWithRetry reloads once on first chunk error and sets flag', async () => {
    const storage = createMemoryStorage();
    let reloads = 0;
    const chunkErr = new TypeError('Failed to fetch dynamically imported module: /assets/Events-old.js');

    const promise = lazyLoadWithRetry(
        () => Promise.reject(chunkErr),
        { storage, pathname: '/events', reload: () => { reloads += 1; } }
    );

    // Let microtasks run so the catch block executes
    await Promise.resolve();
    await Promise.resolve();

    assert.equal(reloads, 1);
    assert.equal(storage.getItem(getReloadFlagKey('/events')), '1');
    // Confirm the promise stays pending while the browser reloads
    const sentinel = Symbol('pending');
    const race = await Promise.race([promise, Promise.resolve(sentinel)]);
    assert.equal(race, sentinel);
});

test('lazyLoadWithRetry does not reload a second time and throws to show Refresh UI', async () => {
    const storage = createMemoryStorage();
    const key = getReloadFlagKey('/events');
    storage.setItem(key, '1');
    let reloads = 0;
    const chunkErr = new TypeError('Failed to fetch dynamically imported module: /assets/Events-old.js');

    await assert.rejects(
        () => lazyLoadWithRetry(
            () => Promise.reject(chunkErr),
            { storage, pathname: '/events', reload: () => { reloads += 1; } }
        ),
        (err) => err === chunkErr
    );

    assert.equal(reloads, 0);
    assert.equal(storage.getItem(key), '1');
});

test('lazyLoadWithRetry clears reload flag after a successful import', async () => {
    const storage = createMemoryStorage();
    const key = getReloadFlagKey('/events');
    storage.setItem(key, '1');
    const fakeModule = { default: () => 'Events' };

    const mod = await lazyLoadWithRetry(
        () => Promise.resolve(fakeModule),
        { storage, pathname: '/events', reload: () => {} }
    );

    assert.equal(mod, fakeModule);
    assert.equal(storage.getItem(key), null);
});

test('lazyLoadWithRetry rethrows non-chunk errors without reloading', async () => {
    const storage = createMemoryStorage();
    let reloads = 0;
    const runtimeErr = new Error('Unexpected render bug');

    await assert.rejects(
        () => lazyLoadWithRetry(
            () => Promise.reject(runtimeErr),
            { storage, pathname: '/events', reload: () => { reloads += 1; } }
        ),
        (err) => err === runtimeErr
    );

    assert.equal(reloads, 0);
    assert.equal(storage.getItem(getReloadFlagKey('/events')), null);
});

test('lazyLoadWithRetry does not reload when sessionStorage is unavailable', async () => {
    let reloads = 0;
    const chunkErr = new TypeError('Failed to fetch dynamically imported module: /assets/Events-old.js');

    await assert.rejects(
        () => lazyLoadWithRetry(
            () => Promise.reject(chunkErr),
            { storage: null, pathname: '/events', reload: () => { reloads += 1; } }
        ),
        (err) => err === chunkErr
    );

    assert.equal(reloads, 0);
});

test('clearChunkReloadFlag removes stored flag safely', () => {
    const storage = createMemoryStorage();
    const key = getReloadFlagKey('/colleges');
    storage.setItem(key, '1');
    clearChunkReloadFlag({ storage, pathname: '/colleges' });
    assert.equal(storage.getItem(key), null);
});
