'use client';
import { useRouter } from 'next/navigation';
import { useSession } from 'next-auth/react';
import { useNewsFeed } from '@/hooks/useNewsFeed';
import { AnalysisCard } from '@/components/AnalysisCard';
import { SubscriptionHero } from '@/components/SubscriptionHero';
import { ProfitChart } from '@/components/ProfitChart';
import { AnalysisResult } from '@/lib/api';

export default function Home() {
  const router = useRouter();
  const { data: session, status } = useSession();
  const { news, loading } = useNewsFeed(10); // Fetch more for better preview
  const previewItem = news[0];

  const analysisResult: AnalysisResult | null = previewItem ? {
    ticker: previewItem.ticker || 'MARKET',
    advice: previewItem.advice_stocks || previewItem.advice_options || "Monitoring market sentiment...",
    score: previewItem.score || 50,
    category: previewItem.category || "Neutral",
    news: news.slice(0, 3) // Show top 3 in preview
  } : null;

  // Smooth scrolling function
  const scrollTo = (id: string) => {
    const el = document.getElementById(id);
    if (el) {
      window.scrollTo({
        top: el.offsetTop - 80,
        behavior: 'smooth'
      });
    }
  };

  return (
    <div className="landing-page">
      {/* Animated Background */}
      <svg className="hero-bg" viewBox="0 0 1000 1000" preserveAspectRatio="xMidYMid slice">
        <circle cx="200" cy="200" r="150"></circle>
        <circle cx="800" cy="300" r="120"></circle>
        <circle cx="400" cy="700" r="180"></circle>
        <circle cx="900" cy="800" r="100"></circle>
      </svg>

      {/* Header */}
      <header>
        <div className="container nav-container">
          <div className="logo" style={{ cursor: 'pointer' }} onClick={() => window.scrollTo({ top: 0, behavior: 'smooth' })}>Catalyst</div>
          <div className="nav-links">
            <button onClick={() => scrollTo('how-it-works')}>How It Works</button>
            <button onClick={() => scrollTo('product')}>Product</button>
            <button onClick={() => scrollTo('why')}>Why Catalyst</button>
            <button onClick={() => router.push('/dashboard')} style={{ color: 'var(--soft-green)' }}>Dashboard</button>
          </div>
          <div style={{ display: 'flex', gap: '0.75rem', alignItems: 'center' }}>
            {status === 'loading' ? (
              <div style={{ width: '100px', height: '40px', background: 'rgba(255,255,255,0.05)', borderRadius: '12px', animation: 'pulse 1.5s infinite' }} />
            ) : status === 'authenticated' ? (
              <>
                <button onClick={() => router.push('/settings')} className="btn" style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                  <div style={{
                    width: '28px',
                    height: '28px',
                    borderRadius: '50%',
                    background: 'var(--soft-green)',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    color: 'var(--deep-blue)',
                    fontWeight: 700,
                    fontSize: '0.85rem'
                  }}>
                    {session?.user?.email?.charAt(0).toUpperCase()}
                  </div>
                  Settings
                </button>
              </>
            ) : (
              <>
                <button onClick={() => router.push('/auth/signin')} className="btn">Sign In</button>
                <button onClick={() => router.push('/join')} className="btn btn-primary">Join the Beta</button>
              </>
            )}
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section className="hero">
        <div className="container hero-content">
          <h1>Catalyst — AI That Understands the Market</h1>
          <p>Real‑time financial news analyzed, scored, and compared to history — so you can understand what really moves stocks.</p>
          <div className="hero-buttons">
            <button onClick={() => router.push('/dashboard')} className="btn btn-primary">Open Live Dashboard</button>
            <button onClick={() => router.push('/join')} className="btn">Join the Beta</button>
          </div>
        </div>
      </section>

      {/* How It Works */}
      <section id="how-it-works" className="section">
        <div className="container">
          <h2 className="section-title">How It Works</h2>
          <div className="steps">
            <div className="step-card floating">
              <div className="step-number">1</div>
              <div className="step-icon">
                <i className="fas fa-broadcast-tower"></i>
              </div>
              <h3>News Detection</h3>
              <p>Catalyst scans global financial news in real time from thousands of sources including wire services, regulatory filings, and market reports.</p>
            </div>
            <div className="step-card floating" style={{ animationDelay: '0.5s' }}>
              <div className="step-number">2</div>
              <div className="step-icon">
                <i className="fas fa-chart-line"></i>
              </div>
              <h3>AI Impact Scoring</h3>
              <p>Each story is scored from 0–100 based on how strongly it may impact a stock, using proprietary natural language processing models.</p>
            </div>
            <div className="step-card floating" style={{ animationDelay: '1s' }}>
              <div className="step-number">3</div>
              <div className="step-icon">
                <i className="fas fa-history"></i>
              </div>
              <h3>Historical Intelligence</h3>
              <p>Catalyst compares that score to past events and shows how similar news affected prices across different market conditions.</p>
            </div>
          </div>
        </div>
      </section>

      {/* Product Preview */}
      <section id="product" className="section">
        <div className="container">
          <h2 className="section-title">Product Preview</h2>
          <div className="dashboard-preview max-w-4xl mx-auto">
            {loading ? (
              <div className="h-96 flex items-center justify-center">
                <div className="animate-spin rounded-full h-12 w-12 border-t-2 border-b-2 border-soft-green"></div>
              </div>
            ) : previewItem ? (
              <>
                <div className="preview-header">
                  <div className="company-info">
                    <div className="company-logo">{previewItem.ticker?.charAt(0) || 'C'}</div>
                    <div className="company-name">{previewItem.ticker || 'Market Overview'}</div>
                  </div>
                  <div className="impact-display">
                    <div className="impact-score">{previewItem.score || 50}</div>
                    <div className={`sentiment ${previewItem.score && previewItem.score >= 70 ? 'positive' : previewItem.score && previewItem.score <= 30 ? 'negative' : 'neutral'}`}>
                      {previewItem.category || 'Neutral'} Sentiment
                    </div>
                  </div>
                </div>
                <div className="news-headline">{previewItem.title}</div>
                <div className="ai-summary">
                  {previewItem.advice_stocks || previewItem.advice_options || 'No specific advice available for this item.'}
                </div>
                <div className="chart-placeholder">
                  <h4>Target Context</h4>
                  <p>
                    Target Entry: {previewItem.target_entry ? (typeof previewItem.target_entry === 'number' ? `$${previewItem.target_entry.toFixed(2)}` : previewItem.target_entry) : 'N/A'} |
                    Target Exit: {previewItem.target_exit ? (typeof previewItem.target_exit === 'number' ? `$${previewItem.target_exit.toFixed(2)}` : previewItem.target_exit) : 'N/A'}
                  </p>
                  {previewItem.rsi && (
                    <p style={{ marginTop: '0.5rem' }}>Technical Filter: RSI is {previewItem.rsi.toFixed(1)}</p>
                  )}
                </div>
              </>
            ) : (
              <div className="h-64 flex items-center justify-center">
                <p className="text-medium-gray text-lg">No recent high-impact news detected.</p>
              </div>
            )}
          </div>
        </div>
      </section>

      {/* AlphaVault Performance */}
      <section id="performance" className="section" style={{ background: 'var(--deep-blue)' }}>
        <div className="container">
          <h2 className="section-title">Live Alpha Performance</h2>
          <p className="text-center text-medium-gray mb-12 max-w-2xl mx-auto">
            Track the real-time cumulative profit of our Alpha Testing Phase.
            Automated trading on high-conviction AI signals ($100 notional per trade).
          </p>
          <div className="max-w-4xl mx-auto">
            <ProfitChart />
          </div>
        </div>
      </section>

      {/* Why Catalyst */}
      <section id="why" className="section" style={{ background: 'var(--charcoal)' }}>
        <div className="container">
          <h2 className="section-title">Why Catalyst</h2>
          <div className="features-grid">
            <div className="feature-card">
              <div className="feature-icon">
                <i className="fas fa-brain"></i>
              </div>
              <h3>AI-Powered Analysis</h3>
              <p>Advanced machine learning models trained on decades of market data provide insights beyond human capability, identifying subtle patterns and correlations.</p>
            </div>
            <div className="feature-card">
              <div className="feature-icon">
                <i className="fas fa-bolt"></i>
              </div>
              <h3>Real-Time Data</h3>
              <p>Get immediate analysis as news breaks, with updates delivered within seconds of publication from the most authoritative financial sources.</p>
            </div>
            <div className="feature-card">
              <div className="feature-icon">
                <i className="fas fa-robot"></i>
              </div>
              <h3>No Emotional Bias</h3>
              <p>Remove human emotion and cognitive biases from market analysis. Our AI evaluates news objectively based on historical market reactions.</p>
            </div>
            <div className="feature-card">
              <div className="feature-icon">
                <i className="fas fa-database"></i>
              </div>
              <h3>Historical Pattern Matching</h3>
              <p>Leverage our database of millions of historical news events and their market impacts to understand potential outcomes before they happen.</p>
            </div>
          </div>
        </div>
      </section >

      {/* Trust & Transparency */}
      < section className="section" >
        <div className="container">
          <div className="transparency">
            <h3>Trust & Transparency</h3>
            <p>"Catalyst provides AI-generated market insights for educational purposes only. We do not provide financial advice, investment recommendations, or guarantees of any kind. All information is derived from publicly available sources and should not be construed as professional financial guidance. Past performance is not indicative of future results. Your capital is at risk."</p>
          </div>
        </div>
      </section >

      {/* Footer */}
      < footer >
        <div className="container">
          <p>&copy; 2026 Catalyst AI. All rights reserved. | Privacy Policy | Terms of Service</p>
          <p style={{ marginTop: '1rem', fontSize: '0.9rem', color: 'var(--dark-gray)' }}>
            Catalyst is an educational platform only and does not provide financial advice or trading recommendations.
          </p>
        </div>
      </footer >
    </div >
  );
}
