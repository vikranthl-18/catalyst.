'use client';

import { useEffect, useState } from 'react';
import { ArrowLeft, RefreshCw, X } from 'lucide-react';
import { analyzeTicker, type AnalysisResult, type CatalogSignal } from '@/lib/api';

function scoreColor(score: number) {
  if (score >= 70) return '#57d39a';
  if (score <= 30) return '#f2657e';
  return '#9fb3c8';
}

function ringColor(score: number) {
  if (score >= 70) return '#57d39a';
  if (score <= 30) return '#f2657e';
  return '#9fb3c8';
}

const G = 100;
const GR = 34;
const GC = 2 * Math.PI * GR;

function LargeGauge({ score }: { score: number }) {
  const color = ringColor(score);
  return (
    <div className="ca-ring" style={{ width: G, height: G }}>
      <svg width={G} height={G} viewBox={`0 0 ${G} ${G}`}>
        <circle cx={G / 2} cy={G / 2} r={GR} fill="none" stroke="rgba(255,255,255,0.08)" strokeWidth="6" />
        <circle
          cx={G / 2}
          cy={G / 2}
          r={GR}
          fill="none"
          stroke={color}
          strokeWidth="6"
          strokeLinecap="round"
          strokeDasharray={GC}
          strokeDashoffset={GC - (GC * score) / 100}
          transform={`rotate(-90 ${G / 2} ${G / 2})`}
          style={{ transition: 'stroke-dashoffset 0.5s ease' }}
        />
      </svg>
      <div className="ca-ring-num" style={{ fontSize: 22 }}>{score}</div>
    </div>
  );
}

const fmt = (v?: number) => (v != null && Number.isFinite(v) && v > 0 ? `$${v.toFixed(2)}` : '—');

export function DetailPanel({ signal, onClose }: { signal: CatalogSignal; onClose: () => void }) {
  const [busy, setBusy] = useState(false);
  const [detail, setDetail] = useState<AnalysisResult | null>(null);
  const fresh = !signal.raw.title;

  const run = async () => {
    if (!signal.ticker) return;
    setBusy(true);
    setDetail(null);
    const result = await analyzeTicker(signal.ticker);
    setDetail(result);
    setBusy(false);
  };

  useEffect(() => {
    setDetail(null);
    setBusy(false);
    if (fresh && signal.ticker) run();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [signal.ticker, signal.title]);

  const displayScore = detail?.score ?? signal.score;
  const displayAdvice = detail?.advice || signal.advice;
  const displayNews = detail?.news || [];
  const sentColor = ringColor(displayScore);

  return (
    <div className="ca-detail">
      <div className="ca-detailbar">
        <button className="ca-back" onClick={onClose}>
          <ArrowLeft />
          <span>Back</span>
        </button>
        <div className="ca-detailbar-spacer" />
        <div className="ca-detitle">Signal detail</div>
        <button className="ca-iconbtn" onClick={onClose} title="Close" style={{ marginLeft: 4 }}>
          <X />
        </button>
      </div>

      <div className="ca-detailbody">
        <div className="ca-herocards">
          <div className="ca-heroline">
            <LargeGauge score={displayScore} />
            <div className="ca-heroinfo">
              <div className="ca-heroticker">
                <h1>{signal.ticker || 'Market'}</h1>
                <span className="ca-herosent" style={{ color: sentColor, background: `${sentColor}1f` }}>
                  {signal.sentiment}
                </span>
              </div>
              <div className="ca-herosub">{signal.category} · {signal.risk} risk</div>
              <div className="ca-heroaction" style={{ color: sentColor }}>
                {signal.action}
                <span className="ca-iaction">recommended action</span>
              </div>
            </div>
          </div>
          <div className="ca-herohead">{signal.title || 'Fresh analysis is running against the latest available headlines.'}</div>
        </div>

        {displayAdvice && (
          <div className="ca-section">
            <div className="ca-section-label" style={{ color: '#57d39a' }}>Catalyst read</div>
            <p className="ca-section-copy">{displayAdvice}</p>
          </div>
        )}

        <div className="ca-metrics" style={{ marginTop: 14 }}>
          <div className="ca-metric">
            <div className="ca-metric-label">Entry</div>
            <div className="ca-metric-value" style={{ color: '#57d39a' }}>{fmt(signal.targetEntry)}</div>
          </div>
          <div className="ca-metric">
            <div className="ca-metric-label">Exit</div>
            <div className="ca-metric-value" style={{ color: '#82b4e8' }}>{fmt(signal.targetExit)}</div>
          </div>
          <div className="ca-metric">
            <div className="ca-metric-label">Stop</div>
            <div className="ca-metric-value" style={{ color: '#f2657e' }}>{fmt(signal.stopLoss)}</div>
          </div>
          <div className="ca-metric">
            <div className="ca-metric-label">RSI</div>
            <div className="ca-metric-value">{signal.rsi != null ? signal.rsi.toFixed(1) : '—'}</div>
          </div>
        </div>

        {signal.rsi != null && (
          <div className="ca-section">
            <div className="ca-section-label" style={{ color: '#f4f7fb' }}>Momentum gauge</div>
            <div className="ca-gaugebar">
              <span style={{ width: `${Math.max(2, Math.min(100, signal.rsi))}%` }} />
            </div>
            <div className="ca-gaugefoot">
              <span>Oversold</span>
              <span style={{ color: '#57d39a' }}>{signal.rsi.toFixed(1)} / 100</span>
              <span>Overbought</span>
            </div>
          </div>
        )}

        <button className="ca-primary" onClick={run} disabled={busy || !signal.ticker}>
          {busy ? <RefreshCw className="spin" /> : <RefreshCw />}
          {busy ? 'Analyzing latest headlines…' : `Run fresh analysis`}
        </button>

        {busy && <div className="ca-center" style={{ flexDirection: 'row', padding: '18px 0' }}>
          <span className="ca-spinner" style={{ width: 16, height: 16, borderWidth: 2 }} />
          <span className="ca-center-sub">Comparing news, price action, and risk factors</span>
        </div>}

        {detail && !busy && (
          <div className="ca-section">
            <div className="ca-newshead">
              <div className="ca-section-label" style={{ color: '#f4f7fb' }}>Latest headlines</div>
              <div style={{ fontSize: 10, fontFamily: 'ui-monospace, monospace', color: '#6b7480' }}>{displayNews.length} scored</div>
            </div>
            <div className="ca-news">
              {displayNews.map((item, index) => (
                <div className="ca-newsitem" key={`${item.title}-${index}`}>
                  <span className="ca-newsscore" style={{ color: scoreColor(item.score), background: `${scoreColor(item.score)}1a` }}>
                    {item.score}
                  </span>
                  <div className="flex-1 min-w-0">
                    <div className="ca-newstitle">{item.title}</div>
                    {item.category && <div className="ca-newscat">{item.category}</div>}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}