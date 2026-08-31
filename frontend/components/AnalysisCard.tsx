import { ArrowUp, ArrowDown, Minus } from 'lucide-react';
import { cn } from '@/lib/utils';
import { AnalysisResult, NewsItem } from '@/lib/api';

export function AnalysisCard({ result }: { result: AnalysisResult }) {
    const isGood = result.score >= 70;
    const isBad = result.score <= 30;

    // Determine color scheme based on score
    // 1-30: Critical (Red)
    // 30-70: Neutral (Gray)
    // 70-100: Extraordinary (Green)

    const statusColor = isGood ? "text-emerald-400" : isBad ? "text-rose-400" : "text-slate-400";
    const statusBg = isGood ? "bg-emerald-500/10 border-emerald-500/20" : isBad ? "bg-rose-500/10 border-rose-500/20" : "bg-slate-800/50 border-slate-700";
    const glowColor = isGood ? "shadow-emerald-500/20" : isBad ? "shadow-rose-500/20" : "shadow-slate-500/10";

    return (
        <div className="space-y-6 animate-in fade-in slide-in-from-bottom-4 duration-500">
            {/* Main Score Card */}
            <div className={cn("rounded-3xl border p-8 backdrop-blur-xl shadow-2xl relative overflow-hidden", statusBg, glowColor)}>
                <div className="relative z-10 flex flex-col md:flex-row items-center justify-between gap-8">
                    <div className="text-center md:text-left">
                        <h2 className="text-4xl font-bold text-white mb-2">{result.ticker}</h2>
                        <div className={cn("text-lg font-medium flex items-center gap-2", statusColor)}>
                            {result.category} Sentiment
                            {result.news[0]?.rsi && (
                                <span className="text-xs px-2 py-0.5 rounded-full bg-white/10 border border-white/10">
                                    RSI: {result.news[0].rsi.toFixed(1)}
                                </span>
                            )}
                        </div>
                    </div>

                    <div className="flex flex-col items-center">
                        <div className="relative">
                            <svg className="w-32 h-32 transform -rotate-90">
                                <circle
                                    className="text-slate-800"
                                    strokeWidth="8"
                                    stroke="currentColor"
                                    fill="transparent"
                                    r="58"
                                    cx="64"
                                    cy="64"
                                />
                                <circle
                                    className={statusColor}
                                    strokeWidth="8"
                                    strokeDasharray={365}
                                    strokeDashoffset={365 - (result.score / 100) * 365}
                                    strokeLinecap="round"
                                    stroke="currentColor"
                                    fill="transparent"
                                    r="58"
                                    cx="64"
                                    cy="64"
                                />
                            </svg>
                            <div className="absolute top-1/2 left-1/2 transform -translate-x-1/2 -translate-y-1/2 text-3xl font-bold text-white">
                                {result.score}
                            </div>
                        </div>
                    </div>

                    <div className="bg-slate-950/50 rounded-2xl p-6 md:w-1/3 backdrop-blur-md border border-slate-800">
                        <h3 className="text-slate-400 text-sm font-semibold uppercase tracking-wider mb-2">AI Advisory</h3>
                        <p className="text-slate-200 leading-relaxed font-light mb-4">{result.advice}</p>

                        {(result.news[0]?.target_entry || result.news[0]?.target_exit) && (
                            <div className="grid grid-cols-2 gap-4 mt-4 pt-4 border-t border-slate-800">
                                {result.news[0]?.target_entry && (
                                    <div>
                                        <div className="text-[10px] font-bold text-emerald-400 uppercase tracking-widest mb-1">Target Entry</div>
                                        <div className="text-lg font-mono font-bold text-white">
                                            {typeof result.news[0].target_entry === 'number' ? `$${result.news[0].target_entry.toFixed(2)}` : result.news[0].target_entry}
                                        </div>
                                    </div>
                                )}
                                {result.news[0]?.target_exit && (
                                    <div>
                                        <div className="text-[10px] font-bold text-sky-400 uppercase tracking-widest mb-1">Target Exit</div>
                                        <div className="text-lg font-mono font-bold text-white">
                                            {typeof result.news[0].target_exit === 'number' ? `$${result.news[0].target_exit.toFixed(2)}` : result.news[0].target_exit}
                                        </div>
                                    </div>
                                )}
                            </div>
                        )}
                    </div>
                </div>
            </div>

            {/* News Feed */}
            <div className="grid gap-4">
                <h3 className="text-xl font-bold text-white px-2">Influential News</h3>
                {result.news.map((news, idx) => (
                    <NewsItemCard key={idx} item={news} />
                ))}
            </div>
        </div>
    );
}

function NewsItemCard({ item }: { item: NewsItem }) {
    const score = item.score;
    const isGood = score >= 70;
    const isBad = score <= 30;

    // Explicitly filter out disregarded news (30-70) if needed, but the prompt says 30-70 gets disregarded?
    // "any news that get 30-70 gets disregardes" - Assuming disregarded means "not shown" or "shown but dimmed"?
    // The prompt says "pinged/notified" for <30 and >70.
    // I will render them all but visually deemphasize 30-70 as "Noise".

    const isRelevant = isGood || isBad;

    if (!isRelevant) {
        // Optionally hide or minimize "Noise"
        return (
            <div className="rounded-xl bg-slate-900/30 border border-slate-800 p-4 opacity-50 hover:opacity-100 transition-opacity">
                <div className="flex justify-between items-center">
                    <p className="text-slate-400 text-sm truncate w-3/4">{item.title}</p>
                    <span className="text-slate-600 text-xs px-2 py-1 rounded bg-slate-900">{score} - Noise</span>
                </div>
            </div>
        );
    }

    const borderColor = isGood ? "border-emerald-500/50 hover:border-emerald-500" : "border-rose-500/50 hover:border-rose-500";
    const icon = isGood ? <ArrowUp className="w-5 h-5 text-emerald-400" /> : <ArrowDown className="w-5 h-5 text-rose-400" />;

    return (
        <a href={item.link} target="_blank" rel="noopener noreferrer" className={cn("block group rounded-2xl bg-slate-900 border p-6 transition-all hover:shadow-lg hover:-translate-y-1", borderColor)}>
            <div className="flex items-start justify-between gap-4">
                <div className="space-y-2">
                    <h4 className="text-lg font-semibold text-slate-100 group-hover:text-blue-400 transition-colors">{item.title}</h4>
                    <p className="text-slate-400 text-sm leading-relaxed">{item.summary}</p>
                    <div className="flex items-center gap-3 text-xs text-slate-500 font-mono mt-2">
                        <span>{item.source}</span>
                        <span>•</span>
                        <span>{item.published ? new Date(item.published).toLocaleDateString() : (item.timestamp ? new Date(item.timestamp).toLocaleDateString() : '—')}</span>
                    </div>
                </div>
                <div className="flex flex-col items-center justify-center min-w-[60px] h-[60px] rounded-xl bg-slate-800 border border-slate-700">
                    <span className={cn("font-bold text-xl", isGood ? "text-emerald-400" : "text-rose-400")}>{score}</span>
                    {icon}
                </div>
            </div>
        </a>
    );
}
