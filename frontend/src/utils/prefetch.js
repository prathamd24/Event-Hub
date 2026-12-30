/**
 * Connection-aware route chunk prefetching.
 * Skips prefetching when the user enables Data Saver or is on a slow (2g) link.
 */

const prefetched = new Set();

export function canPrefetch(connection = globalThis.navigator?.connection) {
    if (!connection) return true;
    if (connection.saveData === true) return false;
    const effective = String(connection.effectiveType || '').toLowerCase();
    if (effective === 'slow-2g' || effective === '2g') return false;
    return true;
}

const ROUTE_LOADERS = {
    '/events': () => import('../pages/EventsPage'),
    '/colleges': () => import('../pages/CollegesPage'),
    '/login': () => import('../pages/LoginPage'),
    '/register': () => import('../pages/RegisterPage'),
    '/search': () => import('../pages/SearchResultsPage'),
};

export function prefetchRoute(path, options = {}) {
    const connection = options.connection ?? globalThis.navigator?.connection;
    const loader = (options.loaders ?? ROUTE_LOADERS)[path];
    const cache = options.cache ?? prefetched;
    if (!loader || cache.has(path) || !canPrefetch(connection)) {
        return false;
    }
    cache.add(path);
    Promise.resolve(loader()).catch(() => {
        cache.delete(path);
    });
    return true;
}

