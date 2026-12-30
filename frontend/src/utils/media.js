import api from '../services/api';
import { BACKEND_URL } from '../config';

/**
 * Resolve a stored media path to a full URL without double-prefixing
 * absolute Cloudinary HTTPS URLs.
 */
export function resolveMediaUrl(path) {
    if (!path) return '';
    if (path.startsWith('http://') || path.startsWith('https://') || path.startsWith('blob:') || path.startsWith('data:')) {
        return path;
    }
    return `${BACKEND_URL}${path.startsWith('/') ? '' : '/'}${path}`;
}

/**
 * Fetch a private payment proof screenshot using the authenticated Axios client
 * (sends the Firebase Bearer token) and return a temporary Blob object URL.
 * Call URL.revokeObjectURL(url) when closing the preview modal.
 */
export async function fetchPrivatePaymentProof(endpointPath) {
    const res = await api.get(endpointPath, { responseType: 'blob' });
    return URL.createObjectURL(res.data);
}
