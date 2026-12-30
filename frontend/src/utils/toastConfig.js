export const DEFAULT_TOAST_DURATION_MS = 3500;
export const UNDO_TOAST_DURATION_MS = 5000;

/**
 * Normalizes toast() arguments into an accessible toast record.
 * - Error toasts stay on screen until dismissed (sticky) and use role="alert" / assertive.
 * - Success and info toasts auto-dismiss and use role="status" / polite.
 * - Action/Undo toasts get a longer default window unless explicitly sticky.
 */
export function createToastEntry(message, typeOrOptions = 'success', id = `${Date.now()}-${Math.random()}`) {
    const opts = typeof typeOrOptions === 'string'
        ? { type: typeOrOptions }
        : (typeOrOptions && typeof typeOrOptions === 'object' ? typeOrOptions : {});

    const type = ['success', 'error', 'info'].includes(opts.type) ? opts.type : 'info';
    const isError = type === 'error';
    const actionLabel = typeof opts.actionLabel === 'string' && opts.actionLabel.trim()
        ? opts.actionLabel.trim()
        : null;
    const onAction = typeof opts.onAction === 'function' ? opts.onAction : null;
    const onDismiss = typeof opts.onDismiss === 'function' ? opts.onDismiss : null;

    const sticky = opts.sticky !== undefined ? Boolean(opts.sticky) : isError;
    const defaultDuration = actionLabel ? UNDO_TOAST_DURATION_MS : DEFAULT_TOAST_DURATION_MS;
    const duration = sticky
        ? 0
        : (typeof opts.duration === 'number' && opts.duration > 0 ? opts.duration : defaultDuration);

    return {
        id,
        message: String(message ?? ''),
        type,
        sticky,
        role: isError ? 'alert' : 'status',
        ariaLive: isError ? 'assertive' : 'polite',
        duration,
        actionLabel,
        onAction,
        onDismiss,
    };
}
