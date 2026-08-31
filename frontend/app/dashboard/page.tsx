'use client';

import './dashboard.css';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { useSession } from 'next-auth/react';
import { Activity, Bell, ChevronRight, Crosshair, ScanLine, Search, Settings, ShieldCheck, SlidersHorizontal, User, Wifi, Zap, ArrowRight } from 'lucide-react';
import { WatchlistPanel } from '@/components/WatchlistPanel';
import { DetailPanel } from '@/components/DetailPanel';
import type { CatalogSignal } from '@/lib/api';

type AppTab = 'signals' | 'analyze' | 'alerts' | 'settings';

const EMPTY_SIGNAL = (ticker: string): CatalogSignal => ({
  ticker,
  title: '',
  score: 50,
  category: 'Fresh analysis',
  sentiment: 'NEUTRAL',
  risk: 'MEDIUM',
  action: 'HOLD',
  advice: '',
  raw: { title: '', score: 50 },
});

export default function DashboardApp() {
  const { data: session, status } = useSession();
  const [tab, setTab] = useState<AppTab>('signals');
  const [selected, setSelected] = useState<CatalogSignal | null>(null);

  const openTicker = (ticker: string) => {
    setSelected(EMPTY_SIGNAL(ticker));
    setTab('signals');
  };

  const closeDetail = () => setSelected(null);

  return (
    <div className="catalyst-app flex h-dvh w-full overflow-hidden text-slate-100">
      <Rail tab={tab} onChange={setTab} />

      <div className="relative flex min-w-0 flex-1 flex-col">
        <header className="ca-appbar">
          <div className="ca-brand">
            <div className="ca-brand-mark">C</div>
            <div>
              <div className="ca-brand-name">Catalyst</div>
              <div className="ca-brand-status" style={{ color: '#57d39a' }}>Live scan</div>
            </div>
          </div>
          <div className="ca-appbar-spacer" />
          {status === 'authenticated' ? (
            <div className="ca-avatar" title={session?.user?.email || 'Account'}>
              {session?.user?.email?.charAt(0).toUpperCase() || 'U'}
            </div>
          ) : (
            <Link href="/join" className="ca-join">Join beta</Link>
          )}
        </header>

        <main className="relative min-h-0 flex-1 overflow-hidden pb-[78px] lg:pb-0" style={{ background: '#0a0e15' }}>
          {tab === 'signals' && (
            <div className="flex h-full min-h-0">
              <section className="min-w-0 flex-1">
                <WatchlistPanel
                  selectedKey={selected?.ticker || null}
                  onSelect={(signal) => setSelected((current) => (current?.ticker === signal.ticker ? null : signal))}
                  onAnalyzeBlank={() => setTab('analyze')}
                />
              </section>
              {selected && (
                <div className="absolute inset-0 z-40 lg:static lg:ml-auto lg:h-full lg:w-[430px] lg:shrink-0 lg:border-l" style={{ borderColor: 'rgba(255,255,255,0.07)', background: '#0a0e15' }}>
                  <DetailPanel signal={selected} onClose={closeDetail} />
                </div>
              )}
            </div>
          )}
          {tab === 'analyze' && <AnalyzeScreen onAnalyze={openTicker} />}
          {tab === 'alerts' && <AlertsScreen onOpenSignals={() => setTab('signals')} />}
          {tab === 'settings' && <SettingsScreen sessionEmail={session?.user?.email || null} />}
        </main>

        <MobileTabs tab={tab} onChange={setTab} />
      </div>
    </div>
  );
}

