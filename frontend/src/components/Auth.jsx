import { useState } from 'react';

export default function Auth({ setToken }) {
  const [isLogin, setIsLogin] = useState(true);
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [isLoading, setIsLoading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setSuccess('');
    setIsLoading(true);

    try {
      if (isLogin) {
        const formData = new URLSearchParams();
        formData.append('username', email);
        formData.append('password', password);

        const res = await fetch('/api/v1/auth/login', {
          method: 'POST',
          headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
          body: formData.toString()
        });

        if (res.ok) {
          const data = await res.json();
          setToken(data.access_token);
        } else {
          const errData = await res.json().catch(() => ({}));
          setError(errData.detail || 'Login failed. Check your credentials.');
        }
      } else {
        const res = await fetch('/api/v1/auth/register', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ email, password })
        });

        if (res.ok) {
          setIsLogin(true);
          setSuccess('Account created! You can now log in.');
          setPassword('');
        } else {
          const errData = await res.json().catch(() => ({}));
          setError(errData.detail || 'Registration failed.');
        }
      }
    } catch (err) {
      setError('Cannot connect to backend. Make sure Docker is running.');
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="auth-card glass">
      {/* Logo area */}
      <div className="auth-logo">
        <div className="auth-logo-icon">
          <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <circle cx="11" cy="11" r="8"></circle>
            <path d="M21 21l-4.35-4.35"></path>
          </svg>
        </div>
        <h1 className="auth-title">AI Search Engine</h1>
        <p className="auth-subtitle">
          {isLogin ? 'Sign in to continue' : 'Create your account'}
        </p>
      </div>

      {/* Status messages */}
      {error && <div className="auth-msg auth-msg-error">{error}</div>}
      {success && <div className="auth-msg auth-msg-success">{success}</div>}

      {/* Form */}
      <form onSubmit={handleSubmit} className="auth-form">
        <div className="input-group">
          <label htmlFor="email">Email</label>
          <input
            id="email"
            type="email"
            placeholder="you@example.com"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
            autoComplete="email"
          />
        </div>
        <div className="input-group">
          <label htmlFor="password">Password</label>
          <input
            id="password"
            type="password"
            placeholder="••••••••"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
            autoComplete={isLogin ? 'current-password' : 'new-password'}
          />
        </div>
        <button type="submit" className="btn-primary auth-submit" disabled={isLoading}>
          {isLoading ? (
            <span className="auth-spinner"></span>
          ) : (
            isLogin ? 'Sign In' : 'Create Account'
          )}
        </button>
      </form>

      {/* Toggle */}
      <p className="auth-toggle">
        {isLogin ? "Don't have an account? " : "Already have an account? "}
        <button
          type="button"
          className="auth-toggle-btn"
          onClick={() => { setIsLogin(!isLogin); setError(''); setSuccess(''); }}
        >
          {isLogin ? 'Sign up' : 'Sign in'}
        </button>
      </p>
    </div>
  );
}
