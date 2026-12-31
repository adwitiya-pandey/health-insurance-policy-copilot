import { useEffect, useState } from "react";

async function api(path, options) {
  const response = await fetch(`/api${path}`, options);
  return response.json();
}

export default function App() {
  const [health, setHealth] = useState(null);
  const [documents, setDocuments] = useState([]);
  const [docId, setDocId] = useState("");
  const [question, setQuestion] = useState("");
  const [mode, setMode] = useState("clause_lookup");
  const [result, setResult] = useState(null);
  const [sessionId, setSessionId] = useState("");
  const [debugOpen, setDebugOpen] = useState(false);

  useEffect(() => {
    api("/health").then(setHealth);
    api("/documents").then((data) => {
      setDocuments(data.documents || []);
      setDocId(data.documents?.[0]?.doc_id || "");
    });
    api("/session", { method: "POST" }).then((data) => setSessionId(data.session_id));
  }, []);

  async function ask(event) {
    event.preventDefault();
    const data = await api("/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ session_id: sessionId, doc_id: docId, question, mode }),
    });
    setResult(data);
  }

  const selected = documents.find((document) => document.doc_id === docId);

  return (
    <div className="app">
      <header>
        <h1>Cashless Pre-authorisation Clause Assist</h1>
        <div className="status">
          <span>Profile: {health?.active_profile || "loading"}</span>
          <span className={health?.status === "ok" ? "healthy" : "warning"}>Health: {health?.status || "loading"}</span>
        </div>
      </header>

      <main>
        <aside className="left-panel">
          <h2>Exact policy identity</h2>
          <label>Product
            <input value={selected?.product || ""} readOnly />
          </label>
          <label>UIN
            <input value={selected?.uin || ""} readOnly />
          </label>
          <label>Wording / effective period
            <input value={selected ? `${selected.wording_version} / ${selected.effective_period}` : ""} readOnly />
          </label>
          <label>Exact document
            <select value={docId} onChange={(event) => setDocId(event.target.value)}>
              {documents.map((document) => (
                <option key={document.doc_id} value={document.doc_id}>{document.doc_id}</option>
              ))}
            </select>
          </label>
          <div className={selected?.answering_enabled ? "gate clear" : "gate blocked"}>
            Audit: {selected?.audit_status || "loading"}; answering {selected?.answering_enabled ? "enabled" : "disabled"}
          </div>

          <h2>Claim context</h2>
          <label>Context (de-identified)
            <textarea placeholder="Synthetic or de-identified facts only" />
          </label>
          <p className="privacy">Do not enter names, policy numbers, phone, email, Aadhaar, PAN, or other identifiers.</p>
        </aside>

        <section className="main-panel">
          <form onSubmit={ask}>
            <label>Mode
              <select value={mode} onChange={(event) => setMode(event.target.value)}>
                <option value="claim_triage">Claim triage</option>
                <option value="clause_lookup">Clause lookup</option>
              </select>
            </label>
            <label>Specific question
              <textarea value={question} onChange={(event) => setQuestion(event.target.value)} required />
            </label>
            <button type="submit" disabled={!sessionId || !docId}>Ask</button>
          </form>

          {result && (
            <article className={`answer ${result.state}`}>
              <h2>{result.state === "evidence_only" ? "Evidence-only position" : "Blocked"}</h2>
              <p>{result.answer}</p>
              {result.conditions?.length > 0 && <p><strong>Conditions:</strong> {result.conditions.join("; ")}</p>}
              {result.irdai_position && <p><strong>IRDAI position:</strong> {result.irdai_position}</p>}
              {result.citations?.length > 0 && <p><strong>Citations:</strong> {result.citations.join(", ")}</p>}
              {result.audit_note && <pre>{result.audit_note}</pre>}
            </article>
          )}
        </section>

        <aside className="evidence-panel">
          <h2>Evidence</h2>
          {result?.evidence?.length
            ? result.evidence.map((item) => (
                <article className="evidence-card" key={item.alias}>
                  <strong>{item.alias}</strong>
                  <div>{item.doc_id}</div>
                  <div>Page {item.page}; clause {item.clause_id}</div>
                  <blockquote>{item.excerpt}</blockquote>
                </article>
              ))
            : <p>No evidence returned.</p>}
        </aside>
      </main>

      <button className="debug-toggle" onClick={() => setDebugOpen((open) => !open)} aria-expanded={debugOpen}>
        Debug
      </button>
      {debugOpen && (
        <aside className="debug-drawer">
          <h2>Debug drawer</h2>
          <p>Profile: local_cpu</p>
          <p>Generator: evidence_only</p>
          <p>Parser / chunker / embedder / lexical / vector switches are active through the experiment config.</p>
        </aside>
      )}
    </div>
  );
}