/* ---------------------------------------------------------------- Desktop rail */
function Rail({ tab, onChange }: { tab: AppTab; onChange: (tab: AppTab) => void }) {
  return (
    <aside className="ca-rail">
      <div className="ca-rail-head" style={{ display: 'flex', alignItems: 'center', gap: 11, padding: '0 18px', height: 72, borderBottom: '1px solid rgba(255,255,255,0.07)' }}>
        <div className="ca-brand-mark">C</div>
        <div>
          <div className="ca-brand-name">Catalyst</div>
          <div style={{ fontSize: 9, letterSpacing: '0.16em', textTransform: 'uppercase', color: '#6b7480', marginTop: 4 }}>Market intelligence</div>
        </div>
      </div>

      <div style={{ flex: '1 1 auto', padding: '18px 12px' }}>
        <div style={{ padding: '0 10px 8px', fontSize: 9, fontWeight: 700, letterSpacing: '0.16em', textTransform: 'uppercase', color: '#6b7480' }}>Workspace</div>
        <RailButton active={tab === 'signals'} icon={<Activity />} label="Signal feed" onClick={() => onChange('signals')} />
        <RailButton active={tab === 'analyze'} icon={<ScanLine />} label="Deep analysis" onClick={() => onChange('analyze')} />
        <RailButton active={tab === 'alerts'} icon={<Bell />} label="Alert center" onClick={() => onChange('alerts')} badge="3" />
        <div style={{ padding: '22px 10px 8px', fontSize: 9, fontWeight: 700, letterSpacing: '0.16em', textTransform: 'uppercase', color: '#6b7480' }}>Account</div>
        <RailButton active={tab === 'settings'} icon={<Settings />} label="Preferences" onClick={() => onChange('settings')} />
      </div>

      <div style={{ padding: 16 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 11, fontWeight: 600, color: '#57d39a' }}>
          <span style={{ width: 6, height: 6, borderRadius: '50%', background: '#34d399', boxShadow: '0 0 8px rgba(52,211,153,0.7)' }} />
          Systems operational
        </div>
        <div style={{ marginTop: 6, fontSize: 10, lineHeight: 1.5, color: '#6b7480' }}>News feed and technical engine connected.</div>
      </div>
    </aside>
  );
}

function RailButton({ active, icon, label, onClick, badge }: { active: boolean; icon: React.ReactNode; label: string; onClick: () => void; badge?: string }) {
  return (
    <button
      onClick={onClick}
      style={{
        display: 'flex', alignItems: 'center', gap: 11, width: '100%', height: 42, padding: '0 12px', marginBottom: 2,
        borderRadius: 12, border: '1px solid transparent', cursor: 'pointer',
        background: active ? 'rgba(255,255,255,0.07)' : 'transparent',
        color: active ? '#f4f7fb' : '#a6aebc', fontSize: 13, fontWeight: 600,
        transition: 'background 0.15s ease, color 0.15s ease',
      }}
    >
      <span style={{ color: active ? '#34d399' : '#a6aebc', display: 'grid', placeItems: 'center' }}>{icon}</span>
      <span style={{ flex: '1 1 auto', textAlign: 'left' }}>{label}</span>
      {badge && (
        <span style={{ borderRadius: 99, background: 'rgba(242,101,126,0.18)', color: '#f2657e', fontSize: 9, fontWeight: 700, padding: '1px 7px' }}>{badge}</span>
      )}
    </button>
  );
}

/* ---------------------------------------------------------------- Mobile tabs */
function MobileTabs({ tab, onChange }: { tab: AppTab; onChange: (tab: AppTab) => void }) {
  const items: Array<{ id: AppTab; label: string; icon: React.ReactNode }> = [
    { id: 'signals', label: 'Signals', icon: <Activity /> },
    { id: 'analyze', label: 'Analyze', icon: <ScanLine /> },
    { id: 'alerts', label: 'Alerts', icon: <Bell /> },
    { id: 'settings', label: 'Settings', icon: <Settings /> },
  ];
  return (
    <nav className="ca-tabs">
      {items.map((item) => {
        const active = tab === item.id;
        return (
          <button key={item.id} className={`ca-tabin ${active ? 'is-active' : ''}`} onClick={() => onChange(item.id)}>
            <span className="ca-pill">{item.icon}</span>
            <span>{item.label}</span>
          </button>
        );
      })}
    </nav>
  );
}

