import { useCallback, useEffect, useState } from "react";
import Sidebar from "./components/SideBar";
import ChatPanel from "./components/ChatPanel";
import { api } from "./api/client";
import "./styles/App.css";

let messageCounter = 0;
const nextId = () => ++messageCounter;

export default function App() {
  const [backendOnline, setBackendOnline] = useState(null); 
  const [activeDoc, setActiveDoc] = useState(null);
  const [messages, setMessages] = useState([]);
  const [uploading, setUploading] = useState(false);
  const [asking, setAsking] = useState(false);
  const [toast, setToast] = useState(null);

  const notify = useCallback((message, type = "info") => {
    setToast({ message, type, id: Date.now() });
  }, []);

  // Auto-dismiss toasts
  useEffect(() => {
    if (!toast) return;
    const timer = setTimeout(() => setToast(null), 4000);
    return () => clearTimeout(timer);
  }, [toast]);

  // On load: check the backend and restore the most recent document
  useEffect(() => {
    api
      .health()
      .then(() => setBackendOnline(true))
      .catch(() => setBackendOnline(false));

    api
      .listDocuments()
      .then((docs) => {
        if (docs.length > 0) setActiveDoc(docs[docs.length - 1]);
      })
      .catch(() => {});
  }, []);

  async function handleUpload(file) {
    setUploading(true);
    try {
      const data = await api.uploadDocument(file);
      setBackendOnline(true);
      setActiveDoc({ doc_id: data.doc_id, filename: file.name, chunks: data.chunks_indexed });
      setMessages([]);
      notify(`"${file.name}" is ready for questions.`, "success");
    } catch (err) {
      if (err.status === 0) setBackendOnline(false);
      notify(err.message, "error");
    } finally {
      setUploading(false);
    }
  }

  async function handleAsk(question) {
    if (!activeDoc) return;

    setMessages((prev) => [...prev, { id: nextId(), role: "user", text: question }]);
    setAsking(true);

    try {
      const data = await api.ask(question, activeDoc.doc_id);
      setMessages((prev) => [...prev, { id: nextId(), role: "assistant", ...data }]);
    } catch (err) {
      if (err.status === 0) setBackendOnline(false);
      setMessages((prev) => [...prev, { id: nextId(), role: "assistant", error: err.message }]);
    } finally {
      setAsking(false);
    }
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand">
          <div className="brand-mark">PDF</div>
          <div>
            <div className="brand-name">Chat-With-PDF</div>
            <div className="brand-sub">Grounded document intelligence</div>
          </div>
        </div>
        <StatusPill online={backendOnline} />
      </header>

      <div className="workspace">
        <Sidebar
          activeDoc={activeDoc}
          uploading={uploading}
          onUpload={handleUpload}
          disabled={backendOnline === false}
        />
        <ChatPanel
          activeDoc={activeDoc}
          messages={messages}
          asking={asking}
          onAsk={handleAsk}
          disabled={backendOnline === false}
        />
      </div>

      {toast && (
        <div key={toast.id} className={`toast toast-${toast.type}`} role="status">
          {toast.message}
        </div>
      )}
    </div>
  );
}

function StatusPill({ online }) {
  const state = online === null ? "pending" : online ? "online" : "offline";
  const label = { pending: "Checking", online: "Backend online", offline: "Backend offline" }[state];

  return (
    <span className={`status-pill ${state}`}>
      <span className="dot" />
      {label}
    </span>
  );
}