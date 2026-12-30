import { useCallback } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { useIdleLogout } from '../hooks/useIdleLogout';
import { toast } from './Toast';

export default function IdleGuard() {
    const { user, logout } = useAuth();
    const { pathname } = useLocation();
    const navigate = useNavigate();

    const handleIdleLogout = useCallback(async ({ draftSaved }) => {
        try {
            await logout();
        } finally {
            toast(
                draftSaved
                    ? 'Signed out after inactivity. Your draft was saved in this tab.'
                    : 'Signed out after inactivity for your security.',
                'info'
            );
            navigate('/login?reason=idle');
        }
    }, [logout, navigate]);

    const { warningSeconds, staySignedIn } = useIdleLogout({
        enabled: !!user,
        pathname,
        role: user?.role || '',
        onIdleLogout: handleIdleLogout,
    });

    if (warningSeconds === null) return null;

    return (
        <div
            role="alert"
            aria-live="assertive"
            className="fixed bottom-4 left-4 right-4 sm:left-auto sm:right-4 z-[120] max-w-sm bg-slate-900/95 backdrop-blur-xl border border-amber-500/40 rounded-2xl p-4 shadow-2xl flex items-center justify-between gap-4"
        >
            <div>
                <p className="text-amber-300 text-xs font-bold uppercase tracking-wider">Still there?</p>
                <p className="text-slate-200 text-sm mt-0.5">
                    Signing out in <span className="font-bold">{warningSeconds}s</span> (drafts will be saved).
                </p>
            </div>
            <button
                type="button"
                onClick={staySignedIn}
                className="min-h-[44px] px-4 py-2 rounded-xl bg-amber-500 hover:bg-amber-400 text-slate-950 text-xs font-black uppercase tracking-wider whitespace-nowrap transition-colors"
            >
                Stay Signed In
            </button>
        </div>
    );
}

