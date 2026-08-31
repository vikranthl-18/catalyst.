'use client';
import { useState, type FormEvent } from 'react';
import { Bell, Mail, Phone, Globe, Search, TrendingUp, ShieldCheck } from 'lucide-react';

export function SubscriptionHero() {
    const [strategy, setStrategy] = useState("");
    const [scope, setScope] = useState<"SPECIFIC" | "GLOBAL" | "">("");
    const [ticker, setTicker] = useState("");
    const [email, setEmail] = useState("");
    const [phone, setPhone] = useState("");
    const [status, setStatus] = useState<"idle" | "loading" | "success" | "error">("idle");

    const handleSubscribe = async (e: FormEvent) => {
        e.preventDefault();
        setStatus("loading");

        // If GLOBAL, we send "ALL" as the ticker
        const targetTicker = scope === "GLOBAL" ? "ALL" : ticker.trim();

        if (scope === "SPECIFIC" && !targetTicker) {
            setStatus("error");
            return;
        }

        try {
            const res = await fetch('http://localhost:8000/subscribe', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ email, phone, ticker: targetTicker, strategy })
            });

            if (res.ok) {
                setStatus("success");
                setEmail("");
                setPhone("");
                setTicker("");
            } else {
                setStatus("error");
            }
        } catch (err) {
            setStatus("error");
        }
    };

    return (
        <section className="max-w-4xl mx-auto px-6 py-12">
            <div className="bg-slate-900/50 backdrop-blur-xl border border-slate-800 rounded-3xl p-8 md:p-12 shadow-2xl">
                <header className="text-center mb-12">
                    <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-blue-500/10 border border-blue-500/20 text-blue-400 text-xs font-semibold tracking-wider uppercase mb-6">
                        <ShieldCheck className="w-4 h-4" />
                        Catalyst AI
                    </div>
                    <h2 className="text-4xl md:text-5xl font-black text-white mb-4 tracking-tight">
                        Never Miss a Market Move.
                    </h2>
                    <p className="text-lg text-slate-400 max-w-xl mx-auto">
                        Our AI monitors global sentiment 24/7. Choose your strategy, and we'll alert you only when it matters.
                    </p>
                </header>

                <form onSubmit={handleSubscribe} className="space-y-10">

                    {/* Step 1: Strategy */}
                    <div className="space-y-4">
                        <h3 className="text-sm font-bold text-slate-500 uppercase tracking-wider flex items-center gap-2">
                            <span className="bg-slate-800 text-slate-300 w-6 h-6 rounded-full flex items-center justify-center text-xs">1 </span>
                            Choose Strategy
                        </h3>
                        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                            <button
                                type="button"
                                onClick={() => setStrategy("OPTIONS")}
                                className={`p-6 rounded-2xl border-2 text-left transition-all duration-300 relative overflow-hidden group hover:shadow-lg hover:shadow-blue-900/20 active:scale-[0.98] ${strategy === "OPTIONS"
                                    ? "bg-blue-600/20 border-blue-500 text-white ring-2 ring-blue-500/20"
                                    : "bg-slate-950 border-slate-800 text-slate-500 hover:border-slate-700 hover:bg-slate-900/30"
                                    }`}
                            >
                                <div className="flex items-center justify-between mb-4">
                                    <div className="flex items-center gap-3">
                                        <div className={`p-2 rounded-lg ${strategy === "OPTIONS" ? "bg-blue-500/20 text-blue-400" : "bg-slate-900 text-slate-600"}`}>
                                            <TrendingUp className="w-5 h-5" />
                                        </div>
                                        <span className="font-black text-xl tracking-tight">Volatility / Options</span>
                                    </div>
                                    {strategy === "OPTIONS" && (
                                        <div className="w-5 h-5 bg-blue-500 rounded-full flex items-center justify-center animate-in zoom-in">
                                            <div className="w-2 h-2 bg-white rounded-full" />
                                        </div>
                                    )}
                                </div>
                                <p className="text-sm opacity-70 leading-relaxed font-medium">
                                    Alerts on <strong>ANY</strong> significant move. We'll tell you when to <strong>EXIT</strong> or hold based on volatility.
                                </p>
                            </button>
                            <button
                                type="button"
                                onClick={() => setStrategy("LONG_TERM")}
                                className={`p-6 rounded-2xl border-2 text-left transition-all duration-300 relative overflow-hidden group hover:shadow-lg hover:shadow-emerald-900/20 active:scale-[0.98] ${strategy === "LONG_TERM"
                                    ? "bg-emerald-600/20 border-emerald-500 text-white ring-2 ring-emerald-500/20"
                                    : "bg-slate-950 border-slate-800 text-slate-500 hover:border-slate-700 hover:bg-slate-900/30"
                                    }`}
                            >
                                <div className="flex items-center justify-between mb-4">
                                    <div className="flex items-center gap-3">
                                        <div className={`p-2 rounded-lg ${strategy === "LONG_TERM" ? "bg-emerald-500/20 text-emerald-400" : "bg-slate-900 text-slate-600"}`}>
                                            <ShieldCheck className="w-5 h-5" />
                                        </div>
                                        <span className="font-black text-xl tracking-tight">Long Term / Stocks</span>
                                    </div>
                                    {strategy === "LONG_TERM" && (
                                        <div className="w-5 h-5 bg-emerald-500 rounded-full flex items-center justify-center animate-in zoom-in">
                                            <div className="w-2 h-2 bg-white rounded-full" />
                                        </div>
                                    )}
                                </div>
                                <p className="text-sm opacity-70 leading-relaxed font-medium">
                                    Alerts <strong>ONLY</strong> on price dips. We'll advise you on the best time to <strong>BUY</strong> low.
                                </p>
                            </button>
                        </div>
                    </div>

                    {/* Step 2: Scope - Only shows after Strategy is selected */}
                    {strategy && (
                        <div className="space-y-4 animate-in fade-in slide-in-from-bottom-4 duration-500">
                            <h3 className="text-sm font-bold text-slate-500 uppercase tracking-wider flex items-center gap-2">
                                <span className="bg-slate-800 text-slate-300 w-6 h-6 rounded-full flex items-center justify-center text-xs">2 </span>
                                Select Scope
                            </h3>
                            <div className="flex flex-col md:flex-row gap-4">
                                <button
                                    type="button"
                                    onClick={() => setScope("SPECIFIC")}
                                    className={`flex-1 p-4 rounded-xl border-2 text-center font-bold transition-all duration-300 ${scope === "SPECIFIC"
                                        ? "bg-white border-white text-slate-900 shadow-xl shadow-white/10"
                                        : "bg-transparent border-slate-800 text-slate-500 hover:text-slate-400 hover:border-slate-700"
                                        }`}
                                >
                                    Specific Stock
                                </button>
                                <button
                                    type="button"
                                    onClick={() => {
                                        setScope("GLOBAL");
                                        setTicker(""); // Clear ticker when going global
                                    }}
                                    className={`flex-1 p-4 rounded-xl border-2 text-center font-bold transition-all duration-300 ${scope === "GLOBAL"
                                        ? "bg-white border-white text-slate-900 shadow-xl shadow-white/10"
                                        : "bg-transparent border-slate-800 text-slate-500 hover:text-slate-400 hover:border-slate-700"
                                        }`}
                                >
                                    Whole Market (Top 10)
                                </button>
                            </div>

                            {scope === "SPECIFIC" && (
                                <div className="relative animate-in fade-in slide-in-from-top-2">
                                    <Search className="absolute left-4 top-1/2 -translate-y-1/2 text-slate-500 w-5 h-5" />
                                    <input
                                        type="text"
                                        value={ticker}
                                        onChange={(e) => setTicker(e.target.value)}
                                        placeholder="Enter Ticker (e.g. NVDA)"
                                        className="w-full bg-slate-950 border border-slate-700 rounded-xl py-4 pl-12 pr-4 text-lg text-white focus:ring-2 focus:ring-blue-500 outline-none placeholder:text-slate-600"
                                    />
                                </div>
                            )}

                            {scope === "GLOBAL" && (
                                <div className="bg-blue-500/10 border border-blue-500/20 rounded-xl p-4 flex items-start gap-3 animate-in fade-in slide-in-from-top-2">
                                    <Globe className="w-5 h-5 text-blue-400 mt-0.5" />
                                    <div>
                                        <h4 className="font-bold text-blue-400 text-sm">Market-Wide Monitoring Active</h4>
                                        <p className="text-slate-400 text-sm font-medium">
                                            Our AI will scan the Top 10 market movers and alert you whenever any of them match your strategy.
                                        </p>
                                    </div>
                                </div>
                            )}
                        </div>
                    )}

                    {/* Step 3: Contact - Only shows after scope/ticker is ready */}
                    {((scope === "GLOBAL") || (scope === "SPECIFIC" && ticker.length >= 1)) && (
                        <div className="space-y-10 animate-in fade-in slide-in-from-bottom-4 duration-500">
                            <div className="space-y-4">
                                <h3 className="text-sm font-bold text-slate-500 uppercase tracking-wider flex items-center gap-2">
                                    <span className="bg-slate-800 text-slate-300 w-6 h-6 rounded-full flex items-center justify-center text-xs">3</span>
                                    Contact Info
                                </h3>
                                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                                    <div className="relative">
                                        <Mail className="absolute left-4 top-1/2 -translate-y-1/2 text-slate-500 w-5 h-5" />
                                        <input
                                            type="email"
                                            required
                                            placeholder="email@address.com"
                                            value={email}
                                            onChange={(e) => setEmail(e.target.value)}
                                            className="w-full bg-slate-950 border border-slate-700 rounded-xl py-3 pl-12 pr-4 text-white focus:ring-2 focus:ring-blue-500 outline-none"
                                        />
                                    </div>
                                    <div className="relative">
                                        <Phone className="absolute left-4 top-1/2 -translate-y-1/2 text-slate-500 w-5 h-5" />
                                        <input
                                            type="tel"
                                            placeholder="+1 (555) 000-0000"
                                            value={phone}
                                            onChange={(e) => setPhone(e.target.value)}
                                            className="w-full bg-slate-950 border border-slate-700 rounded-xl py-3 pl-12 pr-4 text-white focus:ring-2 focus:ring-blue-500 outline-none"
                                        />
                                    </div>
                                </div>
                            </div>

                            {/* Submit */}
                            <button
                                type="submit"
                                disabled={status === "loading" || status === "success"}
                                className="w-full bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-500 hover:to-indigo-500 text-white font-bold py-5 rounded-2xl text-lg shadow-lg shadow-blue-900/30 transition-all transform hover:scale-[1.01] active:scale-[0.99] disabled:opacity-50 disabled:cursor-not-allowed"
                            >
                                {status === "loading" ? "Activating Catalyst..." : status === "success" ? "You Are Covered." : "Start Monitoring"}
                            </button>

                            {status === "success" && (
                                <div className="p-4 bg-emerald-500/10 border border-emerald-500/20 rounded-xl text-center animate-in fade-in zoom-in">
                                    <p className="text-emerald-400 font-bold">Catalyst Activated</p>
                                    <p className="text-emerald-400/70 text-sm">
                                        You will receive alerts for {scope === "GLOBAL" ? "Market Movers" : ticker.toUpperCase()} via {email}.
                                    </p>
                                </div>
                            )}
                        </div>
                    )}
                </form>
            </div>
        </section>
    );
}
