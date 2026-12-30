export const CHUNK_RELOAD_PREFIX = 'eh_chunk_reload:';

const CHUNK_ERROR_PATTERNS = [
    /ChunkLoadError/i,
    /Failed to fetch dynamically imported module/i,
    /Importing a module script failed/i,
    /Loading chunk [\w-]+ failed/i,
    /Loading CSS chunk/i,
    /error loading dynamically imported module/i,
    /Unable to preload CSS/i,
];

export function isChunkLoadError(error) {
    if (!error) return false;
    if (error.name === 'ChunkLoadError') return true;
    const message = typeof error === 'string' ? error : String(error.message || '');
    return CHUNK_ERROR_PATTERNS.some((pattern) => pattern.test(message));
}

export function getReloadFlagKey(pathname) {
    return `${CHUNK_RELOAD_PREFIX}${pathname || '/'}`;
}

function getDefaultStorage() {
    try {
        return typeof window !== 'undefined' ? window.sessionStorage : null;
    } catch {
        return null;
    }
}

function getDefaultPathname() {
    try {
        return typeof window !== 'undefined' ? window.location.pathname : '/';
    } catch {
        return '/';
    }
}

function getDefaultReload() {
    return () => {
        if (typeof window !== 'undefined' && typeof window.location?.reload === 'function') {
            window.location.reload();
        }
    };
}

export function clearChunkReloadFlag(options = {}) {
    const storage = options.storage !== undefined ? options.storage : getDefaultStorage();
    const pathname = options.pathname !== undefined ? options.pathname : getDefaultPathname();
    if (!storage) return;
    try {
        storage.removeItem(getReloadFlagKey(pathname));
    } catch {
        // Ignore storage errors (private mode / blocked storage)
    }
}

/**
 * Wraps a dynamic import() so that if a chunk fails to load after a new deploy,
 * the browser reloads once to pick up the updated index.html and asset hashes.
 * A sessionStorage flag prevents infinite reload loops; if it still fails after
 * reloading once, the error is rethrown so ErrorBoundary shows a Refresh button.
 */
export async function lazyLoadWithRetry(importer, options = {}) {
    const storage = options.storage !== undefined ? options.storage : getDefaultStorage();
    const pathname = options.pathname !== undefined ? options.pathname : getDefaultPathname();
    const reload = options.reload !== undefined ? options.reload : getDefaultReload();
    const key = getReloadFlagKey(pathname);

    try {
        const mod = await importer();
        clearChunkReloadFlag({ storage, pathname });
        return mod;
    } catch (error) {
        if (!isChunkLoadError(error)) {
            throw error;
        }

        // Without persistent sessionStorage we can't guard against reload loops,
        // so surface the Refresh button instead of risking an infinite reload.
        if (!storage) {
            throw error;
        }

        let alreadyRetried = false;
        try {
            alreadyRetried = storage.getItem(key) === '1';
            if (!alreadyRetried) {
                storage.setItem(key, '1');
            }
        } catch {
            throw error;
        }

        if (alreadyRetried) {
            throw error;
        }

        reload();
        // Hold Suspense fallback while the browser reloads the page.
        return new Promise(() => {});
    }
}
