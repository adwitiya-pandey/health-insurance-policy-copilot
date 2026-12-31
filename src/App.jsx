import { useEffect, useState } from "react";

async function api(path, options) {
  const response = await fetch(`/api${path}`, options);
  return response.json();
}

function SelectControl({ field, value, onChange }) {
  const options = field.options || [];
  return (
    <select value={value || "Select"} onChange={(event) => onChange(event.target.value)}>
      <option value="Select">Select</option>
      {options.map((option) => (
        <option key={String(option)} value={String(option)}>
          {typeof option === "boolean" ? (option ? "Yes" : "No") : String(option).replaceAll("_", " ")}
        </option>
      ))}
      {field.unknown_allowed && <option value="Unknown">Unknown</option>}
      {field.include_none && <option value="None">None</option>}
    </select>
  );
}

function SchemaField({ field, value, onChange, required }) {
  if (field.control === "select" || field.control === "repeatable_select") {
    if (field.control === "repeatable_select") {
      return (
        <select multiple value={Array.isArray(value) ? value : []} onChange={(event) =>
          onChange(Array.from(event.currentTarget.selectedOptions, (option) => option.value))
        }>
          {field.options_from_manifest
            ? <><option value="None">None</option><option value="Unknown">Unknown</option></>
            : (field.options || []).map((option) => <option key={option} value={option}>{option}</option>)}
        </select>
      );
    }
    return <SelectControl field={field} value={value} onChange={onChange} />;
  }
  if (field.control === "date") {
    return <input type="date" value={value || ""} onChange={(event) => onChange(event.target.value)} />;
  }
  if (field.control === "integer") {
    return <input type="number" min={field.minimum ?? 0} max={field.maximum ?? undefined} value={value || ""} onChange={(event) => onChange(event.target.value)} />;
  }
  if (field.control === "money_inr") {
    return <input type="number" min="0" step="1" placeholder="\u20B9" value={value || ""} onChange={(event) => onChange(event.target.value)} />;
  }
  if (field.control === "percent") {
    return <input type="number" min={field.minimum ?? 0} max={field.maximum ?? 100} value={value || ""} onChange={(event) => onChange(event.target.value)} />;
  }
  return <input type="text" maxLength={field.max_length} value={value || ""} onChange={(event) => onChange(event.target.value)} />;
}

function runtimeLabel(profile) {
  if (profile === "local_cpu" || profile === "local_safe") return "On this computer";
  if (profile === "colab_t4") return "On Colab";
  return "Checking";
}

