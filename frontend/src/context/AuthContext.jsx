import { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { onAuthStateChanged, signOut } from 'firebase/auth';
import { auth } from '../firebase';
import api from '../services/api';
import { getSavedTheme, resolveInitialTheme, saveThemePreference } from '../utils/theme';
import { COLLEGE_STATUS_POLL_MS, isCollegeStaffRole } from '../utils/collegeAccess';

const AuthContext = createContext();

export const AuthProvider = ({ children }) => {
    const [user, setUser] = useState(null);
    const [scClub, setScClub] = useState(null);
    const [loading, setLoading] = useState(true);
    const [theme, setTheme] = useState(() => resolveInitialTheme());

    const checkSCStatus = async () => {
        try {
            const res = await api.get('/api/sc/my-club');
            setScClub(res.data.club);
        } catch (e) {
            setScClub(null);
        }
    };

    const refreshUserStatus = useCallback(async () => {
        if (!auth.currentUser) return null;
        if (sessionStorage.getItem('registration_in_progress') === 'true') return null;
        try {
            const res = await api.get('/api/auth/me');
            const userData = res.data;
            setUser(userData);
            if (userData.role === 'STUDENT') await checkSCStatus();
            else setScClub(null);
            return userData;
        } catch (error) {
            if (error.response?.status === 404 || error.response?.status === 401) {
                try { await signOut(auth); } catch (_) {}
                setUser(null);
                setScClub(null);
            }
            return null;
        }
    }, []);

    useEffect(() => {
        const unsubscribe = onAuthStateChanged(auth, async (firebaseUser) => {
            if (firebaseUser) {
                // If a registration is in progress, skip fetching — the user doesn't exist in our DB yet.
                if (sessionStorage.getItem('registration_in_progress') === 'true') {
                    console.log('[AuthContext] Registration in progress — skipping /api/auth/me');
                    setLoading(false);
                    return;
                }
                await refreshUserStatus();
            } else {
                setUser(null);
                setScClub(null);
            }
            setLoading(false);
        });
        return () => unsubscribe();
    }, [refreshUserStatus]);

    // Periodically re-check college status (every 20s and on tab focus) for CA / CC
    // so approvals open the dashboard and rejections/suspensions lock it immediately.
    useEffect(() => {
        if (!user || !isCollegeStaffRole(user.role)) return undefined;

        const checkNow = () => {
            if (document.visibilityState === 'visible') {
                refreshUserStatus();
            }
        };

        const interval = setInterval(checkNow, COLLEGE_STATUS_POLL_MS);
        window.addEventListener('focus', checkNow);
        document.addEventListener('visibilitychange', checkNow);

        return () => {
            clearInterval(interval);
            window.removeEventListener('focus', checkNow);
            document.removeEventListener('visibilitychange', checkNow);
        };
    }, [user?.id, user?.role, refreshUserStatus]);

    useEffect(() => {
        document.documentElement.setAttribute('data-theme', theme);
        document.documentElement.style.colorScheme = theme;
        document.documentElement.style.backgroundColor = theme === 'light' ? '#f8fafc' : '#0f172a';
    }, [theme]);

    useEffect(() => {
        if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') return undefined;
        const mql = window.matchMedia('(prefers-color-scheme: light)');
        const handleChange = (e) => {
            if (!getSavedTheme()) {
                setTheme(e.matches ? 'light' : 'dark');
            }
        };
        mql.addEventListener?.('change', handleChange);
        return () => mql.removeEventListener?.('change', handleChange);
    }, []);

    const toggleTheme = () => {
        setTheme((prev) => {
            const next = prev === 'dark' ? 'light' : 'dark';
            saveThemePreference(next);
            return next;
        });
    };

    const logout = async () => {
        await signOut(auth);
        setUser(null);
        setScClub(null);
    };

    return (
        <AuthContext.Provider value={{ user, scClub, checkSCStatus, refreshUserStatus, setUser, logout, loading, theme, toggleTheme }}>
            {children}
        </AuthContext.Provider>
    );
};

export const useAuth = () => useContext(AuthContext);
