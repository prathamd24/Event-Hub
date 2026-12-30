import test from 'node:test';
import assert from 'node:assert/strict';
import {
    createToastEntry,
    DEFAULT_TOAST_DURATION_MS,
    UNDO_TOAST_DURATION_MS,
} from '../src/utils/toastConfig.js';

test('error toasts are sticky and use assertive alert semantics', () => {
    const entry = createToastEntry('Payment failed', 'error', 't1');
    assert.equal(entry.id, 't1');
    assert.equal(entry.type, 'error');
    assert.equal(entry.sticky, true);
    assert.equal(entry.duration, 0);
    assert.equal(entry.role, 'alert');
    assert.equal(entry.ariaLive, 'assertive');
});

test('success and info toasts auto-dismiss politely', () => {
    const s = createToastEntry('Saved!', 'success', 't2');
    assert.equal(s.sticky, false);
    assert.equal(s.duration, DEFAULT_TOAST_DURATION_MS);
    assert.equal(s.role, 'status');
    assert.equal(s.ariaLive, 'polite');

    const i = createToastEntry('FYI', 'info', 't3');
    assert.equal(i.sticky, false);
    assert.equal(i.duration, DEFAULT_TOAST_DURATION_MS);
    assert.equal(i.role, 'status');
    assert.equal(i.ariaLive, 'polite');
});

test('action/Undo toasts use longer window and preserve callbacks', () => {
    let called = false;
    const entry = createToastEntry('Notification deleted', {
        type: 'info',
        actionLabel: 'Undo',
        onAction: () => { called = true; },
    }, 't4');

    assert.equal(entry.sticky, false);
    assert.equal(entry.duration, UNDO_TOAST_DURATION_MS);
    assert.equal(entry.actionLabel, 'Undo');
    entry.onAction();
    assert.equal(called, true);
});

test('invalid toast type defaults safely to info', () => {
    const entry = createToastEntry('Hello', 'weird', 't5');
    assert.equal(entry.type, 'info');
    assert.equal(entry.role, 'status');
});
