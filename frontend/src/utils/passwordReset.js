export const RESET_SENT_MESSAGE =
    'If an account exists for that email, we sent a password reset link. Check your inbox and spam folder.';

const BASIC_EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

/**
 * Sends a Firebase password reset email while preventing account enumeration:
 * existing and non-existing accounts return the exact same neutral message.
 */
export async function requestPasswordReset(email, { sendReset } = {}) {
    const trimmed = String(email ?? '').trim();
    if (!BASIC_EMAIL_RE.test(trimmed)) {
        return {
            ok: false,
            error: 'Enter a valid email address above so we can send a reset link.',
        };
    }

    if (typeof sendReset !== 'function') {
        throw new TypeError('sendReset function is required');
    }

    try {
        await sendReset(trimmed);
        return { ok: true, message: RESET_SENT_MESSAGE };
    } catch (err) {
        const code = err?.code || '';
        if (code === 'auth/user-not-found' || code === 'auth/invalid-email') {
            return { ok: true, message: RESET_SENT_MESSAGE };
        }
        if (code === 'auth/too-many-requests') {
            return {
                ok: false,
                error: 'Too many reset requests. Please wait a few minutes and try again.',
            };
        }
        return {
            ok: false,
            error: 'Could not send reset email right now. Please check your connection and try again.',
        };
    }
}
