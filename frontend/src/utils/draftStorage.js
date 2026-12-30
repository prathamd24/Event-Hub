/**
 * Pure storage helpers for saving and restoring non-sensitive form drafts
 * across idle logouts.
 */

const DRAFT_PREFIX = 'eh_draft:';
const SENSITIVE_FIELD_RE = /password|token|secret|otp|upi|payment/i;
const SKIPPED_INPUT_TYPES = new Set(['password', 'file', 'hidden', 'submit', 'button', 'checkbox', 'radio']);

export function getDraftStorageKey(pathname = '/') {
    return `${DRAFT_PREFIX}${pathname || '/'}`;
}

export function extractDraftFromFields(fields = []) {
    const draft = {};
    fields.forEach((el, idx) => {
        const type = String(el?.getAttribute?.('type') ?? el?.type ?? '').toLowerCase();
        if (SKIPPED_INPUT_TYPES.has(type)) return;
        const val = el?.value;
        if (!val) return;
        const fieldKey =
            el?.getAttribute?.('name') ||
            el?.getAttribute?.('id') ||
            el?.getAttribute?.('placeholder') ||
            `field_${idx}`;
        if (SENSITIVE_FIELD_RE.test(fieldKey)) return;
        draft[fieldKey] = String(val);
    });
    return draft;
}

export function saveDraftToStorage(storage, pathname, fields) {
    try {
        const draft = extractDraftFromFields(fields);
        if (Object.keys(draft).length === 0) return false;
        storage.setItem(getDraftStorageKey(pathname), JSON.stringify({
            savedAt: Date.now(),
            fields: draft,
        }));
        return true;
    } catch {
        return false;
    }
}

export function readSavedDraft(storage, pathname) {
    try {
        const raw = storage.getItem(getDraftStorageKey(pathname));
        if (!raw) return null;
        const parsed = JSON.parse(raw);
        if (!parsed || typeof parsed !== 'object' || !parsed.fields || typeof parsed.fields !== 'object') {
            return null;
        }
        const entries = Object.entries(parsed.fields).filter(([k, v]) => !SENSITIVE_FIELD_RE.test(k) && typeof v === 'string' && v.length > 0);
        if (entries.length === 0) return null;
        return {
            savedAt: parsed.savedAt || null,
            fields: Object.fromEntries(entries),
        };
    } catch {
        return null;
    }
}

export function clearSavedDraft(storage, pathname) {
    try {
        storage.removeItem(getDraftStorageKey(pathname));
    } catch {
        // Ignore storage errors
    }
}

/**
 * Apply saved draft values back onto matching empty fields without overwriting
 * anything the user has already typed. Triggers native input/change events so
 * controlled React inputs update cleanly.
 */
export function applyDraftToFields(fields, draftFields, setValueFn) {
    let restored = 0;
    const setter = setValueFn || ((el, val) => {
        const proto = el.tagName === 'TEXTAREA'
            ? globalThis.HTMLTextAreaElement?.prototype
            : el.tagName === 'SELECT'
                ? globalThis.HTMLSelectElement?.prototype
                : globalThis.HTMLInputElement?.prototype;
        const descriptor = proto && Object.getOwnPropertyDescriptor(proto, 'value');
        if (descriptor && descriptor.set) {
            descriptor.set.call(el, val);
        } else {
            el.value = val;
        }
        if (typeof el.dispatchEvent === 'function') {
            el.dispatchEvent(new Event('input', { bubbles: true }));
            el.dispatchEvent(new Event('change', { bubbles: true }));
        }
    });

    fields.forEach((el, idx) => {
        const type = String(el?.getAttribute?.('type') ?? el?.type ?? '').toLowerCase();
        if (SKIPPED_INPUT_TYPES.has(type)) return;
        const fieldKey =
            el?.getAttribute?.('name') ||
            el?.getAttribute?.('id') ||
            el?.getAttribute?.('placeholder') ||
            `field_${idx}`;
        if (SENSITIVE_FIELD_RE.test(fieldKey)) return;
        const savedVal = draftFields[fieldKey];
        if (!savedVal) return;
        // Never overwrite text the user already typed
        if (el.value && String(el.value).length > 0) return;
        setter(el, savedVal);
        restored += 1;
    });
    return restored;
}

