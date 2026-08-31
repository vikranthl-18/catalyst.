// Types + client helpers for the Catalyst backend.
// The backend /news endpoint returns full news_items rows, so the core
// signal fields (score, category, advice_stocks/options, target_entry,
// target_exit, stop_loss, rsi, risk_assessment) are the ground truth.

export type Strategy = "OPTIONS" | "LONG_TERM";
export type Timeframe = "all" | "1-day" | "1-week" | "1-month";
export type Sentiment = "BULLISH" | "BEARISH" | "NEUTRAL";
export type RiskLevel = "LOW" | "MEDIUM" | "HIGH";
export type Action = "BUY" | "SELL" | "HOLD" | "EXIT" | "WAIT";

/** A single stored signal row returned by /news (SELECT * from news_items). */
export interface NewsItem {
    id?: number;
    ticker?: string;
    title: string;
    summary?: string;
    score: number;
    category?: string;
    advice_stocks?: string;
    advice_options?: string;
    timestamp?: string;
    published?: string;
    source?: string;
    link?: string;
    price_start?: number;
    price_1m?: number;
    price_5m?: number;
    price_60m?: number;
    price_24h?: number;
    week_change?: number;
    month_change?: number;
    dist_from_high?: number;
    dist_from_low?: number;
    target_entry?: number | string;
    target_exit?: number | string;
    stop_loss?: number;
    rsi?: number;
    selected_timeframe?: string;
    is_cluster?: number;
    risk_assessment?: string;
}

/** One analyzed ticker on the dashboard, aggregating its latest signal. */
export interface CatalogSignal {
    ticker: string;
    title: string;
    summary?: string;
    score: number;
    category: string;
    sentiment: Sentiment;
    risk: RiskLevel;
    action: Action;
    advice: string;
    targetEntry?: number;
    targetExit?: number;
    stopLoss?: number;
    rsi?: number;
    timestamp?: string;
    raw: NewsItem;
}

export interface AnalysisResult {
    ticker: string;
    advice: string;
    score: number;
    category: string;
    news: NewsItem[];
}

export const API_BASE = "http://localhost:8000";

export async function fetchNews(): Promise<NewsItem[]> {
    try {
        const res = await fetch(`${API_BASE}/news`);
        if (!res.ok) throw new Error("Failed to fetch news");
        return res.json();
    } catch (e) {
        console.error(e);
        return [];
    }
}

export async function analyzeTicker(ticker: string): Promise<AnalysisResult | null> {
    try {
        const res = await fetch(`${API_BASE}/analyze`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
            },
            body: JSON.stringify({ ticker }),
        });
        if (!res.ok) throw new Error("Failed to analyze ticker");
        const json = await res.json();
        if (json.error) throw new Error(json.error);
        return json;
    } catch (e) {
        console.error(e);
        return null;
    }
}

/** Human-readable strategy label. */
export const STRATEGY_LABELS: Record<Strategy, string> = {
    OPTIONS: "Volatility / Options",
    LONG_TERM: "Stock / Long Term",
};

/** Map a 0-100 score to a sentiment bucket. */
export function sentimentFromScore(score: number): Sentiment {
    if (score >= 70) return "BULLISH";
    if (score <= 30) return "BEARISH";
    return "NEUTRAL";
}

/**
 * Derive a risk level from the score magnitude, RSI extremes, and whether the
 * signal is against the current move direction. Higher magnitude = more
 * confidence (lower risk) up to a point; extreme overbought/oversold raises risk.
 */
export function riskFromSignal(score: number, rsi?: number): RiskLevel {
    const distance = Math.abs(score - 50); // 0..50
    let risk: RiskLevel = "MEDIUM";

    if (distance >= 35) risk = "LOW";          // very high conviction
    else if (distance >= 15) risk = "MEDIUM";
    else risk = "HIGH";                        // weak conviction

    // Technical tension: strong score but stretched RSI = higher risk.
    if (rsi != null) {
        if (score >= 70 && rsi > 80) risk = "HIGH";   // chasing an overbought spike
        if (score <= 30 && rsi < 20) risk = "HIGH";   // catching a falling knife
    }
    return risk;
}

/**
 * Decide the recommended action for a strategy, given the sentiment and risk.
 * Matches the product spec:
 *  - LONG_TERM (Stock): buy only on dips (bearish news => buy low), otherwise wait;
 *    sell toward the exit target.
 *  - OPTIONS (Volatility): advise exit/hold on both directions; past a risk
 *    threshold, exit.
 */
export function actionFromSignal(
    sentiment: Sentiment,
    risk: RiskLevel,
    strategy: Strategy,
): Action {
    if (strategy === "LONG_TERM") {
        // Dip-buying: bearish catalysts are the buying opportunity.
        if (sentiment === "BEARISH") {
            // Still respect risk: a falling knife at HIGH risk => wait, don't buy.
            return risk === "HIGH" ? "WAIT" : "BUY";
        }
        if (sentiment === "BULLISH") {
            // Don't chase highs for a long-term dip buyer; hold / await target.
            return "WAIT";
        }
        return "WAIT";
    }

    // OPTIONS / Volatility: react to both directions, exit when risk too high.
    if (sentiment === "NEUTRAL") return "HOLD";
    if (risk === "HIGH") return "EXIT";
    // Decent conviction: hold the position toward the exit target.
    return "HOLD";
}

/** Turn a raw news row into a dashboard CatalogSignal. One row => one signal. */
export function toCatalogSignal(item: NewsItem, strategy: Strategy): CatalogSignal {
    const score = item.score ?? 50;
    const sentiment = sentimentFromScore(score);
    const risk = riskFromSignal(score, item.rsi);
    const action = actionFromSignal(sentiment, risk, strategy);

    const advice = strategy === "OPTIONS"
        ? (item.advice_options || item.advice_stocks || "")
        : (item.advice_stocks || item.advice_options || "");

    const toNum = (v?: number | string) =>
        typeof v === "number" ? v : v != null && !Number.isNaN(parseFloat(v)) ? parseFloat(v) : undefined;

    return {
        ticker: item.ticker || "MARKET",
        title: item.title,
        summary: item.summary,
        score,
        category: item.category || "Neutral",
        sentiment,
        risk,
        action,
        advice,
        targetEntry: toNum(item.target_entry),
        targetExit: toNum(item.target_exit),
        stopLoss: toNum(item.stop_loss),
        rsi: item.rsi,
        timestamp: item.timestamp || item.published,
        raw: item,
    };
}

/** Aggregate a list of raw rows so each ticker has its strongest recent signal. */
export function aggregateSignals(items: NewsItem[], strategy: Strategy): CatalogSignal[] {
    const byTicker = new Map<string, CatalogSignal>();

    // Iterate newest-first (rows arrive DESC by timestamp) and keep the first
    // (i.e. most recent) high-impact signal per ticker.
    for (const item of items) {
        const ticker = item.ticker || "MARKET";
        const key = ticker.toUpperCase();
        if (byTicker.has(key)) continue;
        byTicker.set(key, toCatalogSignal(item, strategy));
    }

    // Sort most-negative scores first so the day trader sees exits first.
    return Array.from(byTicker.values()).sort((a, b) => a.score - b.score);
}