import React, { useState, useEffect } from 'react';
import ChatInterface from './components/ChatInterface';
import Auth from './components/Auth';
import './App.css';

class ErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, error: null };
  }
  static getDerivedStateFromError(error) {
    return { hasError: true, error };
  }
  componentDidCatch(error, info) {
    console.error("React crashed:", error, info);
  }
  render() {
    if (this.state.hasError) {
      return (
        <div style={{ padding: '2rem', color: '#ff6b6b', background: '#1a1a2e', minHeight: '100vh' }}>
          <h2>Something went wrong</h2>
          <pre style={{ whiteSpace: 'pre-wrap', marginTop: '1rem', color: '#ccc' }}>
            {this.state.error?.toString()}
          </pre>
          <button
            onClick={() => { localStorage.removeItem('token'); window.location.reload(); }}
            style={{ marginTop: '1rem', padding: '0.5rem 1rem', background: '#7C3AED', color: '#fff', border: 'none', borderRadius: '8px', cursor: 'pointer' }}
          >
            Reset & Reload
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}

function App() {
  const [token, setToken] = useState(localStorage.getItem('token') || null);

  useEffect(() => {
    if (token) {
      localStorage.setItem('token', token);
    } else {
      localStorage.removeItem('token');
    }
  }, [token]);

  const handleLogout = () => {
    setToken(null);
    localStorage.removeItem('token');
  };

  if (!token) {
    return (
      <ErrorBoundary>
        <div className="app-container center">
          <Auth setToken={setToken} />
        </div>
      </ErrorBoundary>
    );
  }

  return (
    <ErrorBoundary>
      <div className="app-container">
        <ChatInterface token={token} onLogout={handleLogout} />
      </div>
    </ErrorBoundary>
  );
}

export default App;
