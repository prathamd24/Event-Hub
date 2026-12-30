import { Link } from 'react-router-dom';

export default function EmptyState({
    icon = '📭',
    title = 'Nothing here yet',
    description,
    actionLabel,
    actionTo,
    onAction,
}) {
    return (
        <div className="text-center py-16 px-6 bg-white/5 rounded-3xl border border-white/10 backdrop-blur-md max-w-2xl mx-auto">
            <div className="text-5xl mb-4 opacity-80" aria-hidden="true">{icon}</div>
            <h3 className="text-xl font-display font-bold text-white mb-2">{title}</h3>
            {description && (
                <p className="text-slate-400 font-body text-base max-w-md mx-auto mb-6">
                    {description}
                </p>
            )}
            {actionLabel && (
                actionTo ? (
                    <Link
                        to={actionTo}
                        className="inline-flex items-center justify-center min-h-[44px] px-6 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-bold transition-colors shadow-lg shadow-indigo-500/25"
                    >
                        {actionLabel}
                    </Link>
                ) : onAction ? (
                    <button
                        type="button"
                        onClick={onAction}
                        className="inline-flex items-center justify-center min-h-[44px] px-6 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-bold transition-colors shadow-lg shadow-indigo-500/25"
                    >
                        {actionLabel}
                    </button>
                ) : null
            )}
        </div>
    );
}

