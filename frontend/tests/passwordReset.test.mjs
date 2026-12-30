import test from 'node:test';
import assert from 'node:assert/strict';
import { requestPasswordReset, RESET_SENT_MESSAGE } from '../src/utils/passwordReset.js';

test('existing and non-existing accounts return the exact same neutral message', async () => {
    const existing = await requestPasswordReset('admin@college.edu', {
        sendReset: async () => {},
    });
    const missing = await requestPasswordReset('nobody@college.edu', {
        sendReset: async () => {
            const err = new Error('User not found');
            err.code = 'auth/user-not-found';
            throw err;
        },
    });
    const invalidFromProvider = await requestPasswordReset('weird@college.edu', {
        sendReset: async () => {
            const err = new Error('Invalid email');
            err.code = 'auth/invalid-email';
            throw err;
        },
    });

    assert.deepEqual(existing, { ok: true, message: RESET_SENT_MESSAGE });
    assert.deepEqual(missing, { ok: true, message: RESET_SENT_MESSAGE });
    assert.deepEqual(invalidFromProvider, { ok: true, message: RESET_SENT_MESSAGE });
});

test('invalid email format stops before calling Firebase', async () => {
    let called = false;
    const result = await requestPasswordReset('not-an-email', {
        sendReset: async () => { called = true; },
    });

    assert.equal(called, false);
    assert.equal(result.ok, false);
    assert.match(result.error, /valid email/i);
});

test('rate limit and network errors return safe messages without leaking account existence', async () => {
    const rateLimited = await requestPasswordReset('admin@college.edu', {
        sendReset: async () => {
            const err = new Error('Too many requests');
            err.code = 'auth/too-many-requests';
            throw err;
        },
    });
    assert.equal(rateLimited.ok, false);
    assert.match(rateLimited.error, /too many/i);

    const networkErr = await requestPasswordReset('admin@college.edu', {
        sendReset: async () => { throw new Error('offline'); },
    });
    assert.equal(networkErr.ok, false);
    assert.match(networkErr.error, /check your connection/i);
});
