import { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import api from '../services/api';
import { useAuth } from '../context/AuthContext';
import { NotificationSkeleton } from '../components/Skeleton';
import EmptyState from '../components/EmptyState';
import { toast } from '../components/Toast';
import { scheduleUndoableAction, DEFAULT_UNDO_DELAY_MS } from '../utils/undoAction';

export default function NotificationsPage() {
    const { user } = useAuth();
    const [notifications, setNotifications] = useState([]);
    const [loading, setLoading] = useState(true);
    const [loadingMore, setLoadingMore] = useState(false);
    const [page, setPage] = useState(1);
    const [totalPages, setTotalPages] = useState(1);
    const [filter, setFilter] = useState('ALL'); // ALL, UNREAD, READ

    const fetchNotifications = async (nextPage = 1, append = false) => {
        if (append) setLoadingMore(true);
        try {
            const res = await api.get(`/api/notifications?page=${nextPage}&per_page=50`);
            const items = res.data.notifications || [];
            setNotifications(prev => (append ? [...prev, ...items] : items));
            setPage(Number(res.headers['x-page'] || nextPage));
            setTotalPages(Number(res.headers['x-total-pages'] || 1));
        } catch (err) {
            console.error('Error fetching notifications:', err);
        } finally {
            setLoading(false);
            setLoadingMore(false);
        }
    };

    useEffect(() => {
        if (user) {
            fetchNotifications();
        }
    }, [user]);

    const markAsRead = async (id) => {
        const previous = notifications;
        setNotifications(prev => prev.map(n => n.id === id ? { ...n, isRead: true } : n));
        try {
            await api.post(`/api/notifications/${id}/read`);
        } catch (err) {
            setNotifications(previous);
            toast(err.userMessage || 'Could not mark notification as read. Reverted.', 'error');
        }
    };

    const markAllRead = async () => {
        const previous = notifications;
        setNotifications(prev => prev.map(n => ({ ...n, isRead: true })));
        try {
            await api.post('/api/notifications/read-all');
        } catch (err) {
            setNotifications(previous);
            toast(err.userMessage || 'Could not mark all notifications as read. Reverted.', 'error');
        }
    };

    const deleteNotification = (id, e) => {
        e.preventDefault();
        e.stopPropagation();
        const index = notifications.findIndex(n => n.id === id);
        if (index === -1) return;
        const removed = notifications[index];

        setNotifications(prev => prev.filter(n => n.id !== id));

        const restore = () => {
            setNotifications(prev => {
                if (prev.some(n => n.id === removed.id)) return prev;
                const next = [...prev];
                next.splice(Math.min(index, next.length), 0, removed);
                return next;
            });
        };

        const action = scheduleUndoableAction({
            delayMs: DEFAULT_UNDO_DELAY_MS,
            onCommit: () => api.delete(`/api/notifications/${id}`),
            onUndo: restore,
            onCommitError: (err) => {
                restore();
                toast(err.userMessage || 'Could not delete notification. Restored.', 'error');
            },
        });

        toast('Notification deleted', {
            type: 'info',
            duration: DEFAULT_UNDO_DELAY_MS,
            actionLabel: 'Undo',
            onAction: () => action.cancel(),
        });
    };

    const filteredNotifications = notifications.filter(n => {
        if (filter === 'UNREAD') return !n.isRead;
        if (filter === 'READ') return n.isRead;
        return true;
    });

    if (loading) {
        return (
            <div className="max-w-4xl mx-auto py-8 px-4">
                <div className="h-9 w-56 bg-slate-800 rounded-lg mb-3 animate-pulse" />
                <div className="h-4 w-72 bg-slate-800/60 rounded mb-8 animate-pulse" />
                <div className="bg-slate-900/50 border border-white/5 rounded-3xl overflow-hidden">
                    <NotificationSkeleton count={5} />
                </div>
            </div>
        );
    }

    return (
        <div className="max-w-4xl mx-auto py-8 px-4 animate-fadeIn">
            <div className="flex items-center justify-between mb-8">
                <div>
                    <h1 className="text-3xl font-display font-black text-white">Notifications</h1>
                    <p className="text-slate-400 mt-2">Stay updated with your latest alerts and activity.</p>
                </div>
                <div className="flex items-center gap-4">
                    <select 
                        value={filter} 
                        onChange={(e) => setFilter(e.target.value)}
                        className="bg-slate-800 border border-slate-700 text-white text-xs font-bold uppercase tracking-widest rounded-xl px-3 py-2 outline-none focus:border-indigo-500 transition-colors"
                    >
                        <option value="ALL">All</option>
                        <option value="UNREAD">Unread</option>
                        <option value="READ">Read</option>
                    </select>
                    {notifications.some(n => !n.isRead) && (
                        <button 
                            onClick={markAllRead}
                            className="text-xs font-black uppercase tracking-widest text-indigo-400 hover:text-white bg-indigo-500/10 hover:bg-indigo-500/20 px-4 py-2 rounded-xl transition-all"
                        >
                            Mark all as read
                        </button>
                    )}
                </div>
            </div>

            <div className="bg-slate-900/50 backdrop-blur-xl border border-white/5 rounded-3xl overflow-hidden shadow-2xl">
                {filteredNotifications.length === 0 ? (
                    <div className="p-8">
                        <EmptyState
                            icon="📭"
                            title="No notifications found"
                            description={filter !== 'ALL' ? 'No notifications match this filter.' : "You're all caught up! Event updates and team invites will appear here."}
                            actionLabel={filter !== 'ALL' ? 'Show All Notifications' : 'Browse Events'}
                            onAction={filter !== 'ALL' ? () => setFilter('ALL') : undefined}
                            actionTo={filter !== 'ALL' ? undefined : '/events'}
                        />
                    </div>
                ) : (
                    <div className="divide-y divide-white/5">
                        {filteredNotifications.map(n => (
                            <Link
                                key={n.id}
                                to={n.link || '#'}
                                onClick={() => { if (!n.isRead) markAsRead(n.id); }}
                                className={`group flex gap-5 p-6 transition-all duration-300 hover:bg-white/[0.03] ${!n.isRead ? 'bg-indigo-500/5' : ''}`}
                            >
                                <div className="mt-1 flex-shrink-0">
                                    <div className={`w-12 h-12 rounded-2xl flex items-center justify-center text-xl border transition-all ${
                                        !n.isRead ? 'bg-indigo-500/20 border-indigo-500/30 shadow-lg shadow-indigo-500/20' : 'bg-slate-800 border-white/5 group-hover:bg-slate-700'
                                    }`}>
                                        {n.type === 'EVENT_OFFER' ? '🎁' : 
                                         n.type === 'OFFER_ACCEPTED' ? '✅' :
                                         n.type === 'NEW_REGISTRATION' ? '✍️' : 
                                         n.type === 'BROADCAST' ? '📢' : '🔔'}
                                    </div>
                                </div>
                                <div className="flex-1 min-w-0">
                                    <div className="flex items-start justify-between gap-4 mb-2">
                                        <h4 className={`text-base font-bold ${!n.isRead ? 'text-white' : 'text-slate-300'} group-hover:text-indigo-400 transition-colors`}>
                                            {n.title}
                                        </h4>
                                        <span className="text-xs text-slate-500 font-bold uppercase tracking-widest flex-shrink-0 whitespace-nowrap mt-1">
                                            {new Date(n.createdAt).toLocaleDateString(undefined, {
                                                month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit'
                                            })}
                                        </span>
                                    </div>
                                    <p className={`text-sm leading-relaxed ${!n.isRead ? 'text-slate-300' : 'text-slate-500'}`}>
                                        {n.message}
                                    </p>
                                </div>
                                {!n.isRead && (
                                    <div className="flex items-center justify-center flex-shrink-0">
                                        <div className="w-2.5 h-2.5 rounded-full bg-indigo-500 shadow-[0_0_10px_rgba(99,102,241,0.6)]" />
                                    </div>
                                )}
                                <div className="flex items-center justify-center flex-shrink-0 opacity-100 sm:opacity-0 sm:group-hover:opacity-100 transition-opacity pl-2">
                                    <button 
                                        onClick={(e) => deleteNotification(n.id, e)}
                                        className="min-w-[44px] min-h-[44px] flex items-center justify-center text-slate-500 hover:text-rose-400 p-2 rounded-lg hover:bg-rose-500/10 transition-colors"
                                        title="Delete notification"
                                        aria-label="Delete notification"
                                    >
                                        🗑️
                                    </button>
                                </div>
                            </Link>
                        ))}
                    </div>
                )}
                {page < totalPages && (
                    <div className="p-6 text-center border-t border-white/5">
                        <button
                            type="button"
                            disabled={loadingMore}
                            onClick={() => fetchNotifications(page + 1, true)}
                            className="min-h-[44px] px-6 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white text-sm font-bold transition-colors"
                        >
                            {loadingMore ? 'Loading...' : 'Load Older Notifications'}
                        </button>
                    </div>
                )}
            </div>
        </div>
    );
}
