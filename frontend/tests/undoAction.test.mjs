import test from 'node:test';
import assert from 'node:assert/strict';
import { scheduleUndoableAction } from '../src/utils/undoAction.js';

function createFakeTimers() {
    let nextId = 1;
    const tasks = new Map();
    return {
        setTimeoutFn(fn) {
            const id = nextId++;
            tasks.set(id, fn);
            return id;
        },
        clearTimeoutFn(id) {
            tasks.delete(id);
        },
        async runAll() {
            const pending = Array.from(tasks.values());
            tasks.clear();
            for (const fn of pending) {
                await fn();
            }
        },
        size: () => tasks.size,
    };
}

test('scheduleUndoableAction commits after delay when not undone', async () => {
    const timers = createFakeTimers();
    let committed = 0;
    let undone = 0;

    const action = scheduleUndoableAction({
        onCommit: () => { committed += 1; },
        onUndo: () => { undone += 1; },
        setTimeoutFn: timers.setTimeoutFn,
        clearTimeoutFn: timers.clearTimeoutFn,
    });

    assert.equal(action.isPending(), true);
    await timers.runAll();

    assert.equal(committed, 1);
    assert.equal(undone, 0);
    assert.equal(action.isCommitted(), true);
    assert.equal(action.cancel(), false);
});

test('scheduleUndoableAction cancels commit and restores when undone in time', async () => {
    const timers = createFakeTimers();
    let committed = 0;
    let undone = 0;

    const action = scheduleUndoableAction({
        onCommit: () => { committed += 1; },
        onUndo: () => { undone += 1; },
        setTimeoutFn: timers.setTimeoutFn,
        clearTimeoutFn: timers.clearTimeoutFn,
    });

    assert.equal(action.cancel(), true);
    assert.equal(action.isCanceled(), true);
    assert.equal(timers.size(), 0);
    await timers.runAll();

    assert.equal(committed, 0);
    assert.equal(undone, 1);
    assert.equal(action.cancel(), false);
});

test('scheduleUndoableAction forwards commit failures to onCommitError', async () => {
    const timers = createFakeTimers();
    const boom = new Error('network down');
    let caught = null;

    scheduleUndoableAction({
        onCommit: () => Promise.reject(boom),
        onCommitError: (err) => { caught = err; },
        setTimeoutFn: timers.setTimeoutFn,
        clearTimeoutFn: timers.clearTimeoutFn,
    });

    await timers.runAll();
    assert.equal(caught, boom);
});
