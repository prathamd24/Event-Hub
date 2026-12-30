export function calcUploadPercent(progressEvent) {
    if (!progressEvent) return null;
    const { loaded, total } = progressEvent;
    if (typeof loaded !== 'number' || typeof total !== 'number' || total <= 0) {
        return null;
    }
    const pct = Math.round((loaded / total) * 100);
    return Math.max(0, Math.min(100, pct));
}

export function isCanceledUpload(error) {
    if (!error) return false;
    return error.code === 'ERR_CANCELED'
        || error.name === 'CanceledError'
        || error.name === 'AbortError';
}
