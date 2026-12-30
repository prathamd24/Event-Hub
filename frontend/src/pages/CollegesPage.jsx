import { useState, useEffect } from 'react';
import api from '../services/api';
import CollegeCard from '../components/CollegeCard';
import { CollegeGridSkeleton } from '../components/Skeleton';
import EmptyState from '../components/EmptyState';
import { useDebouncedValue } from '../hooks/useDebouncedValue';

const CollegesPage = () => {
    const [colleges, setColleges] = useState([]);
    const [search, setSearch] = useState('');
    const debouncedSearch = useDebouncedValue(search, 300);
    const [loading, setLoading] = useState(true);
    const [loadingMore, setLoadingMore] = useState(false);
    const [page, setPage] = useState(1);
    const [totalPages, setTotalPages] = useState(1);
    const [totalCount, setTotalCount] = useState(0);

    const fetchColleges = async (nextPage = 1, query = '', append = false, signal) => {
        if (append) setLoadingMore(true);
        else setLoading(true);
        try {
            const params = new URLSearchParams({ page: String(nextPage), per_page: '20' });
            if (query.trim()) params.set('q', query.trim());
            const res = await api.get(`/api/public/colleges?${params.toString()}`, { signal });
            const items = Array.isArray(res.data) ? res.data : [];
            setColleges(prev => (append ? [...prev, ...items] : items));
            setPage(Number(res.headers['x-page'] || nextPage));
            setTotalPages(Number(res.headers['x-total-pages'] || 1));
            setTotalCount(Number(res.headers['x-total-count'] ?? items.length));
        } catch (err) {
            if (err.name === 'CanceledError' || err.name === 'AbortError' || err.code === 'ERR_CANCELED') return;
        } finally {
            setLoading(false);
            setLoadingMore(false);
        }
    };

    useEffect(() => {
        const controller = new AbortController();
        fetchColleges(1, debouncedSearch, false, controller.signal);
        return () => controller.abort();
    }, [debouncedSearch]);

    const filtered = colleges;

    return (
        <div className="min-h-screen bg-slate-900 p-4 sm:p-8">
            <h1 className="text-3xl font-bold text-white mb-2">Browse Colleges</h1>
            <p className="text-slate-400 mb-6">{totalCount} colleges matching</p>

            <input
                type="text"
                placeholder="Search colleges by name or location..."
                value={search}
                onChange={e => setSearch(e.target.value)}
                className="w-full min-h-[44px] bg-slate-800 text-white border border-slate-600 rounded-xl px-4 py-3 mb-8 focus:outline-none focus:border-indigo-500"
            />

            {loading ? (
                <CollegeGridSkeleton count={6} />
            ) : filtered.length === 0 ? (
                <EmptyState
                    icon="🏫"
                    title="No colleges found"
                    description={search ? 'Try a different college name or city.' : 'Approved colleges will appear here.'}
                    actionLabel={search ? 'Clear Search' : 'Register a College'}
                    onAction={search ? () => setSearch('') : undefined}
                    actionTo={search ? undefined : '/register-college'}
                />
            ) : (
                <>
                    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
                        {filtered.map(c => <CollegeCard key={c.id} college={c} />)}
                    </div>
                    {page < totalPages && (
                        <div className="mt-10 text-center">
                            <button
                                type="button"
                                disabled={loadingMore}
                                onClick={() => fetchColleges(page + 1, debouncedSearch, true)}
                                className="min-h-[44px] px-8 py-3 rounded-xl bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white font-bold transition-colors"
                            >
                                {loadingMore ? 'Loading...' : `Load More (${filtered.length} of ${totalCount})`}
                            </button>
                        </div>
                    )}
                </>
            )}
        </div>
    );
};

export default CollegesPage;
