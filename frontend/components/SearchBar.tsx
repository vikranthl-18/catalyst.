'use client';
import { useState } from 'react';
import { Search } from 'lucide-react';

interface SearchBarProps {
    onSearch: (ticker: string) => void;
    loading: boolean;
}

export function SearchBar({ onSearch, loading }: SearchBarProps) {
    const [ticker, setTicker] = useState("");

    const handleSubmit = (e: React.FormEvent) => {
        e.preventDefault();
        if (ticker.trim()) {
            onSearch(ticker.trim());
        }
    };

    return (
        <form onSubmit={handleSubmit} className="w-full max-w-2xl mx-auto relative mb-8">
            <div className="flex flex-col items-center gap-4">
                <div className="relative w-full">
                    <input
                        type="text"
                        value={ticker}
                        onChange={(e) => setTicker(e.target.value)}
                        placeholder="Enter Stock Ticker (e.g. AAPL, TSLA)..."
                        className="w-full bg-slate-900 border border-slate-700 text-slate-100 rounded-2xl py-4 pl-14 pr-4 text-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent outline-none transition-all shadow-lg placeholder:text-slate-500"
                        disabled={loading}
                    />
                    <Search className="absolute left-5 top-1/2 -translate-y-1/2 text-slate-500 w-6 h-6" />
                </div>
                <button
                    type="submit"
                    disabled={loading}
                    className="w-full sm:w-auto bg-blue-600 hover:bg-blue-500 text-white px-12 py-3 rounded-xl text-lg font-semibold transition-colors disabled:opacity-50 shadow-lg shadow-blue-900/20"
                >
                    {loading ? 'Scanning...' : 'Analyze Market'}
                </button>
            </div>
        </form>
    );
}
