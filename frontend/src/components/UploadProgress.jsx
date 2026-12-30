export default function UploadProgress({
    uploading,
    progress,
    error,
    onCancel,
    onRetry,
    label = 'Uploading screenshot...',
}) {
    if (!uploading && !error) return null;

    if (uploading) {
        const pct = typeof progress === 'number' ? Math.max(0, Math.min(100, progress)) : 0;
        return (
            <div className="bg-indigo-500/10 border border-indigo-500/30 rounded-2xl p-4 space-y-3">
                <div className="flex items-center justify-between gap-3">
                    <span className="text-xs font-bold text-indigo-200">{label}</span>
                    <span className="text-xs font-black tabular-nums text-indigo-300">{pct}%</span>
                </div>
                <div
                    role="progressbar"
                    aria-label={label}
                    aria-valuemin={0}
                    aria-valuemax={100}
                    aria-valuenow={pct}
                    className="h-2.5 w-full rounded-full bg-slate-800 overflow-hidden"
                >
                    <div
                        className="h-full rounded-full bg-indigo-500 transition-[width] duration-150"
                        style={{ width: `${pct}%` }}
                    />
                </div>
                {onCancel && (
                    <button
                        type="button"
                        onClick={onCancel}
                        className="w-full min-h-[44px] rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 border border-white/10 text-xs font-bold uppercase tracking-wider transition-colors"
                    >
                        Cancel Upload
                    </button>
                )}
            </div>
        );
    }

    return (
        <div role="alert" className="bg-red-500/10 border border-red-500/30 rounded-2xl p-4 space-y-3">
            <p className="text-xs font-semibold text-red-200 leading-relaxed">{error}</p>
            {onRetry && (
                <button
                    type="button"
                    onClick={onRetry}
                    className="w-full min-h-[44px] rounded-xl bg-red-600 hover:bg-red-500 text-white text-xs font-black uppercase tracking-wider transition-colors"
                >
                    Retry Upload
                </button>
            )}
        </div>
    );
}
