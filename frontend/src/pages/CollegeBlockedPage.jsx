import { useEffect, useState } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import {
    COLLEGE_STATUS_POLL_MS,
    getDashboardPathForRole,
    isCollegeStaffRole,
} from '../utils/collegeAccess';

const STATUS_CONFIGS = {
    PENDING: {
        icon: '⏳',
        iconBg: 'bg-amber-500/20 border-amber-500/30',
        title: 'College Application Under Review',
        subtitle: "Your college registration is currently pending review by the platform administrator.",
        detail: "You can browse public pages (Home, Colleges, Events) while waiting. Your dashboard will open automatically once approved.",
        color: 'text-amber-400',
        border: 'border-amber-500/30',
        actions: null,
    },
    REJECTED: {
        icon: '❌',
        iconBg: 'bg-red-500/20 border-red-500/30',
        title: 'College Application Rejected',
        subtitle: "Your college registration is currently rejected by the platform administrator.",
        detail: "Dashboard access is disabled. You can still browse public pages or submit a corrected college registration if you are the college administrator.",
        color: 'text-red-400',
        border: 'border-red-500/30',
        actions: (
            <Link
                to="/register-college"
                className="min-h-[44px] inline-flex items-center justify-center bg-blue-600 hover:bg-blue-500 text-white font-semibold px-6 py-3 rounded-xl transition-colors"
            >
                Register New College
            </Link>
        ),
    },
    SUSPENDED: {
        icon: '⚠️',
        iconBg: 'bg-orange-500/20 border-orange-500/30',
        title: 'College Account Suspended',
        subtitle: "Your college account is currently suspended by the platform administrator.",
        detail: "Dashboard access for the college admin and club coordinators is disabled. You can still browse public pages. Please contact the platform administrator to resolve this.",
        color: 'text-orange-400',
        border: 'border-orange-500/30',
        actions: null,
    },
};

