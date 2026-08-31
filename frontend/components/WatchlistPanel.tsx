'use client';

import { useEffect, useMemo, useState } from 'react';
import { Activity, ArrowDownRight, ArrowUpRight, Minus, Plus, RefreshCw, Search, TrendingDown } from 'lucide-react';
import { aggregateSignals, fetchNews, type CatalogSignal, type NewsItem, type Strategy } from '@/lib/api';

const RING_SIZE = 44;
const RING_R = 18;
const RING_C = 2 * Math.PI * RING_R;

function ringColor(score: number) {
  if (score >= 70) return '#57d39a';
  if (score <= 30) return '#f2657e';
  return '#9fb3c8';
}

function Ring({ score }: { score: number }) {
  const color = ringColor(score);
  return (
    <div className="ca-ring" style={{ width: RING_SIZE, height: RING_SIZE }}>
      <svg width={RING_SIZE} height={RING_SIZE} viewBox={`0 0 ${RING_SIZE} ${RING_SIZE}`}>
        <circle cx={RING_SIZE / 2} cy={RING_SIZE / 2} r={RING_R} fill="none" stroke="rgba(255,255,255,0.07)" strokeWidth="3.5" />
        <circle
          cx={RING_SIZE / 2}
          cy={RING_SIZE / 2}
          r={RING_R}
          fill="none"
          stroke={color}
          strokeWidth="3.5"
          strokeLinecap="round"
          strokeDasharray={RING_C}
          strokeDashoffset={RING_C - (RING_C * score) / 100}
          transform={`rotate(-90 ${RING_SIZE / 2} ${RING_SIZE / 2})`}
        />
      </svg>
      <div className="ca-ring-num">{score}</div>
    </div>
  );
}

