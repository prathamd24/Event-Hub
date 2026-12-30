export function EventCardSkeleton() {
    return (
        <div
            aria-hidden="true"
            className="bg-[#1e293b]/40 border border-white/10 rounded-[2rem] overflow-hidden flex flex-col h-full animate-pulse"
        >
            <div className="h-56 bg-slate-800/80 w-full flex-shrink-0" />
            <div className="p-8 flex-1 flex flex-col gap-4">
                <div className="h-7 bg-slate-800 rounded-lg w-3/4" />
                <div className="h-4 bg-slate-800/70 rounded w-1/2" />
                <div className="grid grid-cols-2 gap-3 my-2">
                    <div className="h-16 bg-slate-800/60 rounded-2xl" />
                    <div className="h-16 bg-slate-800/60 rounded-2xl" />
                    <div className="col-span-2 h-16 bg-slate-800/60 rounded-2xl" />
                </div>
                <div className="h-2 bg-slate-800 rounded-full w-full mt-2" />
                <div className="mt-auto pt-4 flex gap-3 border-t border-white/[0.05]">
                    <div className="h-12 bg-slate-800 rounded-2xl flex-1" />
                    <div className="h-12 bg-slate-800/60 rounded-2xl flex-1" />
                </div>
            </div>
        </div>
    );
}

export function CollegeCardSkeleton() {
    return (
        <div
            aria-hidden="true"
            className="bg-[#0f172a]/80 rounded-[2.5rem] overflow-hidden border border-white/10 flex flex-col h-full animate-pulse"
        >
            <div className="h-48 bg-slate-800/80 w-full flex-shrink-0" />
            <div className="px-8 pb-8 pt-14 flex flex-col items-center gap-3">
                <div className="h-7 bg-slate-800 rounded-lg w-2/3" />
                <div className="h-4 bg-slate-800/70 rounded w-1/3" />
                <div className="h-4 bg-slate-800/50 rounded w-5/6 mt-2" />
                <div className="grid grid-cols-3 gap-3 w-full mt-4">
                    <div className="h-20 bg-slate-800/60 rounded-2xl" />
                    <div className="h-20 bg-slate-800/60 rounded-2xl" />
                    <div className="h-20 bg-slate-800/60 rounded-2xl" />
                </div>
            </div>
        </div>
    );
}

export function EventGridSkeleton({ count = 6 }) {
    return (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-8" aria-busy="true" aria-label="Loading events">
            {Array.from({ length: count }).map((_, i) => (
                <EventCardSkeleton key={i} />
            ))}
        </div>
    );
}

export function CollegeGridSkeleton({ count = 6 }) {
    return (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6" aria-busy="true" aria-label="Loading colleges">
            {Array.from({ length: count }).map((_, i) => (
                <CollegeCardSkeleton key={i} />
            ))}
        </div>
    );
}

export function NotificationSkeleton({ count = 4 }) {
    return (
        <div className="divide-y divide-white/5" aria-busy="true" aria-label="Loading notifications">
            {Array.from({ length: count }).map((_, i) => (
                <div key={i} className="flex gap-5 p-6 animate-pulse">
                    <div className="w-12 h-12 rounded-2xl bg-slate-800 flex-shrink-0" />
                    <div className="flex-1 space-y-3">
                        <div className="h-4 bg-slate-800 rounded w-1/3" />
                        <div className="h-3 bg-slate-800/60 rounded w-4/5" />
                    </div>
                </div>
            ))}
        </div>
    );
}

