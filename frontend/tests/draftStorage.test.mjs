import test from 'node:test';
import assert from 'node:assert/strict';
import {
    saveDraftToStorage,
    readSavedDraft,
    applyDraftToFields,
    clearSavedDraft,
} from '../src/utils/draftStorage.js';

function makeMemoryStorage() {
    const map = new Map();
    return {
        getItem: (k) => (map.has(k) ? map.get(k) : null),
        setItem: (k, v) => map.set(k, v),
        removeItem: (k) => map.delete(k),
    };
}

function makeField(attrs, value = '') {
    return {
        value,
        tagName: attrs.tagName || 'INPUT',
        getAttribute: (k) => attrs[k] ?? null,
    };
}

test('saves only non-sensitive filled fields and restores them after idle logout', () => {
    const storage = makeMemoryStorage();
    const fieldsBeforeLogout = [
        makeField({ name: 'title', type: 'text' }, 'AI Hackathon'),
        makeField({ name: 'venue', type: 'text' }, 'Auditorium'),
        makeField({ name: 'password', type: 'password' }, 'super-secret'),
        makeField({ name: 'otpCode', type: 'text' }, '123456'),
        makeField({ name: 'paymentRef', type: 'text' }, 'TXN999'),
        makeField({ name: 'emptyField', type: 'text' }, ''),
    ];

    const saved = saveDraftToStorage(storage, '/club/events', fieldsBeforeLogout);
    assert.equal(saved, true);

    const draft = readSavedDraft(storage, '/club/events');
    assert.deepEqual(draft.fields, { title: 'AI Hackathon', venue: 'Auditorium' });

    // Restore onto fresh form where user already typed a new venue
    const fieldsAfterLogin = [
        makeField({ name: 'title', type: 'text' }, ''),
        makeField({ name: 'venue', type: 'text' }, 'New Hall'),
    ];
    const restoredCount = applyDraftToFields(
        fieldsAfterLogin,
        draft.fields,
        (el, val) => { el.value = val; }
    );
    assert.equal(restoredCount, 1);
    assert.equal(fieldsAfterLogin[0].value, 'AI Hackathon');
    assert.equal(fieldsAfterLogin[1].value, 'New Hall'); // Must NOT overwrite user input

    clearSavedDraft(storage, '/club/events');
    assert.equal(readSavedDraft(storage, '/club/events'), null);
});

test('returns false when only empty or sensitive fields exist', () => {
    const storage = makeMemoryStorage();
    const saved = saveDraftToStorage(storage, '/login', [
        makeField({ name: 'password', type: 'password' }, 'secret'),
        makeField({ name: 'email', type: 'text' }, ''),
    ]);
    assert.equal(saved, false);
    assert.equal(readSavedDraft(storage, '/login'), null);
});

