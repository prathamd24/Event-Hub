import test from 'node:test';
import assert from 'node:assert/strict';
import { calcUploadPercent, isCanceledUpload } from '../src/utils/uploadProgress.js';

test('calcUploadPercent returns clamped percentage or null when total missing', () => {
    assert.equal(calcUploadPercent({ loaded: 0, total: 100 }), 0);
    assert.equal(calcUploadPercent({ loaded: 425, total: 1000 }), 43);
    assert.equal(calcUploadPercent({ loaded: 1200, total: 1000 }), 100);
    assert.equal(calcUploadPercent({ loaded: -5, total: 100 }), 0);
    assert.equal(calcUploadPercent({ loaded: 50, total: 0 }), null);
    assert.equal(calcUploadPercent({ loaded: 50 }), null);
    assert.equal(calcUploadPercent(null), null);
});

test('isCanceledUpload recognizes axios and AbortController cancellations', () => {
    assert.equal(isCanceledUpload({ code: 'ERR_CANCELED' }), true);
    assert.equal(isCanceledUpload({ name: 'CanceledError' }), true);
    assert.equal(isCanceledUpload({ name: 'AbortError' }), true);
    assert.equal(isCanceledUpload(new Error('Network Error')), false);
    assert.equal(isCanceledUpload(null), false);
});
