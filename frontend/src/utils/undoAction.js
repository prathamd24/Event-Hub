export const DEFAULT_UNDO_DELAY_MS = 5000;

/**
 * Delays a reversible action (such as deleting a notification) so the user can
 * click "Undo" before the backend DELETE request fires.
 * Never use this for payments or irreversible billing actions.
 */
export function scheduleUndoableAction({
    delayMs = DEFAULT_UNDO_DELAY_MS,
    onCommit,
    onUndo,
    onCommitError,
    setTimeoutFn = setTimeout,
    clearTimeoutFn = clearTimeout,
}) {
    let status = 'pending'; // 'pending' | 'canceled' | 'committed'
    let timerId = null;

    timerId = setTimeoutFn(async () => {
        if (status !== 'pending') return;
        status = 'committed';
        timerId = null;
        try {
            if (typeof onCommit === 'function') {
                await onCommit();
            }
        } catch (error) {
            if (typeof onCommitError === 'function') {
                onCommitError(error);
            }
        }
    }, delayMs);

    return {
        cancel() {
            if (status !== 'pending') return false;
            status = 'canceled';
            if (timerId !== null) {
                clearTimeoutFn(timerId);
                timerId = null;
            }
            if (typeof onUndo === 'function') {
                onUndo();
            }
            return true;
        },
        isPending() {
            return status === 'pending';
        },
        isCommitted() {
            return status === 'committed';
        },
        isCanceled() {
            return status === 'canceled';
        },
    };
}
