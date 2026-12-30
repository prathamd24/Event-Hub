import api from '../services/api';

let remoteFlags = {};

/**
 * Load public boolean feature flags from the backend (safe fallback: all off).
 */
export async function loadPublicFlags() {
    try {
        const res = await api.get('/api/public/flags');
        if (res.data && typeof res.data === 'object') {
            remoteFlags = res.data;
        }
    } catch {
        // Default OFF if flags endpoint is unreachable
    }
    return remoteFlags;
}

/**
 * Check whether a feature flag is enabled. Defaults to false (ship dark).
 */
export function isFeatureEnabled(name) {
    const envVal = import.meta.env[`VITE_FLAG_${name.toUpperCase()}`];
    if (envVal !== undefined) {
        return ['1', 'true', 'yes', 'on'].includes(String(envVal).toLowerCase());
    }
    return remoteFlags[name] === true;
}

