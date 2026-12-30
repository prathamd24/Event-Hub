import { useState, useEffect } from 'react';
import { useLocation } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { readSavedDraft, applyDraftToFields, clearSavedDraft } from '../utils/draftStorage';
import { toast } from './Toast';

export default function DraftRestoreBanner() {
    const { user } = useAuth();
    const { pathname } = useLocation();
    const [draft, setDraft] = useState(null);

    useEffect(() => {
        if (!user) {
            setDraft(null);
            return;
        }
        setDraft(readSavedDraft(sessionStorage, pathname));
    }, [user, pathname]);

    if (!user || !draft) return null;

    const fieldCount = Object.keys(draft.fields).length;

    const handleRestore = () => {
        const fields = Array.from(document.querySelectorAll('input, textarea, select'));
        const restored = applyDraftToFields(fields, draft.fields);
        clearSavedDraft(sessionStorage, pathname);
        setDraft(null);
        toast(
            restored > 0
                ? `Restored ${restored} saved field${restored === 1 ? '' : 's'}.`
                : 'No empty matching fields found on this page.',
            restored > 0 ? 'success' : 'info'
        );
    };

    const handleDismiss = () => {
        clearSavedDraft(sessionStorage, pathname);
        setDraft(null);
    };

    return (
        <div
            role="status"
            aria-live="polite"
            className="fixed bottom-20 left-4 right-4 sm:left-auto sm:right-4 z-[115] max-w-sm bg-slate-900/95 backdrop-blur-xl border border-indigo-500/40 rounded-2xl p-4 shadow-2xl space-y-3"
        >
            <div>
                <p className="text-indigo-300 text-xs font-bold uppercase tracking-wider">Saved Draft Found</p>
                <p className="text-slate-200 text-sm mt-0.5">
                    Restore {fieldCount} unsaved field{fieldCount === 1 ? '' : 's'} from before your idle sign-out?
                </p>
            </div>
            <div className="flex items-center gap-3">
                <button
                    type="button"
                    onClick={handleRestore}
                    className="flex-1 min-h-[44px] px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-black uppercase tracking-wider transition-colors"
                >
                    Restore Draft
                </button>
                <button
                    type="button"
                    onClick={handleDismiss}
                    className="min-h-[44px] px-4 py-2 rounded-xl bg-white/5 hover:bg-white/10 text-slate-300 text-xs font-bold border border-white/10 transition-colors"
                >
                    Dismiss
                </button>
            </div>
        </div>
    );
}