function replyStatus(health) {
  if (!health) return { title: "Checking", detail: "Preparing the answer service" };
  if (health.generator_ready === false) {
    const reason = health.generator_readiness_reason === "insufficient_memory"
      ? "Not enough available memory for AI drafting"
      : health.generator_readiness_reason === "model_path_missing"
        ? "AI drafting is not configured"
        : "AI drafting is unavailable";
    return { title: "AI drafting unavailable", detail: reason };
  }
  if (health.generator_mode === "evidence_only") {
    return { title: "Cited evidence", detail: "AI drafting is off" };
  }
  if (health.generator_mode === "mock") {
    return { title: "Test response", detail: "Synthetic generator is active" };
  }
  return { title: "AI-assisted draft", detail: "Grounded in retrieved evidence" };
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
  const [fieldSchema, setFieldSchema] = useState(null);
  const [claimContext, setClaimContext] = useState({});
  const [modifiers, setModifiers] = useState({});
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [debug, setDebug] = useState(null);

  useEffect(() => {
    api("/health").then(setHealth);
    api("/field-schema").then(setFieldSchema);
    api("/documents").then((data) => {
      setDocuments(data.documents || []);
      setDocId(data.documents?.[0]?.doc_id || "");
    });
    api("/session", { method: "POST" }).then((data) => setSessionId(data.session_id));
  }, []);

  async function ask(event) {
    event.preventDefault();
    setLoading(true);
    setError("");
    try {
      const response = await fetch("/api/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session_id: sessionId, doc_id: docId, question, mode, claim_context: claimContext }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail?.message || "Backend request failed");
      setResult(data);
      const retrieval = await fetch("/api/retrieve", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({session_id: sessionId, doc_id: docId, question}),
      }).then((item) => item.json());
      setDebug(retrieval);
    } catch (caught) {
      setError(caught.message);
      setResult(null);
    } finally {
      setLoading(false);
    }
  }

  async function clearSession() {
    await api("/session/clear", { method: "POST" });
    setResult(null);
    setDebug(null);
    setQuestion("");
    setClaimContext({});
    setModifiers({});
  }

  function updateClaimContext(id, value) {
    setClaimContext((current) => ({ ...current, [id]: value }));
  }

  function updateModifier(id, value) {
    setModifiers((current) => ({ ...current, [id]: value }));
  }

  const claimTriageMissing = mode === "claim_triage" && fieldSchema?.claim_context_fields?.some((field) =>
    field.required_in_claim_triage && !claimContext[field.id]
  );

  const selected = documents.find((document) => document.doc_id === docId);
  const replies = replyStatus(health);

  return (
    <div className="app">
      <header>
        <h1>Cashless Pre-authorisation Clause Assist</h1>
        <div className="status">
          <div className="status-card">
            <span className="status-label">Runs</span>
            <strong>{runtimeLabel(health?.active_profile)}</strong>
          </div>
          <div className={`status-card ${health?.generator_ready === false ? "attention" : ""}`}>
            <span className="status-label">Answers</span>
            <strong>{replies.title}</strong>
            <span className="status-detail">{replies.detail}</span>
          </div>
          <div className={`status-card ${health?.status !== "ok" ? "attention" : "healthy"}`}>
            <span className="status-label">App</span>
            <strong>{health?.status === "ok" ? "Ready" : "Checking"}</strong>
          </div>
        </div>
      </header>

      <main>
        <aside className="left-panel">
          <h2>Mode</h2>
          <div className="mode-switch" role="group" aria-label="Question mode">
            <button type="button" className={mode === "claim_triage" ? "selected" : ""}
              aria-pressed={mode === "claim_triage"} onClick={() => setMode("claim_triage")}>
              Claim triage
            </button>
            <button type="button" className={mode === "clause_lookup" ? "selected" : ""}
              aria-pressed={mode === "clause_lookup"} onClick={() => setMode("clause_lookup")}>
              Clause lookup
            </button>
          </div>
          <p className="mode-help">
            {mode === "claim_triage"
              ? "Claim triage uses the fields below; required fields are marked *."
              : "Clause lookup needs the exact policy and a specific question only."}
          </p>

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

          {fieldSchema?.modifier_fields?.length > 0 && (
            <section className="field-group">
              <h2>Policy modifiers</h2>
              {fieldSchema.modifier_fields.map((field) => (
                <label key={field.id}>
                  {field.label}
                  {field.control === "repeatable_select" ? (
                    <select multiple value={Array.isArray(modifiers[field.id]) ? modifiers[field.id] : []}
                      onChange={(event) => updateModifier(field.id, Array.from(event.currentTarget.selectedOptions, (option) => option.value))}>
                      <option value="None">None</option>
                      {field.unknown_allowed && <option value="Unknown">Unknown</option>}
                    </select>
                  ) : (
                    <SchemaField field={field} value={modifiers[field.id]} onChange={(value) => updateModifier(field.id, value)} />
                  )}
                </label>
              ))}
            </section>
          )}

          {mode === "claim_triage" && fieldSchema && (
            <>
              {[
                ["claim_context_fields", "Claim context"],
                ["continuity_fields", "Continuity"],
                ["health_and_event_fields", "Health and event"],
                ["cost_sharing_fields", "Cost sharing"],
              ].map(([group, title]) => (
                <details className="field-group" open={group === "claim_context_fields"} key={group}>
                  <summary>{title}</summary>
                  {(fieldSchema[group] || []).map((field) => (
                    <label key={field.id}>
                      {field.label}{field.required_in_claim_triage ? " *" : ""}
                      {field.identifier_warning && <span className="field-warning">Do not enter direct identifiers.</span>}
                      <SchemaField field={field} value={claimContext[field.id]} required={field.required_in_claim_triage}
                        onChange={(value) => updateClaimContext(field.id, value)} />
                    </label>
                  ))}
                </details>
              ))}
              {claimTriageMissing && <p className="validation-warning">Complete the required claim-triage fields marked *.</p>}
            </>
          )}
          <p className="privacy">Do not enter names, policy numbers, phone, email, Aadhaar, PAN, or other identifiers.</p>
        </aside>

        <section className="main-panel">
          <form onSubmit={ask}>
            <label>Specific question
              <textarea value={question} onChange={(event) => setQuestion(event.target.value)} required />
            </label>
            <button type="submit" disabled={!sessionId || !docId || claimTriageMissing}>Ask</button>
            <button type="button" onClick={clearSession}>Clear session</button>
          </form>

          {loading && <article className="answer loading">Retrieving evidence...</article>}
          {error && <article className="answer backend-error"><h2>Backend error</h2><p>{error}</p></article>}
          {!loading && !error && !result && <article className="answer empty"><h2>Ready</h2><p>Enter a specific question to retrieve evidence.</p></article>}
          {result && (
            <article className={`answer ${result.state}`}>
              <h2>{result.state === "evidence_only" ? "Evidence-only position" : result.state === "blocked" ? "Quarantine blocked" : result.state}</h2>
              <p>{result.answer}</p>
              {result.conditions?.length > 0 && <p><strong>Conditions:</strong> {result.conditions.join("; ")}</p>}
              {result.irdai_position && <p><strong>IRDAI position:</strong> {result.irdai_position}</p>}
              {result.citations?.length > 0 && <p><strong>Citations:</strong> {result.citations.join(", ")}</p>}
              {result.audit_note && <><pre>{result.audit_note}</pre><button type="button" onClick={() => navigator.clipboard?.writeText(result.audit_note)}>Copy audit note</button></>}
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
                  <div>{item.source_type === "irdai" ? "IRDAI" : "Policy"}; Page {item.page}; clause {item.clause_id || "N/A"}</div>
                  <div>Retrieval score: {item.dense_score ?? item.score ?? "N/A"}; rerank score: {item.rerank_score ?? "N/A"}</div>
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
          <p>Config hash: {debug?.config_hash || "N/A"}</p>
          <p>Gate reason: {selected?.answering_enabled ? "answering enabled" : "PROVISIONAL_OR_QUARANTINED"}</p>
          <p>Policy pool: {debug?.policy_pool?.length ?? 0}; IRDAI pool: {debug?.irdai_pool?.length ?? 0}</p>
          <p>Latency: {JSON.stringify(debug?.latency_ms || {})}</p>
        </aside>
      )}
    </div>
  );
}
