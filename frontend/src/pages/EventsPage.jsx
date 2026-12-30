import { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import api from '../services/api';
import { useAuth } from '../context/AuthContext';
import { useDebouncedValue } from '../hooks/useDebouncedValue';
import EventCard from '../components/EventCard';
import { EventGridSkeleton } from '../components/Skeleton';
import EmptyState from '../components/EmptyState';
import RegisterEventModal from '../components/modals/RegisterEventModal';
import TeamRegisterModal from '../components/modals/TeamRegisterModal';
import Footer from '../components/Footer';

export default function EventsPage() {
    const [events, setEvents] = useState([]);
    const [loading, setLoading] = useState(true);
    const [categories, setCategories] = useState(['Technical', 'Sports', 'Cultural', 'Literary', 'Management', 'Alumni']);
    const [search, setSearch] = useState('');
    const debouncedSearch = useDebouncedValue(search, 300);
    const [category, setCategory] = useState('');
    const [myRegistrations, setMyRegistrations] = useState([]);
    const [selectedEvent, setSelectedEvent] = useState(null);
    const [showTeamModal, setShowTeamModal] = useState(false);
    const [page, setPage] = useState(1);
    const [totalPages, setTotalPages] = useState(1);
    const [totalPublicCount, setTotalPublicCount] = useState(0);
    const [loadingMore, setLoadingMore] = useState(false);
    const { user, loading: authLoading } = useAuth();

    const loadPublicPage = async (nextPage = 1, append = false) => {
        const params = new URLSearchParams({ page: String(nextPage), per_page: '20' });
        if (debouncedSearch.trim()) params.set('q', debouncedSearch.trim());
        if (category) params.set('category', category);
        const res = await api.get(`/api/public/events?${params.toString()}`);
        const pageItems = Array.isArray(res.data) ? res.data : (res.data.events || []);
        setPage(Number(res.headers['x-page'] || nextPage));
        setTotalPages(Number(res.headers['x-total-pages'] || 1));
        setTotalPublicCount(Number(res.headers['x-total-count'] ?? pageItems.length));
        return pageItems;
    };

    const handleLoadMore = async () => {
        setLoadingMore(true);
        try {
            const more = await loadPublicPage(page + 1, true);
            setEvents(prev => [...prev, ...more.filter(e => !prev.some(p => p.id === e.id))]);
        } catch (e) {
            console.error('Load more events failed:', e);
        } finally {
            setLoadingMore(false);
        }
    };

    useEffect(() => {
        const fetchEvents = async () => {
            setLoading(true);
            try {
                const allEvents = await loadPublicPage(1, false);

                // If logged in as student, also get their college intra events
                // Get student's registrations if logged in
                if (user && user.role === "STUDENT") {
                    try {
                        const endpoint = user ? "/api/student/events" : "/api/public/events";
                        const { data: regData } = await api.get(endpoint);
                        setMyRegistrations(regData.registrations || []);

                        if (user.collegeId) {
                            try {
                                const { data: studentData } = await api.get("/api/student/events");
                                const studentEvents = Array.isArray(studentData)
                                    ? studentData
                                    : (studentData.events || []);
                                
                                // Merge and deduplicate by event id
                                const merged = [
                                    ...studentEvents,
                                    ...allEvents.filter(e => 
                                        !studentEvents.some(se => se.id === e.id)
                                    )
                                ];
                                const now = new Date();
                                const upcoming = merged.filter(e => {
                                    if (!["UPCOMING", "ONGOING"].includes(e.status)) return false;
                                    const endStr = e.endDate || e.eventDate;
                                    const endDateTime = new Date(`${endStr}T${e.endTime || '23:59:59'}`);
                                    return endDateTime > now;
                                });
                                
                                const uniqueCats = Array.from(new Set(merged.map(e => e.category).filter(Boolean)));
                                if (uniqueCats.length > 0) {
                                    const defaults = ['Technical', 'Sports', 'Cultural', 'Literary', 'Management', 'Alumni'];
                                    setCategories(Array.from(new Set([...defaults, ...uniqueCats])));
                                }
                                
                                setEvents(upcoming);
                            } catch {
                                const upcoming = allEvents.filter(e => ["UPCOMING", "ONGOING"].includes(e.status));
                                setEvents(upcoming);
                            }
                        } else {
                            const now = new Date();
                            const upcoming = allEvents.filter(e => {
                                if (!["UPCOMING", "ONGOING"].includes(e.status)) return false;
                                const endStr = e.endDate || e.eventDate;
                                const endDateTime = new Date(`${endStr}T${e.endTime || '23:59:59'}`);
                                return endDateTime > now;
                            });
                            setEvents(upcoming);
                        }
                    } catch {
                    const now = new Date();
                    const upcoming = allEvents.filter(e => {
                        if (!["UPCOMING", "ONGOING"].includes(e.status)) return false;
                        const endStr = e.endDate || e.eventDate;
                        const endDateTime = new Date(`${endStr}T${e.endTime || '23:59:59'}`);
                        return endDateTime > now;
                    });
                    setEvents(upcoming);
                    }
                } else {
                    const now = new Date();
                    const upcoming = allEvents.filter(e => {
                        if (!["UPCOMING", "ONGOING"].includes(e.status)) return false;
                        const endStr = e.endDate || e.eventDate;
                        const endDateTime = new Date(`${endStr}T${e.endTime || '23:59:59'}`);
                        return endDateTime > now;
                    });
                    setEvents(upcoming);
                }
            } catch (e) {
                console.error("Events page fetch error:", e);
                setEvents([]);
            } finally {
                setLoading(false);
            }
        };

        if (!authLoading) {
            fetchEvents();
            // Re-fetch every 5 minutes to pick up status changes
            const interval = setInterval(fetchEvents, 5 * 60 * 1000);
            return () => clearInterval(interval);
        }
    }, [user, authLoading, debouncedSearch, category]);

    const filtered = events.filter(e => {
        const q = debouncedSearch.toLowerCase();
        const matchSearch = e.title.toLowerCase().includes(q) ||
            (e.venue || '').toLowerCase().includes(q) ||
            (e.collegeName || '').toLowerCase().includes(q);
        const matchCategory = !category || e.category === category;
        return matchSearch && matchCategory;
    });

    return (
        <div className="space-y-12 pb-12 pt-12 relative min-h-screen">
            {/* Ambient Background Glow */}
            <div className="absolute top-0 right-0 w-full max-w-2xl h-96 bg-purple-500/10 rounded-full blur-[120px] pointer-events-none -z-10" />

            <div className="text-center py-12 relative">
                <div className="inline-block relative mb-4">
                    <span className="absolute inset-0 bg-purple-500 blur-2xl opacity-20" />
                    <span className="relative text-xs font-bold tracking-widest text-purple-300 uppercase px-4 py-1.5 rounded-full border border-purple-500/30 bg-purple-500/10 backdrop-blur-md">
                        Explore
                    </span>
                </div>
                <h1 className="text-5xl md:text-6xl font-display font-bold text-white mb-6 tracking-tight">
                    Browse <span className="text-transparent bg-clip-text bg-gradient-to-r from-purple-400 to-indigo-400">Events</span>
                </h1>
                <p className="text-slate-400 font-body text-xl max-w-xl mx-auto">Discover upcoming events across all colleges. Join clubs, compete, and learn.</p>
            </div>

            {/* Glassmorphic Filter Bar */}
            <div className="max-w-4xl mx-auto bg-[#0f172a]/60 backdrop-blur-xl border border-white/10 rounded-2xl p-4 shadow-2xl relative z-20">
                <div className="flex flex-col sm:flex-row gap-4">
                    <div className="relative flex-1 group">
                        <div className="absolute inset-0 bg-gradient-to-r from-indigo-500 to-purple-500 rounded-xl blur opacity-0 group-hover:opacity-20 transition-opacity duration-300" />
                        <div className="relative flex items-center bg-white/5 border border-white/10 rounded-xl hover:border-indigo-500/50 focus-within:border-indigo-500/70 transition-all duration-300">
                            <span className="pl-4 pr-3 text-slate-400">
                                <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z"></path></svg>
                            </span>
                            <input
                                type="text"
                                placeholder="Search events by title, venue..."
                                value={search}
                                onChange={e => setSearch(e.target.value)}
                                className="w-full bg-transparent text-white placeholder-slate-500 outline-none py-3.5 pr-4 font-body"
                            />
                        </div>
                    </div>
                    {page < totalPages && (
                        <div className="mt-10 text-center">
                            <button
                                type="button"
                                disabled={loadingMore}
                                onClick={handleLoadMore}
                                className="min-h-[44px] px-8 py-3 rounded-xl bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white font-bold transition-colors"
                            >
                                {loadingMore ? 'Loading...' : `Load More Events (${filtered.length} of ${totalPublicCount})`}
                            </button>
                        </div>
                    )}
                </div>

                {/* Scope / Category Chips under the search bar */}
                <div className="flex gap-2 overflow-x-auto pb-1 -mx-4 px-4 scrollbar-none mt-3" style={{scrollbarWidth:"none"}}>
                    <button 
                        onClick={() => setCategory('')} 
                        className={`flex-shrink-0 flex items-center gap-1.5 px-4 py-2.5 rounded-full text-sm font-medium transition-all min-h-[44px] whitespace-nowrap ${!category ? "bg-indigo-600 text-white shadow-lg shadow-indigo-500/25" : "bg-slate-800 text-slate-400 border border-slate-700"}`}
                    >
                        <span>All Categories</span>
                    </button>
                    {categories.map(c => (
                        <button 
                            key={c}
                            onClick={() => setCategory(c)} 
                            className={`flex-shrink-0 flex items-center gap-1.5 px-4 py-2.5 rounded-full text-sm font-medium transition-all min-h-[44px] whitespace-nowrap ${category === c ? "bg-indigo-600 text-white shadow-lg shadow-indigo-500/25" : "bg-slate-800 text-slate-400 border border-slate-700"}`}
                        >
                            <span>{c}</span>
                        </button>
                    ))}
                </div>
            </div>

            {loading ? (
                <EventGridSkeleton count={6} />
            ) : filtered.length > 0 ? (
                <div className="relative">
                    <p className="text-indigo-300/80 font-bold uppercase tracking-widest text-sm mb-6 flex items-center gap-2">
                        <span className="w-2 h-2 rounded-full bg-indigo-500 animate-pulse"></span>
                        {filtered.length} event{filtered.length !== 1 ? 's' : ''} found
                    </p>
                    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-8">
                        {filtered.map(event => {
                            const registration = myRegistrations.find(r => r.event?.id === event.id);
                            return (
                                <EventCard 
                                    key={event.id} 
                                    event={event} 
                                    isRegistered={registration}
                                    onRegister={(e) => {
                                        const regType = (e.registrationType || 'INDIVIDUAL').toUpperCase();
                                        if (regType === 'TEAM') {
                                            setSelectedEvent(e);
                                            setShowTeamModal(true);
                                        } else {
                                            setSelectedEvent(e);
                                            setShowTeamModal(false);
                                        }
                                    }}
                                />
                            );
                        })}
                    </div>
                    {page < totalPages && (
                        <div className="mt-10 text-center">
                            <button
                                type="button"
                                disabled={loadingMore}
                                onClick={handleLoadMore}
                                className="min-h-[44px] px-8 py-3 rounded-xl bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white font-bold transition-colors"
                            >
                                {loadingMore ? 'Loading...' : `Load More Events (${filtered.length} of ${totalPublicCount})`}
                            </button>
                        </div>
                    )}
                </div>
            ) : (
                <EmptyState
                    icon="🔭"
                    title="No events found"
                    description={search || category ? 'No events match your current filters.' : 'Upcoming campus events will appear here.'}
                    actionLabel={search || category ? 'Clear Filters' : 'Browse Colleges'}
                    onAction={search || category ? () => { setSearch(''); setCategory(''); } : undefined}
                    actionTo={search || category ? undefined : '/colleges'}
                />
            )}
            
            {/* Premium Footer */}
            <Footer />
            {/* Registration Modals */}
            {selectedEvent && !showTeamModal && (
                <RegisterEventModal
                    isOpen={!!selectedEvent && !showTeamModal}
                    onClose={() => setSelectedEvent(null)}
                    event={selectedEvent}
                    onSuccess={(data) => {
                        setMyRegistrations(prev => [...prev, data.registration]);
                    }}
                />
            )}
            {selectedEvent && showTeamModal && (
                <TeamRegisterModal
                    isOpen={!!selectedEvent && showTeamModal}
                    onClose={() => {
                        setSelectedEvent(null);
                        setShowTeamModal(false);
                    }}
                    event={selectedEvent}
                    onSuccess={(data) => {
                        setMyRegistrations(prev => [...prev, { event: selectedEvent, status: 'PENDING', isTeam: true }]);
                    }}
                />
            )}
        </div>
    );
}
