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

    useEffect(() => {
        api.get('/api/public/colleges')
            .then(res => setColleges(res.data))
            .finally(() => setLoading(false));
    }, []);

    const filtered = colleges.filter(c =>
        c.name.toLowerCase().includes(debouncedSearch.toLowerCase()) ||
        c.location?.toLowerCase().includes(debouncedSearch.toLowerCase())
    );

    return (
        <div className="min-h-screen bg-slate-900 p-4 sm:p-8">
            <h1 className="text-3xl font-bold text-white mb-2">Browse Colleges</h1>
            <p className="text-slate-400 mb-6">{colleges.length} colleges on the platform</p>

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
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
                    {filtered.map(c => <CollegeCard key={c.id} college={c} />)}
                </div>
            )}
        </div>
    );
};

export default CollegesPage;
