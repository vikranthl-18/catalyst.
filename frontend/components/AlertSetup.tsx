'use client';
import { useState, type FormEvent } from 'react';
import { Bell, Mail, Phone } from 'lucide-react';

interface AlertSetupProps {
    ticker: string;
}

export function AlertSetup({ ticker }: AlertSetupProps) {
    const [email, setEmail] = useState("");
    const [phone, setPhone] = useState("");
    const [strategy, setStrategy] = useState("OPTIONS");
    const [status, setStatus] = useState<"idle" | "loading" | "success" | "error">("idle");

    const handleSubscribe = async (e: FormEvent) => {
        e.preventDefault();
        setStatus("loading");

        try {
            const res = await fetch('http://localhost:8000/subscribe', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ email, phone, ticker, strategy })
            });

            if (res.ok) {
                setStatus("success");
                setEmail("");
                setPhone("");
            } else {
                setStatus("error");
            }
        } catch (err) {
            setStatus("error");
        }
    };

    return (
        <div className="mt-8 p-6 rounded-2xl bg-slate-900/50 border border-slate-800 backdrop-blur-sm">
            <div className="flex items-center gap-3 mb-4 text-blue-400">
                <Bell className="w-5 h-5" />
                <h3 className="font-semibold text-lg">Catalyst Alerts</h3>
            </div>
            <p className="text-slate-400 text-sm mb-6">
                Get notified based on our hidden AI rating system.
            </p>

            <form onSubmit={handleSubscribe} className="space-y-6">
                {/* Strategy Selection */}
                <div className="space-y-3">
                    <label className="text-xs font-bold text-slate-500 uppercase tracking-wider">Trading Strategy</label>
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                        <button
                            type="button"
                            onClick={() => setStrategy("OPTIONS")}
                            className={`p-4 rounded-xl border-2 text-left transition-all duration-300 active:scale-[0.98] ${strategy === "OPTIONS"
                                ? "bg-blue-600/20 border-blue-500 text-white shadow-lg shadow-blue-900/20"
                                : "bg-slate-950 border-slate-800 text-slate-400 hover:border-slate-700"
                                }`}
                        >
                            <div className="font-black text-sm mb-1 uppercase tracking-tight">Volatility / Options</div>
                            <div className="text-[10px] opacity-70 leading-tight">Exit/Hold advice on ANY significant market move.</div>
                        </button>
                        <button
                            type="button"
                            onClick={() => setStrategy("LONG_TERM")}
                            className={`p-4 rounded-xl border-2 text-left transition-all duration-300 active:scale-[0.98] ${strategy === "LONG_TERM"
                                ? "bg-emerald-600/20 border-emerald-500 text-white shadow-lg shadow-emerald-900/20"
                                : "bg-slate-950 border-slate-800 text-slate-400 hover:border-emerald-900/50"
                                }`}
                        >
                            <div className="font-black text-sm mb-1 uppercase tracking-tight">Stock / Long Term</div>
                            <div className="text-[10px] opacity-70 leading-tight">Buying opportunities & advice ONLY on price dips.</div>
                        </button>
                    </div>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <div className="relative">
                        <Mail className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-500 w-4 h-4" />
                        <input
                            type="email"
                            required
                            placeholder="your@email.com"
                            value={email}
                            onChange={(e) => setEmail(e.target.value)}
                            className="w-full bg-slate-950 border border-slate-700 rounded-lg py-3 pl-10 pr-4 text-sm focus:ring-1 focus:ring-blue-500 outline-none"
                        />
                    </div>
                    <div className="relative">
                        <Phone className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-500 w-4 h-4" />
                        <input
                            type="tel"
                            placeholder="+1 (555) 000-0000"
                            value={phone}
                            onChange={(e) => setPhone(e.target.value)}
                            className="w-full bg-slate-950 border border-slate-700 rounded-lg py-3 pl-10 pr-4 text-sm focus:ring-1 focus:ring-blue-500 outline-none"
                        />
                    </div>
                </div>

                <button
                    type="submit"
                    disabled={status === "loading" || status === "success"}
                    className="w-full bg-slate-100 hover:bg-white text-slate-900 font-bold py-3 rounded-xl transition-colors disabled:opacity-50"
                >
                    {status === "loading" ? "Activating..." : status === "success" ? "Alerts Active!" : "Start Monitoring " + ticker}
                </button>

                {status === "success" && (
                    <p className="text-emerald-400 text-xs text-center">Successfully subscribed to {ticker} alerts ({strategy === "OPTIONS" ? "Volatility" : "Dip Buying"}).</p>
                )}
                {status === "error" && (
                    <p className="text-rose-400 text-xs text-center">Failed to subscribe. Please try again.</p>
                )}
            </form>
        </div>
    );
}
