'use client';
import { useState, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import { signIn, useSession } from 'next-auth/react';
import { API_BASE } from '@/lib/api';

export default function JoinBeta() {
    const router = useRouter();
    const { data: session, status } = useSession();

    // Step 0 = Account Creation, then 1-4 are trading preferences
    const [step, setStep] = useState(0);
    const [strategy, setStrategy] = useState("");
    const [scope, setScope] = useState("");
    const [ticker, setTicker] = useState("");
    const [email, setEmail] = useState("");
    const [password, setPassword] = useState("");
    const [confirmPassword, setConfirmPassword] = useState("");
    const [phone, setPhone] = useState("");
    const [timeframe, setTimeframe] = useState("1-week");
    const [authStatus, setAuthStatus] = useState<'idle' | 'loading' | 'error'>('idle');
    const [authError, setAuthError] = useState('');
    const [subscribeStatus, setSubscribeStatus] = useState<'idle' | 'loading' | 'success' | 'error'>('idle');

    // If user is already authenticated, skip to step 1
    useEffect(() => {
        if (status === 'authenticated' && step === 0) {
            setEmail(session?.user?.email || '');
            setStep(1);
        }
    }, [status, session, step]);

    const handleCreateAccount = async (e: React.FormEvent) => {
        e.preventDefault();
        setAuthStatus('loading');
        setAuthError('');

        if (password !== confirmPassword) {
            setAuthError('Passwords do not match');
            setAuthStatus('error');
            return;
        }

        if (password.length < 6) {
            setAuthError('Password must be at least 6 characters');
            setAuthStatus('error');
            return;
        }

        try {
            // Register with backend
            const res = await fetch(`${API_BASE}/auth/register`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ email, password, phone }),
            });

            if (!res.ok) {
                const data = await res.json();
                setAuthError(data.detail || 'Registration failed');
                setAuthStatus('error');
                return;
            }

            // Sign in after registration
            const signInResult = await signIn('credentials', {
                email,
                password,
                redirect: false,
            });

            if (signInResult?.error) {
                setAuthError('Account created but sign-in failed. Please try signing in.');
                setAuthStatus('error');
            } else {
                setAuthStatus('idle');
                setStep(1);
            }
        } catch (err) {
            setAuthError('Something went wrong. Please try again.');
            setAuthStatus('error');
        }
    };

    const handleGoogleSignIn = () => {
        signIn('google', { callbackUrl: '/join?step=1' });
    };

    const handleSubscribe = async (e: React.FormEvent) => {
        e.preventDefault();
        setSubscribeStatus('loading');

        const userEmail = session?.user?.email || email;

        try {
            const res = await fetch(`${API_BASE}/subscribe`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    email: userEmail,
                    phone,
                    ticker: scope === 'GLOBAL' ? 'ALL' : ticker,
                    strategy,
                    timeframe
                })
            });

            if (res.ok) {
                setSubscribeStatus('success');
                alert('Thank you! Your AI-powered alerts are now active.');
                setTimeout(() => router.push('/'), 2000);
            } else {
                setSubscribeStatus('error');
                alert('Something went wrong. Please try again.');
            }
        } catch (err) {
            setSubscribeStatus('error');
            alert('Something went wrong. Please try again.');
        } finally {
            setSubscribeStatus('idle');
        }
    };

    // Calculate total steps for progress bar (0-4)
    const totalSteps = 5;
    const progressSteps = [0, 1, 1.5, 2, 3];

    return (
        <div className="landing-page" style={{ minHeight: '100vh', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', padding: '2rem' }}>
            {/* Animated Background */}
            <svg className="hero-bg" viewBox="0 0 1000 1000" preserveAspectRatio="xMidYMid slice">
                <circle cx="200" cy="200" r="150"></circle>
                <circle cx="800" cy="300" r="120"></circle>
                <circle cx="400" cy="700" r="180"></circle>
                <circle cx="900" cy="800" r="100"></circle>
            </svg>

            <div className="container" style={{ maxWidth: '600px', width: '100%' }}>
                <div className="logo" style={{ marginBottom: '3rem', cursor: 'pointer', textAlign: 'center' }} onClick={() => router.push('/')}>
                    Catalyst
                </div>

                <div className="cta" style={{ padding: '3rem', textAlign: 'left' }}>
                    {/* Progress indicator */}
                    <div style={{ display: 'flex', gap: '8px', marginBottom: '2rem' }}>
                        {progressSteps.map((s, i) => (
                            <div key={i} style={{ flex: 1, height: '4px', background: s <= step ? 'var(--soft-green)' : 'rgba(100, 255, 218, 0.1)', borderRadius: '2px', transition: 'all 0.3s' }} />
                        ))}
                    </div>

                    {/* Step 0: Account Creation */}
                    {step === 0 && (
                        <div className="animate-in fade-in slide-in-from-bottom-4 duration-500">
                            <h2 style={{ fontSize: '2rem', marginBottom: '0.5rem' }}>Create Your Account</h2>
                            <p style={{ color: 'var(--medium-gray)', marginBottom: '2rem' }}>Sign up to start receiving AI-powered market alerts</p>

                            {authError && (
                                <div style={{
                                    background: 'rgba(255, 100, 100, 0.1)',
                                    color: '#ff6464',
                                    padding: '0.75rem',
                                    borderRadius: '10px',
                                    marginBottom: '1rem',
                                    fontSize: '0.9rem'
                                }}>
                                    {authError}
                                </div>
                            )}

                            {/* Google Sign Up */}
                            <button
                                onClick={handleGoogleSignIn}
                                className="btn"
                                style={{
                                    width: '100%',
                                    display: 'flex',
                                    alignItems: 'center',
                                    justifyContent: 'center',
                                    gap: '10px',
                                    padding: '0.9rem',
                                    marginBottom: '1.5rem',
                                    borderRadius: '15px',
                                    background: 'white',
                                    color: '#333',
                                    fontWeight: 600,
                                }}
                            >
                                <svg width="20" height="20" viewBox="0 0 24 24">
                                    <path fill="#4285F4" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z" />
                                    <path fill="#34A853" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z" />
                                    <path fill="#FBBC05" d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z" />
                                    <path fill="#EA4335" d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z" />
                                </svg>
                                Continue with Google
                            </button>

                            <div style={{ display: 'flex', alignItems: 'center', gap: '1rem', marginBottom: '1.5rem' }}>
                                <div style={{ flex: 1, height: '1px', background: 'rgba(100, 255, 218, 0.2)' }} />
                                <span style={{ color: 'var(--dark-gray)', fontSize: '0.85rem' }}>or</span>
                                <div style={{ flex: 1, height: '1px', background: 'rgba(100, 255, 218, 0.2)' }} />
                            </div>

                            {/* Email/Password Form */}
                            <form onSubmit={handleCreateAccount} style={{ display: 'grid', gap: '1rem' }}>
                                <input
                                    type="email"
                                    placeholder="Email Address"
                                    value={email}
                                    onChange={(e) => setEmail(e.target.value)}
                                    required
                                    style={{ borderRadius: '15px', width: '100%' }}
                                />
                                <input
                                    type="password"
                                    placeholder="Password"
                                    value={password}
                                    onChange={(e) => setPassword(e.target.value)}
                                    required
                                    style={{ borderRadius: '15px', width: '100%' }}
                                />
                                <input
                                    type="password"
                                    placeholder="Confirm Password"
                                    value={confirmPassword}
                                    onChange={(e) => setConfirmPassword(e.target.value)}
                                    required
                                    style={{ borderRadius: '15px', width: '100%' }}
                                />
                                <input
                                    type="tel"
                                    placeholder="Phone Number (Optional, for SMS alerts)"
                                    value={phone}
                                    onChange={(e) => setPhone(e.target.value)}
                                    style={{ borderRadius: '15px', width: '100%' }}
                                />
                                <button
                                    type="submit"
                                    className="btn btn-primary"
                                    disabled={authStatus === 'loading'}
                                    style={{ borderRadius: '15px', marginTop: '0.5rem', width: '100%' }}
                                >
                                    {authStatus === 'loading' ? 'Creating Account...' : 'Create Account'}
                                </button>
                            </form>

                            <p style={{ marginTop: '1.5rem', color: 'var(--medium-gray)', fontSize: '0.9rem', textAlign: 'center' }}>
                                Already have an account?{' '}
                                <button
                                    onClick={() => router.push('/auth/signin')}
                                    style={{ background: 'none', border: 'none', color: 'var(--soft-green)', cursor: 'pointer', fontWeight: 600 }}
                                >
                                    Sign In
                                </button>
                            </p>
                        </div>
                    )}

                    {/* Step 1: Strategy */}
                    {step === 1 && (
                        <div className="animate-in fade-in slide-in-from-bottom-4 duration-500">
                            <h2 style={{ fontSize: '2rem', marginBottom: '1rem' }}>Choose Your Strategy</h2>
                            <p style={{ color: 'var(--medium-gray)', marginBottom: '2rem' }}>How do you want Catalyst AI to monitor the market for you?</p>
                            <div style={{ display: 'grid', gap: '1rem' }}>
                                <button
                                    onClick={() => { setStrategy("OPTIONS"); setStep(1.5); }}
                                    className="btn"
                                    style={{ textAlign: 'left', padding: '1.5rem', borderRadius: '20px' }}
                                >
                                    <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '8px' }}>
                                        <i className="fas fa-chart-line"></i>
                                        <span style={{ fontWeight: 800 }}>Volatility / Options</span>
                                    </div>
                                    <span style={{ opacity: 0.7, fontSize: '0.85rem' }}>Alerts on ANY significant move. Know when to EXIT or hold based on volatility patterns.</span>
                                </button>
                                <button
                                    onClick={() => { setStrategy("LONG_TERM"); setStep(1.5); }}
                                    className="btn"
                                    style={{ textAlign: 'left', padding: '1.5rem', borderRadius: '20px' }}
                                >
                                    <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '8px' }}>
                                        <i className="fas fa-shield-halved"></i>
                                        <span style={{ fontWeight: 800 }}>Long Term / Stocks</span>
                                    </div>
                                    <span style={{ opacity: 0.7, fontSize: '0.85rem' }}>Alerts ONLY on major price dips. We'll advise you on the best opportunities to BUY low.</span>
                                </button>
                            </div>
                        </div>
                    )}

                    {/* Step 1.5: Trading Horizon */}
                    {step === 1.5 && (
                        <div className="animate-in fade-in slide-in-from-bottom-4 duration-500">
                            <button onClick={() => setStep(1)} style={{ background: 'none', border: 'none', color: 'var(--soft-green)', marginBottom: '1rem', cursor: 'pointer', display: 'flex', alignItems: 'center', gap: '5px' }}>
                                <i className="fas fa-arrow-left"></i> Back
                            </button>
                            <h2 style={{ fontSize: '2rem', marginBottom: '1rem' }}>Target Trading Horizon</h2>
                            <p style={{ color: 'var(--medium-gray)', marginBottom: '2rem' }}>What is the maximum timeframe for your trades?</p>
                            <div style={{ display: 'grid', gap: '1rem' }}>
                                <button
                                    onClick={() => { setTimeframe("all"); setStep(2); }}
                                    className="btn"
                                    style={{ textAlign: 'left', padding: '1.5rem', borderRadius: '20px', border: timeframe === "all" ? '2px solid var(--soft-green)' : 'none' }}
                                >
                                    <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '8px' }}>
                                        <i className="fas fa-microchip"></i>
                                        <span style={{ fontWeight: 800 }}>AI-Determined (Best Fit)</span>
                                    </div>
                                    <span style={{ opacity: 0.7, fontSize: '0.85rem' }}>Our AI will analyze the catalyst and select the most logical trading horizon for you.</span>
                                </button>
                                <button
                                    onClick={() => { setTimeframe("1-day"); setStep(2); }}
                                    className="btn"
                                    style={{ textAlign: 'left', padding: '1.5rem', borderRadius: '20px', border: timeframe === "1-day" ? '2px solid var(--soft-green)' : 'none' }}
                                >
                                    <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '8px' }}>
                                        <i className="fas fa-bolt"></i>
                                        <span style={{ fontWeight: 800 }}>1 Day (Day Trading)</span>
                                    </div>
                                    <span style={{ opacity: 0.7, fontSize: '0.85rem' }}>AI will focus on immediate catalysts and expected same-day price action.</span>
                                </button>
                                <button
                                    onClick={() => { setTimeframe("1-week"); setStep(2); }}
                                    className="btn"
                                    style={{ textAlign: 'left', padding: '1.5rem', borderRadius: '20px', border: timeframe === "1-week" ? '2px solid var(--soft-green)' : 'none' }}
                                >
                                    <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '8px' }}>
                                        <i className="fas fa-calendar-week"></i>
                                        <span style={{ fontWeight: 800 }}>1 Week (Swing Trading)</span>
                                    </div>
                                    <span style={{ opacity: 0.7, fontSize: '0.85rem' }}>AI will analyze intermediate momentum and upcoming weekly events.</span>
                                </button>
                                <button
                                    onClick={() => { setTimeframe("1-month"); setStep(2); }}
                                    className="btn"
                                    style={{ textAlign: 'left', padding: '1.5rem', borderRadius: '20px', border: timeframe === "1-month" ? '2px solid var(--soft-green)' : 'none' }}
                                >
                                    <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '8px' }}>
                                        <i className="fas fa-calendar-alt"></i>
                                        <span style={{ fontWeight: 800 }}>1 Month (Position Trading)</span>
                                    </div>
                                    <span style={{ opacity: 0.7, fontSize: '0.85rem' }}>AI will prioritize long-term fundamental trends and monthly stability.</span>
                                </button>
                            </div>
                        </div>
                    )}

                    {/* Step 2: Scope */}
                    {step === 2 && (
                        <div className="animate-in fade-in slide-in-from-bottom-4 duration-500">
                            <button onClick={() => setStep(1.5)} style={{ background: 'none', border: 'none', color: 'var(--soft-green)', marginBottom: '1rem', cursor: 'pointer', display: 'flex', alignItems: 'center', gap: '5px' }}>
                                <i className="fas fa-arrow-left"></i> Back
                            </button>
                            <h2 style={{ fontSize: '2rem', marginBottom: '1rem' }}>Select Monitoring Scope</h2>
                            <p style={{ color: 'var(--medium-gray)', marginBottom: '2rem' }}>Do you want to track a specific company or the top market movers?</p>
                            <div style={{ display: 'grid', gap: '1rem' }}>
                                <button
                                    onClick={() => { setScope("SPECIFIC"); setStep(3); }}
                                    className="btn"
                                    style={{ textAlign: 'left', padding: '1.5rem', borderRadius: '20px' }}
                                >
                                    <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '8px' }}>
                                        <i className="fas fa-magnifying-glass"></i>
                                        <span style={{ fontWeight: 800 }}>Specific Stock</span>
                                    </div>
                                    <span style={{ opacity: 0.7, fontSize: '0.85rem' }}>Focus AI analysis on a single ticker of your choice.</span>
                                </button>
                                <button
                                    onClick={() => { setScope("GLOBAL"); handleSubscribe({ preventDefault: () => { } } as React.FormEvent); }}
                                    className="btn"
                                    style={{ textAlign: 'left', padding: '1.5rem', borderRadius: '20px' }}
                                >
                                    <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '8px' }}>
                                        <i className="fas fa-earth-americas"></i>
                                        <span style={{ fontWeight: 800 }}>Whole Market</span>
                                    </div>
                                    <span style={{ opacity: 0.7, fontSize: '0.85rem' }}>Monitor the Top 10 high-impact stocks across the entire market simultaneously.</span>
                                </button>
                            </div>
                        </div>
                    )}

                    {/* Step 3: Ticker (Only for Specific) */}
                    {step === 3 && (
                        <div className="animate-in fade-in slide-in-from-bottom-4 duration-500">
                            <button onClick={() => setStep(2)} style={{ background: 'none', border: 'none', color: 'var(--soft-green)', marginBottom: '1rem', cursor: 'pointer', display: 'flex', alignItems: 'center', gap: '5px' }}>
                                <i className="fas fa-arrow-left"></i> Back
                            </button>
                            <h2 style={{ fontSize: '2rem', marginBottom: '1rem' }}>Enter Stock Ticker</h2>
                            <p style={{ color: 'var(--medium-gray)', marginBottom: '2rem' }}>Which stock should Catalyst AI analyze for you?</p>
                            <form onSubmit={handleSubscribe} className="signup-form" style={{ maxWidth: '100%' }}>
                                <input
                                    type="text"
                                    placeholder="Enter Ticker (e.g. TSLA, NVDA)"
                                    value={ticker}
                                    onChange={(e) => setTicker(e.target.value.toUpperCase())}
                                    autoFocus
                                    style={{ borderRadius: '15px' }}
                                />
                                <button
                                    type="submit"
                                    className="btn btn-primary"
                                    disabled={!ticker.trim() || subscribeStatus === 'loading'}
                                    style={{ borderRadius: '15px' }}
                                >
                                    {subscribeStatus === 'loading' ? 'Activating AI...' : 'Activate Catalyst'}
                                </button>
                            </form>
                        </div>
                    )}
                </div>

                <p style={{ textAlign: 'center', marginTop: '2rem', color: 'var(--dark-gray)', fontSize: '0.85rem' }}>
                    &copy; 2026 Catalyst AI. All information is for educational purposes.
                </p>
            </div>
        </div>
    );
}