export function WatchlistPanel({ selectedKey, onSelect, onAnalyzeBlank }: { selectedKey: string | null; onSelect: (signal: CatalogSignal) => void; onAnalyzeBlank: () => void }) {
  const [strategy, setStrategy] = useState<Strategy>('OPTIONS');
  const [rawNews, setRawNews] = useState<NewsItem[]>([]);
  const [query, setQuery] = useState('');
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);

  const load = async (refresh = false) => {
    if (refresh) setRefreshing(true);
    else setLoading(true);
    try {
      setRawNews(await fetchNews());
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const rows = useMemo(() => aggregateSignals(rawNews, strategy), [rawNews, strategy]);
  const filtered = useMemo(() => {
    const q = query.trim().toUpperCase();
    return q ? rows.filter((row) => row.ticker.includes(q)) : rows;
  }, [rows, query]);
  const bullish = rows.filter((row) => row.sentiment === 'BULLISH').length;
  const bearish = rows.filter((row) => row.sentiment === 'BEARISH').length;
  const exits = rows.filter((row) => row.action === 'EXIT' || row.action === 'SELL').length;

  return (
    <div className="catalyst-app-inner flex h-full min-h-0 flex-col">
      <div className="ca-panelheader">
        <div className="ca-eyebrowrow" style={{ color: '#57d39a' }}>
          <Activity />
          Market pulse
        </div>
        <div className="ca-title">Signal feed</div>
        <div className="ca-pulsestats">
          <div className="ca-statcard">
            <div className="ca-statlabel">Tracked</div>
            <div className="ca-statvalue">{rows.length}</div>
          </div>
          <div className="ca-statcard">
            <div className="ca-statlabel">Bullish</div>
            <div className="ca-statvalue is-up">{bullish}</div>
          </div>
          <div className="ca-statcard">
            <div className="ca-statlabel">Bearish</div>
            <div className="ca-statvalue is-down">{bearish}</div>
          </div>
        </div>
      </div>

      <div className="ca-filterbar">
        <div className="ca-segmented">
          <button className={`ca-segbtn ${strategy === 'OPTIONS' ? 'is-active' : ''}`} onClick={() => setStrategy('OPTIONS')}>
            Volatility / Options
          </button>
          <button className={`ca-segbtn ${strategy === 'LONG_TERM' ? 'is-active' : ''}`} onClick={() => setStrategy('LONG_TERM')}>
            Dip-buy / Stock
          </button>
        </div>
        <div className="ca-filterrow">
          <div className="ca-search">
            <Search />
            <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Filter your feed" />
          </div>
          <button className="ca-addbtn" onClick={onAnalyzeBlank} title="Analyze a ticker">
            <Plus />
          </button>
        </div>
      </div>

      <div className="ca-list min-h-0 flex-1 overflow-y-auto">
        {loading ? (
          <div className="ca-center">
            <span className="ca-spinner" />
            <div>
              <div className="ca-center-title">Scanning live market signals</div>
              <div className="ca-center-sub">News, technicals, risk filters</div>
            </div>
          </div>
        ) : filtered.length === 0 ? (
          <div className="ca-center">
            <div className="ca-center-title">{query ? 'No matching ticker' : 'No signals yet'}</div>
            <div className="ca-center-sub">{query ? 'Try another symbol or run a fresh analysis.' : 'The signal engine is waiting for its next scan.'}</div>
            <button className="ca-analyze-create" onClick={onAnalyzeBlank}>
              <Plus /> Analyze a ticker
            </button>
          </div>
        ) : (
          <div className="ca-list-inner">
            {filtered.map((signal) => (
              <SignalCard key={signal.ticker} signal={signal} active={selectedKey === signal.ticker} onClick={() => onSelect(signal)} />
            ))}
          </div>
        )}
      </div>

      <div className="ca-feedfoot">
        <span>AI scored · Live feed</span>
        <span>{exits ? `${exits} action needed` : 'Monitoring'}</span>
      </div>
    </div>
  );
}

function SignalCard({ signal, active, onClick }: { signal: CatalogSignal; active: boolean; onClick: () => void }) {
  let SentIcon = Minus;
  let sentClass = 'is-flat';
  if (signal.sentiment === 'BULLISH') {
    SentIcon = ArrowUpRight;
    sentClass = 'is-up';
  } else if (signal.sentiment === 'BEARISH') {
    SentIcon = ArrowDownRight;
    sentClass = 'is-down';
  }

  const riskClass = signal.risk === 'LOW' ? 'risk-low' : signal.risk === 'HIGH' ? 'risk-high' : 'risk-mid';

  const actionClass =
    signal.action === 'BUY' ? 'buy' : signal.action === 'SELL' || signal.action === 'EXIT' ? 'sell' : signal.action === 'HOLD' ? 'hold' : 'wait';

  const val = (v?: number, c = '') => (v != null && v > 0 ? <span className={`ca-goal-value ${c}`}>{`$${v.toFixed(2)}`}</span> : <span className="ca-goal-value is-none">—</span>);

  return (
    <button className={`ca-card ${active ? 'is-active' : ''}`} onClick={onClick}>
      <div className="ca-cardtop">
        <div className="ca-ticker-wrap">
          <div className="ca-tickerline">
            <span className="ca-ticker">{signal.ticker}</span>
            <span className={`ca-sentiment ${sentClass}`}>
              <SentIcon /> {signal.sentiment === 'BULLISH' ? 'Bullish' : signal.sentiment === 'BEARISH' ? 'Bearish' : 'Neutral'}
            </span>
          </div>
          <div className="ca-chips">
            <span className="ca-chip">{signal.category}</span>
            <span className={`ca-chip ${riskClass}`}>{signal.risk} risk</span>
          </div>
        </div>
        <div className="ca-router">
          <Ring score={signal.score} />
        </div>
      </div>

      <div className="ca-headline">{signal.title}</div>

      <div className="ca-goal">
        <div className="ca-goal-cell">
          <div className="ca-goal-label">Entry</div>
          {val(signal.targetEntry, 'is-up')}
        </div>
        <div className="ca-goal-cell">
          <div className="ca-goal-label">Exit</div>
          {val(signal.targetExit, 'is-mid')}
        </div>
        <div className="ca-goal-cell">
          <div className="ca-goal-label">Stop</div>
          {val(signal.stopLoss, 'is-down')}
        </div>
      </div>

      <div className="ca-cardfoot">
        <span className={`ca-action ${actionClass}`}>{signal.action}</span>
        {signal.rsi != null && (
          <span className="ca-rsi">
            RSI <b>{signal.rsi.toFixed(1)}</b>
          </span>
        )}
      </div>
    </button>
  );
}