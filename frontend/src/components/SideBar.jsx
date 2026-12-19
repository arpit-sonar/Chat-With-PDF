import { useRef, useState } from "react";

export default function Sidebar({ activeDoc, uploading, onUpload, disabled }) {
  const inputRef = useRef(null);
  const [pending, setPending] = useState(null);
  const [dragging, setDragging] = useState(false);
  const [localError, setLocalError] = useState("");

  function pick(file) {
    if (!file) return;
    if (!file.name.toLowerCase().endsWith(".pdf")) {
      setLocalError("Only PDF files are supported.");
      setPending(null);
      return;
    }
    setLocalError("");
    setPending(file);
  }

  async function submit() {
    if (!pending) return;
    await onUpload(pending);
    setPending(null);
  }

  function handleDrop(e) {
    e.preventDefault();
    setDragging(false);
    if (!disabled) pick(e.dataTransfer.files[0]);
  }

  return (
    <aside className="sidebar">
      <section className="panel">
        <h3 className="panel-title">Active document</h3>
        {activeDoc ? (
          <div className="doc-card">
            <div className="doc-icon">PDF</div>
            <div className="doc-meta">
              <div className="doc-name" title={activeDoc.filename}>
                {activeDoc.filename}
              </div>
              <div className="doc-stats">
                <span>{activeDoc.chunks} sections</span>
                <span className="badge-ok">Indexed</span>
              </div>
            </div>
          </div>
        ) : (
          <p className="muted">No document loaded yet.</p>
        )}
      </section>

      <section className="panel">
        <h3 className="panel-title">Upload new document</h3>
        <div
          className={`dropzone ${dragging ? "dragging" : ""} ${disabled ? "is-disabled" : ""}`}
          onClick={() => !disabled && inputRef.current?.click()}
          onDragOver={(e) => {
            e.preventDefault();
            if (!disabled) setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={handleDrop}
        >
          <input
            ref={inputRef}
            type="file"
            accept="application/pdf"
            hidden
            onChange={(e) => {
              pick(e.target.files[0]);
              e.target.value = ""; // allow re-selecting the same file
            }}
          />
          <p className="dz-title">{pending ? pending.name : "Drop a PDF here or click to browse"}</p>
          <p className="dz-sub">
            {pending ? `${(pending.size / 1024 / 1024).toFixed(2)} MB` : "PDF files only"}
          </p>
        </div>

        {localError && <p className="error-text">{localError}</p>}

        <button
          className="btn btn-primary btn-block"
          onClick={submit}
          disabled={!pending || uploading || disabled}
        >
          {uploading ? "Indexing..." : "Index document"}
        </button>

        {uploading && (
          <div className="progress" aria-label="Indexing in progress">
            <div className="progress-bar" />
          </div>
        )}
      </section>
    </aside>
  );
}