import { useState, useEffect } from 'react';

/**
 * Delays updating a value until the user stops typing for `delayMs` ms.
 * Keeps search/filter inputs snappy without triggering work on every keypress.
 */
export function useDebouncedValue(value, delayMs = 300) {
    const [debounced, setDebounced] = useState(value);

    useEffect(() => {
        const timer = setTimeout(() => setDebounced(value), delayMs);
        return () => clearTimeout(timer);
    }, [value, delayMs]);

    return debounced;
}