/* ---------------------------------------------------------------- Analyze */
function AnalyzeScreen({ onAnalyze }: { onAnalyze: (ticker: string) => void }) {
  const [ticker, setTicker] = useState('');
  const quick = ['NVDA', 'TSLA', 'AAPL', 'MSFT'];
  const submit = (event: React.FormEvent) => {
    event.preventDefault();
    if (ticker.trim()) onAnalyze(ticker.trim().toUpperCase());
  };
  return (
    <div className="h-full overflow-y-auto">
      <div className="ca-analyze-page">
        <div className="ca-pagewrap">
          <div className="ca-eyebrowrow" style={{ color: '#57d39a' }}>
            <ScanLine /> Research desk
          </div>
          <div className="ca-title" style={{ fontSize: 26, marginTop: 12 }}>Find the next move.</div>
          <p style={{ marginTop: 10, fontSize: 13, lineHeight: 1.6, color: '#a6aebc', maxWidth: 420 }}>
            Run a fresh news and technical analysis on any ticker before you make a decision.
          </p>

          <form onSubmit={submit} className="ca-filterrow" style={{ marginTop: 26 }}>
            <div className="ca-search">
              <Search />
              <input value={ticker} onChange={(e) => setTicker(e.target.value.toUpperCase())} placeholder="Enter a ticker, e.g. NVDA" style={{ height: 48, fontSize: 14 }} autoFocus />
            </div>
            <button type="submit" disabled={!ticker.trim()} className="ca-iconbtn" style={{ width: 48, height: 48, flexBasis: 48, color: 'rgba(6,35,26,1)', background: '#34d399', borderColor: 'transparent' }} title="Analyze ticker">
              <ArrowRight style={{ width: 18, height: 18 }} />
            </button>
          </form>

          <div style={{ marginTop: 26 }}>
            <div style={{ fontSize: 9, fontWeight: 700, letterSpacing: '0.16em', textTransform: 'uppercase', color: '#6b7480' }}>Quick research</div>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2,1fr)', gap: 10, marginTop: 12 }}>
              {quick.map((symbol) => (
                <button key={symbol} onClick={() => onAnalyze(symbol)} className="ca-segmented" style={{ background: '#121820', border: '1px solid rgba(255,255,255,0.07)', borderRadius: 13, alignItems: 'center', justifyContent: 'space-between', padding: '14px' }}>
                  <span style={{ fontSize: 14, fontWeight: 650, color: '#f4f7fb' }}>{symbol}</span>
                  <ChevronRight style={{ width: 16, height: 16, color: '#6b7480' }} />
                </button>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

/* ---------------------------------------------------------------- Alerts */
function AlertsScreen({ onOpenSignals }: { onOpenSignals: () => void }) {
  return (
    <div className="h-full overflow-y-auto">
      <div className="ca-analyze-page">
        <div className="ca-pagewrap">
          <div className="ca-eyebrowrow" style={{ color: '#f2657e' }}>
            <Bell /> Alert center
          </div>
          <div className="ca-title" style={{ fontSize: 26, marginTop: 12 }}>Stay ahead of risk.</div>
          <p style={{ marginTop: 10, fontSize: 13, color: '#a6aebc' }}>Your signal triggers and delivery status in one place.</p>

          <div style={{ display: 'flex', marginTop: 24, gap: 12 }}>
            <div className="ca-section" style={{ flex: '1 1 auto', marginTop: 0 }}>
              <div className="ca-news-item-label" style={{ fontSize: 9, fontWeight: 700, letterSpacing: '0.12em', textTransform: 'uppercase', color: '#6b7480' }}>Active rules</div>
              <div style={{ fontSize: 28, fontWeight: 750, marginTop: 6, color: '#f2657e' }}>03</div>
            </div>
          </div>

          <div style={{ marginTop: 14 }}>
            <AlertRow title="High-risk threshold" text="Notify when a signal crosses the exit threshold." active />
            <AlertRow title="New market catalyst" text="Watch for high-impact financial headlines." active />
            <AlertRow title="Weekly digest" text="A summary of your tracked signals every Monday." active={false} />
          </div>

          <button onClick={onOpenSignals} className="ca-analyze-create">
            <Bell /> Review current signals
          </button>
        </div>
      </div>
    </div>
  );
}

function AlertRow({ title, text, active }: { title: string; text: string; active: boolean }) {
  return (
    <div className="ca-newsitem" style={{ marginTop: 10 }}>
      <span className="ca-newsscore" style={{ background: active ? 'rgba(52,211,153,0.12)' : 'rgba(255,255,255,0.05)', color: active ? '#57d39a' : '#6b7480' }}><Bell /></span>
      <div style={{ flex: '1 1 auto', minWidth: 0 }}>
        <div style={{ fontSize: 12, fontWeight: 650, color: '#f4f7fb' }}>{title}</div>
        <div style={{ marginTop: 4, fontSize: 11, lineHeight: 1.5, color: '#6b7480' }}>{text}</div>
      </div>
      <span style={{ flex: '0 0 auto', width: 8, height: 8, borderRadius: '50%', background: active ? '#34d399' : '#2b3340', marginTop: 5 }} />
    </div>
  );
}

/* ---------------------------------------------------------------- Settings */
function SettingsScreen({ sessionEmail }: { sessionEmail: string | null }) {
  return (
    <div className="h-full overflow-y-auto">
      <div className="ca-analyze-page">
        <div className="ca-pagewrap">
          <div className="ca-eyebrowrow" style={{ color: '#a6aebc' }}>
            <Settings /> Preferences
          </div>
          <div className="ca-title" style={{ fontSize: 26, marginTop: 12 }}>Your workspace.</div>
          <p style={{ marginTop: 10, fontSize: 13, color: '#a6aebc' }}>Tune how Catalyst surfaces opportunities and risk.</p>

          <div style={{ marginTop: 24 }}>
            <SettingRow icon={<User />} label="Account" value={sessionEmail || 'Guest session'} />
            <SettingRow icon={<SlidersHorizontal />} label="Default strategy" value="Volatility / Options" />
            <SettingRow icon={<Crosshair />} label="Analysis horizon" value="1 week" />
            <SettingRow icon={<Wifi />} label="Data connection" value="Live and connected" good />
          </div>

          <div className="ca-section" style={{ border: '1px solid rgba(52,211,153,0.25)', background: 'rgba(52,211,153,0.06)' }}>
            <div style={{ display: 'flex', gap: 11, alignItems: 'flex-start' }}>
              <ShieldCheck style={{ color: '#57d39a', width: 18, height: 18, flex: '0 0 auto', marginTop: 1 }} />
              <div>
                <div style={{ fontSize: 13, fontWeight: 650, color: '#a7f3d0' }}>Paper-trading environment</div>
                <p style={{ marginTop: 5, fontSize: 11, lineHeight: 1.6, color: '#6b7480' }}>Catalyst is currently configured for analysis and paper-trading workflows. Your capital stays outside this terminal.</p>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

function SettingRow({ icon, label, value, good }: { icon: React.ReactNode; label: string; value: string; good?: boolean }) {
  return (
    <div className="ca-newsitem" style={{ marginTop: 10, alignItems: 'center' }}>
      <span style={{ color: '#a6aebc', display: 'grid', placeItems: 'center' }}>{icon}</span>
      <span style={{ fontSize: 12, fontWeight: 650, color: '#f4f7fb', flex: '1 1 auto' }}>{label}</span>
      <span style={{ fontSize: 11, color: good ? '#57d39a' : '#6b7480', textAlign: 'right' }}>{value}</span>
      <ChevronRight style={{ width: 15, height: 15, color: '#2b3340' }} />
    </div>
  );
}