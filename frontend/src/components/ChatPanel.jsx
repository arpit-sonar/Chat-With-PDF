import { useEffect, useRef, useState } from "react";

const SUGGESTIONS = [
    
];

export default function ChatPanel({ activeDoc, messages, asking, onAsk, disabled }) {
  const [draft, setDraft] = useState("");
  const bodyRef = useRef(null);

  const canAsk = Boolean(activeDoc) && !disabled && !asking;

  useEffect(() => {
    bodyRef.current?.scrollTo({ top: bodyRef.current.scrollHeight, behavior: "smooth" });
  }, [messages, asking]);

  function submit(text = draft) {
    const question = text.trim();
    if (!question || !canAsk) return;
    setDraft("");
    onAsk(question);
  }

  function handleKeyDown(e) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      submit();
    }
  }

  return (
    <main className="chat">
      <header className="chat-header">
        <h2 className="chat-title">{activeDoc ? activeDoc.filename : "No document selected"}</h2>
        <p className="muted">
          {activeDoc
            ? "Answers are grounded in this document and cite their source pages."
            : "Upload a PDF to start a session."}
        </p>
      </header>

      <div className="chat-body" ref={bodyRef}>
        {messages.length === 0 && (
          <EmptyState
            hasDoc={Boolean(activeDoc)}
            suggestions={SUGGESTIONS}
            onPick={(text) => submit(text)}
          />
        )}

        {messages.map((m) => (
          <Message key={m.id} message={m} />
        ))}

        {asking && <TypingIndicator />}
      </div>

      <footer className="composer">
        <div className="composer-box">
          <textarea
            rows={1}
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={handleKeyDown}
            disabled={!canAsk}
            placeholder={
              activeDoc ? "Ask a question about this document..." : "Upload a document to enable questions"
            }
          />
          <button className="btn btn-primary" onClick={() => submit()} disabled={!canAsk || !draft.trim()}>
            {asking ? "Thinking..." : "Send"}
          </button>
        </div>
        <p className="composer-hint">Enter to send · Shift + Enter for a new line</p>
      </footer>
    </main>
  );
}

function EmptyState({ hasDoc, suggestions, onPick }) {
  return (
    <div className="empty">
      <div className="empty-icon">◎</div>
      <h3>{hasDoc ? "Ask a question about this document" : "Upload a document to begin"}</h3>
      <p className="muted">
        {hasDoc
          ? "Every answer cites the pages it was drawn from."
          : "Every answer will be grounded in the content of your PDF."}
      </p>
      {hasDoc && (
        <div className="suggestions">
          {suggestions.map((s) => (
            <button key={s} className="chip" onClick={() => onPick(s)}>
              {s}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

function Message({ message }) {
  if (message.role === "user") {
    return (
      <div className="msg msg-user">
        <div className="bubble">{message.text}</div>
      </div>
    );
  }

  if (message.error) {
    return (
      <div className="msg">
        <div className="avatar">AI</div>
        <div className="card-answer error">{message.error}</div>
      </div>
    );
  }

  return (
    <div className="msg">
      <div className="avatar">AI</div>
      <div className="card-answer">
        <p className="answer-text">{message.answer}</p>

        {message.citations?.length > 0 && (
          <div className="citations">
            {message.citations.map((c) => (
              <span key={c} className="cite">
                {c}
              </span>
            ))}
          </div>
        )}

        <ConfidenceMeter value={message.confidence_score} />
      </div>
    </div>
  );
}

function ConfidenceMeter({ value = 0 }) {
  const clamped = Math.min(Math.max(value, 0), 1);
  const pct = Math.round(clamped * 100);
  const level = clamped >= 0.7 ? "high" : clamped >= 0.4 ? "medium" : "low";
  const label = {
    high: "High confidence",
    medium: "Moderate confidence",
    low: "Low confidence",
  }[level];

  return (
    <div className="confidence">
      <div className="confidence-head">
        <span>{label}</span>
        <span>{pct}%</span>
      </div>
      <div className="meter">
        <div className={`meter-fill ${level}`} style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}

function TypingIndicator() {
  return (
    <div className="msg">
      <div className="avatar">AI</div>
      <div className="card-answer">
        <div className="typing">
          <span />
          <span />
          <span />
        </div>
      </div>
    </div>
  );
}