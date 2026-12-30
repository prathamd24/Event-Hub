import { Component } from 'react';
import { reportClientError } from '../services/errorReporter';

export default class ErrorBoundary extends Component {
    constructor(props) {
        super(props);
        this.state = { hasError: false };
    }

    static getDerivedStateFromError() {
        return { hasError: true };
    }

    componentDidCatch(error, info) {
        reportClientError({
            message: error?.message || 'React render error',
            stack: info?.componentStack || error?.stack || '',
            source: 'ErrorBoundary',
        });
    }

    render() {
        if (this.state.hasError) {
            return (
                <div className="min-h-screen flex items-center justify-center bg-[#0f172a] p-6 text-center">
                    <div className="max-w-md bg-slate-900 border border-white/10 rounded-3xl p-8 space-y-4">
                        <div className="text-4xl" aria-hidden="true">⚠️</div>
                        <h1 className="text-xl font-bold text-white">Something went wrong</h1>
                        <p className="text-slate-400 text-sm">
                            We logged this error (without any personal data). Please reload the page to try again.
                        </p>
                        <button
                            type="button"
                            onClick={() => window.location.reload()}
                            className="min-h-[44px] px-6 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-bold transition-colors"
                        >
                            Reload Page
                        </button>
                    </div>
                </div>
            );
        }
        return this.props.children;
    }
}

