
'use client';
import { useState, useEffect } from 'react';
import { API_BASE } from '@/lib/api';

interface PnlPoint {
    date: string;
    daily_pnl: number;
    cumulative_pnl: number;
}

export function ProfitChart() {
    const [data, setData] = useState<PnlPoint[]>([]);
    const [loading, setLoading] = useState(true);

    useEffect(() => {
        const fetchData = async () => {
            try {
                const res = await fetch(`${API_BASE}/alpha/history`);
                if (res.ok) {
                    const json = await res.json();
                    setData(json);
                }
            } catch (err) {
                console.error("Failed to load chart data", err);
            } finally {
                setLoading(false);
            }
        };
        fetchData();
    }, []);

    if (loading) return <div className="h-48 flex items-center justify-center text-dark-gray">Loading Chart...</div>;
    if (!data || data.length === 0) return <div className="h-48 flex items-center justify-center text-dark-gray">No trade history yet.</div>;

    // --- SVG Drawing Logic ---
    const width = 800;
    const height = 300;
    const padding = 20;

    // 1. Calculate scales
    const minVal = Math.min(...data.map(d => d.cumulative_pnl), 0); // anchor at 0 if positive
    const maxVal = Math.max(...data.map(d => d.cumulative_pnl), 10);
    const range = maxVal - minVal;

    // Y-Axis mapping: Value -> Y Pixel
    const getY = (val: number) => {
        const normalized = (val - minVal) / (range || 1);
        return height - padding - (normalized * (height - 2 * padding));
    };

    // X-Axis mapping: Index -> X Pixel
    const getX = (idx: number) => {
        return padding + (idx / (data.length - 1 || 1)) * (width - 2 * padding);
    };

    // 2. Generate Path
    let dPath = `M ${getX(0)} ${getY(data[0].cumulative_pnl)}`;
    let areaPath = `M ${getX(0)} ${height - padding}`; // Start bottom-left
    areaPath += ` L ${getX(0)} ${getY(data[0].cumulative_pnl)}`;

    data.forEach((point, i) => {
        const x = getX(i);
        const y = getY(point.cumulative_pnl);
        dPath += ` L ${x} ${y}`;
        areaPath += ` L ${x} ${y}`;
    });

    // Close area path
    areaPath += ` L ${getX(data.length - 1)} ${height - padding} Z`;

    const totalReturn = data[data.length - 1].cumulative_pnl;

    return (
        <div className="w-full bg-card-bg rounded-2xl p-6 border border-soft-green/20 mb-8 shadow-lg">
            <div className="flex justify-between items-end mb-4">
                <div>
                    <h3 className="text-soft-green text-lg font-bold">AlphaVault Performance</h3>
                    <p className="text-medium-gray text-sm">Cumulative Net Profit (16 Days)</p>
                </div>
                <div className="text-right">
                    <div className="text-2xl font-bold text-white">
                        {totalReturn >= 0 ? '+' : ''}${totalReturn.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                    </div>
                </div>
            </div>

            <div className="relative w-full aspect-[2.5/1]">
                <svg viewBox={`0 0 ${width} ${height}`} className="w-full h-full overflow-visible">
                    <defs>
                        <linearGradient id="chartGradient" x1="0" x2="0" y1="0" y2="1">
                            <stop offset="0%" stopColor="#64ffda" stopOpacity="0.3" />
                            <stop offset="100%" stopColor="#64ffda" stopOpacity="0" />
                        </linearGradient>
                    </defs>

                    {/* Zero Line */}
                    {minVal < 0 && maxVal > 0 && (
                        <line
                            x1={padding}
                            y1={getY(0)}
                            x2={width - padding}
                            y2={getY(0)}
                            stroke="#8892b0"
                            strokeWidth="1"
                            strokeDasharray="5,5"
                            opacity="0.5"
                        />
                    )}

                    {/* Area Fill */}
                    <path d={areaPath} fill="url(#chartGradient)" />

                    {/* Line Stroke */}
                    <path d={dPath} fill="none" stroke="#64ffda" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />

                    {/* Data Points (last one) */}
                    <circle
                        cx={getX(data.length - 1)}
                        cy={getY(data[data.length - 1].cumulative_pnl)}
                        r="5"
                        fill="#0a192f"
                        stroke="#64ffda"
                        strokeWidth="2"
                    />
                </svg>
            </div>
            {/* X-Axis Labels (First and Last) */}
            <div className="flex justify-between text-xs text-dark-gray mt-2 px-2">
                <span>{data[0].date}</span>
                <span>{data[data.length - 1].date}</span>
            </div>
        </div>
    );
}
