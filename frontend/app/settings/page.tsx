'use client';

import { useState, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import { useSession, signOut } from 'next-auth/react';
import { API_BASE } from '@/lib/api';

interface UserPreferences {
    email: string;
    phone: string | null;
    watchlist: Array<{
        ticker: string;
        strategy: string;
        timeframe: string;
    }>;
}

export default function SettingsPage() {
    const router = useRouter();
    const { data: session, status } = useSession();

    const [preferences, setPreferences] = useState<UserPreferences | null>(null);
    const [loading, setLoading] = useState(true);
    const [saving, setSaving] = useState(false);
    const [error, setError] = useState('');
    const [success, setSuccess] = useState('');

    // Editable fields
    const [phone, setPhone] = useState('');
    const [strategy, setStrategy] = useState('OPTIONS');
    const [timeframe, setTimeframe] = useState('1-week');
    const [newTicker, setNewTicker] = useState('');
    const [tickers, setTickers] = useState<string[]>([]);
    const [notifsEnabled, setNotifsEnabled] = useState(true);
    const [togglingNotifs, setTogglingNotifs] = useState(false);

    // Redirect if not authenticated
    useEffect(() => {
        if (status === 'unauthenticated') {
            router.push('/auth/signin?callbackUrl=/settings');
        }
    }, [status, router]);

    // Fetch user preferences
    useEffect(() => {
        if (session?.user?.email) {
            fetchPreferences();
            fetchNotifStatus();
        }
    }, [session]);

    const fetchNotifStatus = async () => {
        try {
            const res = await fetch(`${API_BASE}/users/notifications/status?email=${encodeURIComponent(session!.user!.email!)}`);
            if (res.ok) {
                const data = await res.json();
                setNotifsEnabled(data.enabled);
            }
        } catch (err) {
            console.error('Failed to fetch notification status');
        }
    };

    const fetchPreferences = async () => {
        try {
            const res = await fetch(`${API_BASE}/user/preferences?email=${encodeURIComponent(session!.user!.email!)}`);
            if (res.ok) {
                const data = await res.json();
                setPreferences(data);
                setPhone(data.phone || '');
                if (data.watchlist && data.watchlist.length > 0) {
                    setStrategy(data.watchlist[0].strategy || 'OPTIONS');
                    setTimeframe(data.watchlist[0].timeframe || '1-week');
                    setTickers(data.watchlist.map((w: { ticker: string }) => w.ticker));
                }
            }
        } catch (err) {
            setError('Failed to load preferences');
        } finally {
            setLoading(false);
        }
    };

    const handleSave = async () => {
        setSaving(true);
        setError('');
        setSuccess('');

        try {
            const res = await fetch(`${API_BASE}/user/preferences`, {
                method: 'PUT',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    email: session!.user!.email,
                    phone: phone || null,
                    strategy,
                    timeframe,
                    tickers,
                }),
            });

            if (res.ok) {
                setSuccess('Preferences saved successfully!');
                setTimeout(() => setSuccess(''), 3000);
            } else {
                const data = await res.json();
                setError(data.detail || 'Failed to save preferences');
            }
        } catch (err) {
            setError('Failed to save preferences');
        } finally {
            setSaving(false);
        }
    };

    const addTicker = () => {
        const ticker = newTicker.toUpperCase().trim();
        if (ticker && !tickers.includes(ticker)) {
            setTickers([...tickers, ticker]);
            setNewTicker('');
        }
    };

    const removeTicker = (tickerToRemove: string) => {
        setTickers(tickers.filter(t => t !== tickerToRemove));
    };

    const handleToggleNotifs = async () => {
        setTogglingNotifs(true);
        setError('');
        try {
            const res = await fetch(`${API_BASE}/users/notifications/toggle`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ email: session!.user!.email }),
            });

            if (res.ok) {
                const data = await res.json();
                setNotifsEnabled(data.enabled);
                setSuccess(`Notifications successfully ${data.enabled ? 'restarted' : 'paused'}! Check your email for confirmation.`);
                setTimeout(() => setSuccess(''), 5000);
            } else {
                setError('Failed to toggle notifications');
            }
        } catch (err) {
            setError('Failed to connect to the server');
        } finally {
            setTogglingNotifs(false);
        }
    };

    if (status === 'loading' || loading) {
        return (
            <div className="landing-page" style={{ minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                <div className="animate-spin rounded-full h-12 w-12 border-t-2 border-b-2 border-soft-green"></div>
            </div>
        );
    }

    return (
        <div className="landing-page" style={{ minHeight: '100vh', display: 'flex', flexDirection: 'column', alignItems: 'center', padding: '2rem' }}>
            {/* Animated Background */}
            <svg className="hero-bg" viewBox="0 0 1000 1000" preserveAspectRatio="xMidYMid slice">
                <circle cx="200" cy="200" r="150"></circle>
                <circle cx="800" cy="300" r="120"></circle>
                <circle cx="400" cy="700" r="180"></circle>
                <circle cx="900" cy="800" r="100"></circle>
            </svg>

            <div className="container" style={{ maxWidth: '700px', width: '100%' }}>
                {/* Header */}
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '2rem' }}>
                    <div className="logo" style={{ cursor: 'pointer' }} onClick={() => router.push('/')}>
                        Catalyst
                    </div>
                    <div style={{ display: 'flex', gap: '1rem', alignItems: 'center' }}>
                        <span style={{ color: 'var(--medium-gray)', fontSize: '0.9rem' }}>{session?.user?.email}</span>
                        <button
                            onClick={() => signOut({ callbackUrl: '/' })}
                            className="btn"
                            style={{ padding: '0.5rem 1rem', fontSize: '0.85rem' }}
                        >
                            Sign Out
                        </button>
                    </div>
                </div>

                <div className="cta" style={{ padding: '2.5rem' }}>
                    <h2 style={{ fontSize: '1.75rem', marginBottom: '0.5rem' }}>Account Settings</h2>
                    <p style={{ color: 'var(--medium-gray)', marginBottom: '2rem' }}>Manage your alert preferences and watchlist</p>

                    {error && (
                        <div style={{ background: 'rgba(255, 100, 100, 0.1)', color: '#ff6464', padding: '0.75rem', borderRadius: '10px', marginBottom: '1rem', fontSize: '0.9rem' }}>
                            {error}
                        </div>
                    )}

                    {success && (
                        <div style={{ background: 'rgba(100, 255, 218, 0.1)', color: 'var(--soft-green)', padding: '0.75rem', borderRadius: '10px', marginBottom: '1rem', fontSize: '0.9rem' }}>
                            {success}
                        </div>
                    )}

                    {/* Phone Number */}
                    <div style={{ marginBottom: '2rem' }}>
                        <label style={{ display: 'block', marginBottom: '0.5rem', fontWeight: 600 }}>Phone Number (for SMS alerts)</label>
                        <input
                            type="tel"
                            placeholder="Enter phone number"
                            value={phone}
                            onChange={(e) => setPhone(e.target.value)}
                            style={{ borderRadius: '15px', width: '100%' }}
                        />
                    </div>

                    {/* Strategy */}
                    <div style={{ marginBottom: '2rem' }}>
                        <label style={{ display: 'block', marginBottom: '0.5rem', fontWeight: 600 }}>Trading Strategy</label>
                        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem' }}>
                            <button
                                onClick={() => setStrategy('OPTIONS')}
                                className="btn"
                                style={{
                                    padding: '1rem',
                                    borderRadius: '15px',
                                    border: strategy === 'OPTIONS' ? '2px solid var(--soft-green)' : '2px solid transparent',
                                    background: strategy === 'OPTIONS' ? 'rgba(100, 255, 218, 0.1)' : undefined,
                                }}
                            >
                                <i className="fas fa-chart-line" style={{ marginRight: '8px' }}></i>
                                Volatility / Options
                            </button>
                            <button
                                onClick={() => setStrategy('LONG_TERM')}
                                className="btn"
                                style={{
                                    padding: '1rem',
                                    borderRadius: '15px',
                                    border: strategy === 'LONG_TERM' ? '2px solid var(--soft-green)' : '2px solid transparent',
                                    background: strategy === 'LONG_TERM' ? 'rgba(100, 255, 218, 0.1)' : undefined,
                                }}
                            >
                                <i className="fas fa-shield-halved" style={{ marginRight: '8px' }}></i>
                                Long Term / Stocks
                            </button>
                        </div>
                    </div>

                    {/* Timeframe */}
                    <div style={{ marginBottom: '2rem' }}>
                        <label style={{ display: 'block', marginBottom: '0.5rem', fontWeight: 600 }}>Trading Horizon</label>
                        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.5rem' }}>
                            {[
                                { value: 'all', label: 'AI Pick' },
                                { value: '1-day', label: '1 Day' },
                                { value: '1-week', label: '1 Week' },
                                { value: '1-month', label: '1 Month' },
                            ].map((tf) => (
                                <button
                                    key={tf.value}
                                    onClick={() => setTimeframe(tf.value)}
                                    className="btn"
                                    style={{
                                        padding: '0.75rem',
                                        borderRadius: '10px',
                                        fontSize: '0.85rem',
                                        border: timeframe === tf.value ? '2px solid var(--soft-green)' : '2px solid transparent',
                                        background: timeframe === tf.value ? 'rgba(100, 255, 218, 0.1)' : undefined,
                                    }}
                                >
                                    {tf.label}
                                </button>
                            ))}
                        </div>
                    </div>

                    {/* Watchlist */}
                    <div style={{ marginBottom: '2rem' }}>
                        <label style={{ display: 'block', marginBottom: '0.5rem', fontWeight: 600 }}>Watched Stocks</label>
                        <div style={{ display: 'flex', gap: '0.5rem', marginBottom: '1rem' }}>
                            <input
                                type="text"
                                placeholder="Add ticker (e.g. TSLA)"
                                value={newTicker}
                                onChange={(e) => setNewTicker(e.target.value.toUpperCase())}
                                onKeyPress={(e) => e.key === 'Enter' && addTicker()}
                                style={{ borderRadius: '15px', flex: 1 }}
                            />
                            <button onClick={addTicker} className="btn btn-primary" style={{ borderRadius: '15px', padding: '0 1.5rem' }}>
                                Add
                            </button>
                        </div>
                        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem' }}>
                            {tickers.length === 0 ? (
                                <span style={{ color: 'var(--dark-gray)', fontSize: '0.9rem' }}>No stocks added yet. Add "ALL" to monitor the entire market.</span>
                            ) : (
                                tickers.map((ticker) => (
                                    <span
                                        key={ticker}
                                        style={{
                                            background: 'rgba(100, 255, 218, 0.15)',
                                            color: 'var(--soft-green)',
                                            padding: '0.4rem 0.8rem',
                                            borderRadius: '20px',
                                            display: 'flex',
                                            alignItems: 'center',
                                            gap: '8px',
                                            fontSize: '0.9rem',
                                        }}
                                    >
                                        {ticker}
                                        <button
                                            onClick={() => removeTicker(ticker)}
                                            style={{ background: 'none', border: 'none', color: 'var(--soft-green)', cursor: 'pointer', padding: 0 }}
                                        >
                                            <i className="fas fa-times"></i>
                                        </button>
                                    </span>
                                ))
                            )}
                        </div>
                    </div>

                    {/* Notification Toggle */}
                    <div style={{ marginBottom: '2rem', padding: '1.5rem', borderRadius: '15px', background: 'rgba(255, 255, 255, 0.05)', border: '1px solid rgba(255, 255, 255, 0.1)' }}>
                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                            <div>
                                <h4 style={{ marginBottom: '0.25rem' }}>Push Notifications</h4>
                                <p style={{ fontSize: '0.85rem', color: 'var(--medium-gray)' }}>
                                    {notifsEnabled ? 'AI alerts are currently ACTIVE.' : 'Notifications are currently PAUSED.'}
                                </p>
                            </div>
                            <button
                                onClick={handleToggleNotifs}
                                className="btn"
                                disabled={togglingNotifs}
                                style={{
                                    padding: '0.6rem 1.2rem',
                                    borderRadius: '12px',
                                    fontSize: '0.85rem',
                                    background: notifsEnabled ? 'rgba(255, 100, 100, 0.1)' : 'rgba(100, 255, 218, 0.1)',
                                    color: notifsEnabled ? '#ff6464' : 'var(--soft-green)',
                                    border: notifsEnabled ? '1px solid #ff6464' : '1px solid var(--soft-green)',
                                }}
                            >
                                {togglingNotifs ? 'Processing...' : notifsEnabled ? 'Stop Notifications' : 'Restart Notifications'}
                            </button>
                        </div>
                    </div>

                    {/* Save Button */}
                    <button
                        onClick={handleSave}
                        className="btn btn-primary"
                        disabled={saving}
                        style={{ width: '100%', borderRadius: '15px', padding: '1rem' }}
                    >
                        {saving ? 'Saving...' : 'Save Changes'}
                    </button>
                </div>

                <p style={{ textAlign: 'center', marginTop: '2rem', color: 'var(--dark-gray)', fontSize: '0.85rem' }}>
                    &copy; 2026 Catalyst AI. All information is for educational purposes.
                </p>
            </div>
        </div>
    );
}
