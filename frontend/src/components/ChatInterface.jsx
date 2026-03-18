import { useState, useRef, useEffect } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';

export default function ChatInterface({ token, onLogout }) {
  const [messages, setMessages] = useState([
    { type: 'ai', content: 'Hello! I\'m your AI search assistant. Upload documents using the 📎 icon and ask me anything about them.' }
  ]);
  const [query, setQuery] = useState('');
  const [isTyping, setIsTyping] = useState(false);
  const [documents, setDocuments] = useState([]);
  const [isUploading, setIsUploading] = useState(false);
  const [loadError, setLoadError] = useState(null);

  const scrollRef = useRef(null);
  const fileInputRef = useRef(null);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages, isTyping]);

  // Fetch documents
  const fetchDocuments = async () => {
    if (!token) return;
    try {
      const res = await fetch('/api/v1/documents/', {
        headers: { 'Authorization': `Bearer ${token}` }
      });
      if (res.ok) {
        setDocuments(await res.json());
        setLoadError(null);
      } else if (res.status === 401) {
        onLogout();
      } else {
        setLoadError('Failed to load documents');
      }
    } catch (err) {
      setLoadError('Backend not reachable');
    }
  };

  useEffect(() => { fetchDocuments(); }, [token]);

  const handleDeleteDocument = async (docId) => {
    if (!window.confirm("Remove this document from context?")) return;
    try {
      const res = await fetch(`/api/v1/documents/${docId}`, {
        method: 'DELETE',
        headers: { 'Authorization': `Bearer ${token}` }
      });
      if (res.ok || res.status === 204) {
        await fetchDocuments();
      } else if (res.status === 401) {
        onLogout();
      }
    } catch (error) {
      console.error('Delete Error:', error);
    }
  };

  const handleFileUpload = async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    setIsUploading(true);
    const formData = new FormData();
    formData.append('file', file);
    try {
      const res = await fetch('/api/v1/documents/upload', {
        method: 'POST',
        headers: { 'Authorization': `Bearer ${token}` },
        body: formData,
      });
      if (res.ok) {
        await fetchDocuments();
      } else if (res.status === 401) {
        onLogout();
      } else {
        const errData = await res.json().catch(() => ({}));
        alert('Upload failed: ' + (errData.detail || 'Unknown error'));
      }
    } catch (error) {
      alert('Upload failed. Check network.');
    } finally {
      setIsUploading(false);
      e.target.value = '';
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!query.trim() || isTyping) return;
    const userMessage = query.trim();
    setQuery('');
    setMessages(prev => [...prev, { type: 'human', content: userMessage }]);
    setIsTyping(true);
    try {
      const res = await fetch('/api/v1/chat/query', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${token}`
        },
        body: JSON.stringify({ question: userMessage, stream: false })
      });
      if (res.ok) {
        const data = await res.json();
        const answer = data.answer || data.response || data.content || JSON.stringify(data);
        setMessages(prev => [...prev, { type: 'ai', content: answer }]);
      } else if (res.status === 401) {
        onLogout();
      } else {
        const errData = await res.json().catch(() => ({}));
        setMessages(prev => [...prev, { type: 'ai', content: `Error: ${errData.detail || 'Something went wrong.'}` }]);
      }
    } catch (error) {
      setMessages(prev => [...prev, { type: 'ai', content: 'Network error. Could not reach backend.' }]);
    } finally {
      setIsTyping(false);
    }
  };

  return (
    <main className="chat-main">
      {/* Header */}
      <header className="chat-header">
        <div className="chat-header-left">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="var(--primary)" strokeWidth="2.5"><circle cx="11" cy="11" r="8"></circle><path d="M21 21l-4.35-4.35"></path></svg>
          <h1>AI Search Engine</h1>
        </div>
        <button className="btn-secondary btn-sm" onClick={onLogout}>Log Out</button>
      </header>

      {/* Messages */}
      <div className="chat-messages" ref={scrollRef}>
        {loadError && (
          <div className="chat-notice">{loadError}</div>
        )}
        {messages.map((msg, idx) => (
          <div key={idx} className={`msg ${msg.type}`}>
            {msg.type === 'ai' && (
              <div className="msg-avatar">
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><circle cx="11" cy="11" r="8"></circle><path d="M21 21l-4.35-4.35"></path></svg>
              </div>
            )}
            <div className="msg-body">
              {msg.type === 'ai' ? (
                <div className="md">
                  <ReactMarkdown remarkPlugins={[remarkGfm]}>
                    {msg.content}
                  </ReactMarkdown>
                </div>
              ) : (
                <span>{msg.content}</span>
              )}
            </div>
          </div>
        ))}
        {isTyping && (
          <div className="msg ai">
            <div className="msg-avatar">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><circle cx="11" cy="11" r="8"></circle><path d="M21 21l-4.35-4.35"></path></svg>
            </div>
            <div className="msg-body">
              <div className="dots"><span></span><span></span><span></span></div>
            </div>
          </div>
        )}
      </div>

      {/* Bottom */}
      <div className="chat-bottom">
        {documents.length > 0 && (
          <div className="pills">
            {documents.map((doc) => (
              <span key={doc.id} className="pill" title={doc.filename}>
                📄 {doc.filename.length > 18 ? doc.filename.slice(0, 18) + '…' : doc.filename}
                <button className="pill-x" onClick={() => handleDeleteDocument(doc.id)}>×</button>
              </span>
            ))}
          </div>
        )}
        <form className="chat-form glass" onSubmit={handleSubmit}>
          <button type="button" className="icon-btn" onClick={() => fileInputRef.current?.click()} disabled={isUploading} title="Attach file">
            {isUploading ? <span className="auth-spinner small"></span> : '📎'}
          </button>
          <input type="file" ref={fileInputRef} hidden onChange={handleFileUpload} accept=".pdf,.txt,.md,.docx,.xlsx,.py,.js,.ts" />
          <input
            type="text"
            className="chat-text-input"
            placeholder="Ask about your documents…"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            disabled={isTyping}
          />
          <button type="submit" className={`icon-btn send ${query.trim() && !isTyping ? 'active' : ''}`} disabled={!query.trim() || isTyping}>
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"><line x1="22" y1="2" x2="11" y2="13"></line><polygon points="22 2 15 22 11 13 2 9 22 2"></polygon></svg>
          </button>
        </form>
        <p className="disclaimer">AI can make mistakes. Verify important information.</p>
      </div>
    </main>
  );
}