export default function CollegeBlockedPage() {
    const navigate = useNavigate();
    const { user, loading, logout, refreshUserStatus } = useAuth();
    const [checking, setChecking] = useState(true);
    const [serverStatus, setServerStatus] = useState(null);

    useEffect(() => {
        let active = true;

        const syncStatus = async () => {
            const latest = await refreshUserStatus();
            if (!active) return;
            setChecking(false);

            if (!latest) {
                setServerStatus(null);
                return;
            }

            if (isCollegeStaffRole(latest.role)) {
                setServerStatus(latest.collegeStatus || null);
                if (!latest.collegeBlocked && latest.collegeStatus === 'APPROVED') {
                    navigate(getDashboardPathForRole(latest.role), { replace: true });
                }
            } else {
                navigate('/', { replace: true });
            }
        };

        if (!loading) {
            if (!user) {
                setChecking(false);
            } else {
                syncStatus();
            }
        }

        const interval = setInterval(() => {
            if (document.visibilityState === 'visible' && user) {
                syncStatus();
            }
        }, COLLEGE_STATUS_POLL_MS);

        const handleFocus = () => {
            if (document.visibilityState === 'visible' && user) {
                syncStatus();
            }
        };
        window.addEventListener('focus', handleFocus);
        document.addEventListener('visibilitychange', handleFocus);

        return () => {
            active = false;
            clearInterval(interval);
            window.removeEventListener('focus', handleFocus);
            document.removeEventListener('visibilitychange', handleFocus);
        };
    }, [loading, user?.id, refreshUserStatus, navigate]);

    if (loading || (user && checking && !serverStatus)) {
        return (
            <div className="min-h-[60vh] flex items-center justify-center p-6">
                <p className="text-slate-400 text-sm animate-pulse">Checking your college status with the server...</p>
            </div>
        );
    }

    if (!user) {
        return (
            <div className="min-h-[60vh] flex items-center justify-center p-4">
                <div className="max-w-md w-full bg-[#1e293b] border border-white/10 rounded-2xl p-8 text-center shadow-2xl space-y-4">
                    <h1 className="text-xl font-bold text-white">Sign in to check your college status</h1>
                    <p className="text-slate-400 text-sm">
                        We always display your college status directly from the server.
                    </p>
                    <div className="flex flex-col gap-3">
                        <Link
                            to="/login/admin"
                            className="min-h-[44px] inline-flex items-center justify-center bg-indigo-600 hover:bg-indigo-500 text-white font-semibold px-6 py-3 rounded-xl transition-colors"
                        >
                            Go to Staff Login
                        </Link>
                        <Link
                            to="/"
                            className="min-h-[44px] inline-flex items-center justify-center text-sm text-slate-300 hover:text-white transition-colors"
                        >
                            Browse Home
                        </Link>
                    </div>
                </div>
            </div>
        );
    }

    const effectiveStatus = serverStatus || user.collegeStatus;
    const config = STATUS_CONFIGS[effectiveStatus];

    if (!config) {
        return (
            <div className="min-h-[60vh] flex items-center justify-center p-4">
                <div className="max-w-md w-full bg-[#1e293b] border border-white/10 rounded-2xl p-8 text-center shadow-2xl space-y-4">
                    <h1 className="text-xl font-bold text-white">Status unavailable</h1>
                    <p className="text-slate-400 text-sm">
                        We could not confirm your college status right now. Please try again.
                    </p>
                    <button
                        type="button"
                        onClick={() => refreshUserStatus()}
                        className="min-h-[44px] w-full bg-indigo-600 hover:bg-indigo-500 text-white font-semibold px-6 py-3 rounded-xl transition-colors"
                    >
                        Check Status Again
                    </button>
                </div>
            </div>
        );
    }

    return (
        <div className="min-h-[60vh] flex items-center justify-center p-4">
            <div className={`max-w-md w-full bg-[#1e293b] border ${config.border} rounded-2xl p-8 sm:p-10 text-center shadow-2xl`}>
                <div className={`w-20 h-20 mx-auto rounded-full ${config.iconBg} border flex items-center justify-center text-4xl mb-6`}>
                    {config.icon}
                </div>
                <p className="text-[11px] font-bold uppercase tracking-widest text-slate-400 mb-2">
                    Status: {effectiveStatus}
                </p>
                <h1 className={`text-2xl font-bold ${config.color} mb-3`}>{config.title}</h1>
                <p className="text-slate-300 mb-3 font-medium">{config.subtitle}</p>
                <p className="text-slate-400 text-sm mb-8">{config.detail}</p>

                <div className="flex flex-col gap-3 items-center">
                    {config.actions}
                    <div className="flex flex-wrap justify-center gap-2 w-full">
                        <Link
                            to="/"
                            className="min-h-[44px] inline-flex items-center justify-center px-4 py-2 rounded-xl bg-white/5 hover:bg-white/10 text-slate-200 text-sm font-semibold border border-white/10 transition-colors"
                        >
                            Home
                        </Link>
                        <Link
                            to="/colleges"
                            className="min-h-[44px] inline-flex items-center justify-center px-4 py-2 rounded-xl bg-white/5 hover:bg-white/10 text-slate-200 text-sm font-semibold border border-white/10 transition-colors"
                        >
                            Colleges
                        </Link>
                        <Link
                            to="/events"
                            className="min-h-[44px] inline-flex items-center justify-center px-4 py-2 rounded-xl bg-white/5 hover:bg-white/10 text-slate-200 text-sm font-semibold border border-white/10 transition-colors"
                        >
                            Events
                        </Link>
                    </div>
                    <button
                        type="button"
                        onClick={async () => {
                            if (logout) await logout();
                            navigate('/login');
                        }}
                        className="min-h-[44px] px-4 text-sm text-slate-400 hover:text-white transition-colors mt-1"
                    >
                        Log out
                    </button>
                </div>
            </div>
        </div>
    );
}
