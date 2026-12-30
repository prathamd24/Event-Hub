import axios from 'axios';
import { auth } from '../firebase';
import { BACKEND_URL } from '../config';
import { isStaffDashboardPath } from '../utils/collegeAccess';

const api = axios.create({
    baseURL: BACKEND_URL,
    timeout: 15000,
    headers: {
        'Content-Type': 'application/json',
    },
});

api.interceptors.request.use(async (config) => {
    if (auth.currentUser) {
        try {
            const token = await auth.currentUser.getIdToken();
            config.headers.Authorization = `Bearer ${token}`;
        } catch (error) {
            console.error('Error fetching Firebase token:', error);
        }
    }
    return config;
});

api.interceptors.response.use(
    (response) => response,
    async (error) => {
        if (error.code === 'ECONNABORTED' || /timeout/i.test(error.message || '')) {
            error.userMessage = 'The server took too long to respond. Please try again in a moment.';
        } else if (error.response?.status === 429) {
            const retryAfter = error.response.headers?.['retry-after'];
            error.userMessage = retryAfter
                ? `Too many requests. Please wait ${retryAfter}s and try again.`
                : 'Too many requests. Please slow down and try again shortly.';
        }
        if (error.response?.status === 401) {
            // Don't auto-redirect if we are just checking identity or registering
            if (!error.config.url.includes('/api/auth/me') && !error.config.url.includes('/api/auth/register')) {
                await auth.signOut();
                if (window.location.pathname !== '/login') {
                    window.location.href = '/login';
                }
            }
        } else if (error.response?.status === 403 && error.response.data?.blocked) {
            // Only redirect when actively on a staff dashboard — never loop on /college-blocked
            // and never pull users off public pages (Home, Colleges, Events, Search, etc.).
            if (isStaffDashboardPath(window.location.pathname)) {
                window.location.href = '/college-blocked';
            }
        }
        return Promise.reject(error);
    }
);

export default api;
