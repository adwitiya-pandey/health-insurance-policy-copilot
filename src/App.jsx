import { useEffect, useRef, useState } from "react";

const DEMO_SCENARIOS = [
  {
    id: "synthetic_cashless_admission",
    label: "Synthetic Cashless Admission",
    question: "Which selected-policy clauses are relevant to this synthetic cashless admission?",
    context: {
      policy_start_date: "2026-12-01",
      policy_expiry_date: "2027-11-30",
      current_sum_insured: "1000000",
      claim_type: "cashless_pre_authorisation",
      claim_stage: "admitted",
      cause_type: "illness",
      admission_date: "2027-01-01",
      diagnosis_or_procedure: "Synthetic inpatient admission",
    },
  },
];

const TITLE_CASE_ACRONYMS = new Map([
  ["aadhaar", "Aadhaar"],
  ["api", "API"],
  ["hdfc", "HDFC"],
  ["irdai", "IRDAI"],
  ["inr", "INR"],
  ["pdf", "PDF"],
  ["pan", "PAN"],
  ["uin", "UIN"],
]);
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

function titleCase(value) {
  const text = String(value ?? "")
    .replace(/([a-z0-9])([A-Z])/g, "$1 $2")
    .replace(/_+/g, " ")
    .trim()
    .toLowerCase();
  return text.replace(/(^|[\s-])([\p{L}\p{N}]+)/gu, (_match, separator, word) =>
    separator + (TITLE_CASE_ACRONYMS.get(word) || `${word[0].toUpperCase()}${word.slice(1)}`)
  );
}

function dateForDisplay(value) {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value || "");
  if (!match) return value || "";
  const [, year, month, day] = match;
  const monthIndex = Number(month) - 1;
  return monthIndex >= 0 && monthIndex < MONTHS.length ? `${day}-${MONTHS[monthIndex]}-${year}` : value;
}

function dateForStorage(value) {
  const match = /^(\d{2})-([A-Za-z]{3})-(\d{4})$/.exec(value.trim());
  if (!match) return "";
  const [, day, month, year] = match;
  const monthIndex = MONTHS.findIndex((name) => name.toLocaleLowerCase() === month.toLocaleLowerCase());
  if (monthIndex < 0) return "";
  const parsed = new Date(Number(year), monthIndex, Number(day));
  if (parsed.getFullYear() !== Number(year) || parsed.getMonth() !== monthIndex || parsed.getDate() !== Number(day)) return "";
  return `${year}-${String(monthIndex + 1).padStart(2, "0")}-${day}`;
}

function validISODate(value) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value || "")) return false;
  const parsed = new Date(`${value}T00:00:00Z`);
  return !Number.isNaN(parsed.valueOf()) && parsed.toISOString().slice(0, 10) === value;
}

function moneyForDisplay(value) {
  if (value === undefined || value === null || value === "") return "";
  const amount = Number(String(value).replace(/[₹,\s]/g, ""));
  return Number.isFinite(amount) ? `₹${new Intl.NumberFormat("en-IN", { maximumFractionDigits: 2 }).format(amount)}` : String(value);
}

function moneyForStorage(value) {
  return value.replace(/[₹,\s]/g, "");
}

function displayFieldValue(field, value) {
  if (field.control === "date") return dateForDisplay(value);
  if (field.control === "money_inr") return moneyForDisplay(value);
  if (field.control === "percent") return `${value}%`;
  if (field.control === "select" || field.control === "repeatable_select") return titleCase(value);
  return String(value);
}

function requiredFieldIsIncomplete(field, value) {
  if (value === undefined || value === null || value === "" || value === "Select") return true;
  if (value === "Unknown") return !field.unknown_allowed;
  if (field.control === "select") {
    const choices = (field.options || []).map(String);
    if (field.unknown_allowed) choices.push("Unknown");
    if (field.include_none) choices.push("None");
    return !choices.includes(String(value));
  }
  if (field.control === "date") return !validISODate(String(value));
  if (field.control === "money_inr") return !Number.isFinite(Number(value)) || Number(value) < 0;
  if (field.control === "integer" || field.control === "percent") {
    const amount = Number(value);
    return !Number.isFinite(amount) || amount < (field.minimum ?? 0) || amount > (field.maximum ?? Number.POSITIVE_INFINITY);
  }
  return false;
}

async function api(path, options) {
  const response = await fetch(`/api${path}`, options);
  return response.json();
}

function SelectControl({ field, value, onChange }) {
  const options = field.options || [];
  const selectedValue = value === undefined || value === null || value === "" ? "Select" : String(value);
  return (
    <select value={selectedValue} onChange={(event) => onChange(event.target.value)}>
      <option value="Select">Select</option>
      {options.map((option) => (
        <option key={String(option)} value={String(option)}>
          {typeof option === "boolean" ? (option ? "Yes" : "No") : titleCase(option)}
        </option>
      ))}
      {field.unknown_allowed && <option value="Unknown">Unknown</option>}
      {field.include_none && <option value="None">None</option>}
    </select>
  );
}

function SchemaField({ field, value, onChange }) {
  if (field.control === "select" || field.control === "repeatable_select") {
    if (field.control === "repeatable_select") {
      return (
        <select multiple value={Array.isArray(value) ? value : []} onChange={(event) =>
          onChange(Array.from(event.currentTarget.selectedOptions, (option) => option.value))
        }>
          {field.options_from_manifest
            ? <><option value="None">None</option><option value="Unknown">Unknown</option></>
            : (field.options || []).map((option) => <option key={option} value={option}>{titleCase(option)}</option>)}
        </select>
      );
    }
    return <SelectControl field={field} value={value} onChange={onChange} />;
  }
  if (field.control === "radio") {
    return (
      <div className="radio-options" role="radiogroup" aria-label={titleCase(field.label)}>
        {(field.options || []).map((option) => (
          <label className="radio-option" key={String(option)}>
            <input
              type="radio"
              name={field.id}
              value={String(option)}
              checked={String(value ?? "") === String(option)}
              onChange={() => onChange(String(option))}
            />
            <span>{typeof option === "boolean" ? (option ? "Yes" : "No") : titleCase(option)}</span>
          </label>
        ))}
      </div>
    );
  }
  if (field.control === "date") {
    return <input type="text" inputMode="text" placeholder="DD-MMM-YYYY" value={dateForDisplay(value)}
      onChange={(event) => onChange(dateForStorage(event.target.value) || event.target.value)} />;
  }
  if (field.control === "integer") {
    return <input type="number" min={field.minimum ?? 0} max={field.maximum ?? undefined} value={value || ""} onChange={(event) => onChange(event.target.value)} />;
  }
  if (field.control === "money_inr") {
    return <input type="text" inputMode="decimal" placeholder="₹" value={moneyForDisplay(value)}
      onChange={(event) => onChange(moneyForStorage(event.target.value))} />;
  }
  if (field.control === "percent") {
    return <input type="number" min={field.minimum ?? 0} max={field.maximum ?? 100} value={value || ""} onChange={(event) => onChange(event.target.value)} />;
  }
  return <input type="text" maxLength={field.max_length} value={value || ""} onChange={(event) => onChange(event.target.value)} />;
}

function runtimeLabel(profile) {
  if (profile === "local_cpu" || profile === "local_safe") return "Local CPU";
  if (profile === "colab_t4") return "Colab T4";
  return "Checking";
}

export default function App() {
  const [health, setHealth] = useState(null);
  const [documents, setDocuments] = useState([]);
  const [docId, setDocId] = useState("");
  const [question, setQuestion] = useState(DEMO_SCENARIOS[0].question);
  const [mode, setMode] = useState("claim_triage");
  const [result, setResult] = useState(null);
  const [chatTurns, setChatTurns] = useState([]);
  const [sessionId, setSessionId] = useState("");
  const [debugOpen, setDebugOpen] = useState(false);
  const [fieldSchema, setFieldSchema] = useState(null);
  const [claimContext, setClaimContext] = useState({ ...DEMO_SCENARIOS[0].context });
  const [modifiers, setModifiers] = useState({});
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [debug, setDebug] = useState(null);
  const [scenarioId, setScenarioId] = useState(DEMO_SCENARIOS[0].id);
  const [reviewFlaggedTurnIds, setReviewFlaggedTurnIds] = useState([]);
  const [copyStatus, setCopyStatus] = useState("");
  const [copyStatusTurnId, setCopyStatusTurnId] = useState(null);
  const chatHistoryRef = useRef(null);
  const nextTurnIdRef = useRef(0);
  const shouldAutoScrollRef = useRef(true);

  useEffect(() => {
    api("/health").then(setHealth);
    api("/field-schema").then(setFieldSchema);
    api("/documents").then((data) => {
      setDocuments(data.documents || []);
      setDocId(data.documents?.[0]?.doc_id || "");
    });
    api("/session", { method: "POST" }).then((data) => setSessionId(data.session_id));
  }, []);

  useEffect(() => {
    const history = chatHistoryRef.current;
    if (history && shouldAutoScrollRef.current) history.scrollTop = history.scrollHeight;
  }, [chatTurns]);

  function queueChatScroll() {
    const history = chatHistoryRef.current;
    shouldAutoScrollRef.current = !history || history.scrollHeight - history.scrollTop - history.clientHeight < 80;
  }

  async function ask(event) {
    event.preventDefault();
    const currentQuestion = question.trim();
    if (!currentQuestion) return;
    const turnId = ++nextTurnIdRef.current;
    queueChatScroll();
    setChatTurns((turns) => [...turns, { id: turnId, question: currentQuestion, loading: true, result: null, error: "" }]);
    setQuestion("");
    setLoading(true);
    setError("");
    try {
      const response = await fetch("/api/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session_id: sessionId, doc_id: docId, question: currentQuestion, mode, claim_context: claimContext }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail?.message || "Backend request failed");
      setResult(data);
      const retrieval = await fetch("/api/retrieve", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session_id: sessionId, doc_id: docId, question: currentQuestion }),
      }).then((item) => item.json());
      setDebug(retrieval);
      queueChatScroll();
      setChatTurns((turns) => turns.map((turn) =>
        turn.id === turnId ? { ...turn, loading: false, result: data } : turn
      ));
    } catch (caught) {
      setError(caught.message);
      setResult(null);
      queueChatScroll();
      setChatTurns((turns) => turns.map((turn) =>
        turn.id === turnId ? { ...turn, loading: false, error: caught.message } : turn
      ));
    } finally {
      setLoading(false);
    }
  }

  async function clearSession() {
    setSessionId("");
    try {
      await api("/session/clear", { method: "POST" });
      const session = await api("/session", { method: "POST" });
      if (!session.session_id) throw new Error("The new session could not be created.");
      setSessionId(session.session_id);
      setResult(null);
      setDebug(null);
      setError("");
      setQuestion("");
      setScenarioId("");
      setChatTurns([]);
      setReviewFlaggedTurnIds([]);
      setCopyStatus("");
      setCopyStatusTurnId(null);
      setClaimContext({});
      setModifiers({});
    } catch (caught) {
      setError(caught.message);
    }
  }

  async function selectDocument(nextDocId) {
    if (nextDocId === docId) return;
    setDocId(nextDocId);
    setSessionId("");
    setResult(null);
    setDebug(null);
    setError("");
    setQuestion("");
    setScenarioId("");
    setChatTurns([]);
    setReviewFlaggedTurnIds([]);
    setCopyStatus("");
    setCopyStatusTurnId(null);
    setClaimContext({});
    setModifiers({});
    try {
      const session = await api("/session", { method: "POST" });
      if (!session.session_id) throw new Error("The new session could not be created.");
      setSessionId(session.session_id);
    } catch (caught) {
      setError(caught.message);
    }
  }

  function changeMode(nextMode) {
    if (nextMode === mode) return;
    setMode(nextMode);
    setResult(null);
    setDebug(null);
    setError("");
    setQuestion("");
    setReviewFlaggedTurnIds([]);
    setCopyStatus("");
    setCopyStatusTurnId(null);
  }

  function applyScenario(id) {
    setScenarioId(id);
    const scenario = DEMO_SCENARIOS.find((item) => item.id === id);
    setClaimContext(scenario ? { ...scenario.context } : {});
    setQuestion(scenario?.question || "");
    setResult(null);
    setError("");
    setReviewFlaggedTurnIds([]);
  }

  async function copyAuditNote(auditNote, turnId) {
    try {
      await navigator.clipboard.writeText(auditNote);
      setCopyStatusTurnId(turnId);
      setCopyStatus("Audit note copied.");
    } catch (caught) {
      setCopyStatusTurnId(turnId);
      setCopyStatus(`Could not copy the audit note: ${caught.message}`);
    }
  }

  function updateClaimContext(id, value) {
    setClaimContext((current) => ({ ...current, [id]: value }));
  }

  function updateModifier(id, value) {
    setModifiers((current) => ({ ...current, [id]: value }));
  }

  const claimTriageMissing = mode === "claim_triage" && fieldSchema?.claim_context_fields?.some((field) =>
    field.required_in_claim_triage && requiredFieldIsIncomplete(field, claimContext[field.id])
  );

  const selected = documents.find((document) => document.doc_id === docId);
  const contextGroups = [
    ["claim_context_fields", "Claim Context"],
    ["continuity_fields", "Continuity"],
    ["health_and_event_fields", "Health And Event"],
    ["cost_sharing_fields", "Cost Sharing"],
  ];
  const allClaimFields = contextGroups.flatMap(([group]) => fieldSchema?.[group] || []);
  const enteredFacts = allClaimFields.filter((field) => claimContext[field.id]);
  const engineLabel = !health
    ? "Checking"
    : health.generator_mode === "evidence_only"
      ? "Synthetic"
      : health.generator_mode === "mock"
        ? "Test"
        : "Local LLM";
  const stateLabel = error ? "Needs Attention" : result?.state === "blocked" ? "Blocked" : result ? "Answered" : "Ready";

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <svg className="brand-mark" viewBox="0 0 48 48" role="img" aria-label="Health Insurance Agent Copilot">
            <defs>
              <linearGradient id="brand-shield" x1="0" y1="0" x2="1" y2="1">
                <stop offset="0" stopColor="#0d9488" />
                <stop offset="1" stopColor="#0284c7" />
              </linearGradient>
            </defs>
            <path d="M24 3 43 10v12c0 11.6-7.8 18.9-19 23C12.8 40.9 5 33.6 5 22V10L24 3Z" fill="url(#brand-shield)" />
            <path d="M10 24h8l4-8 5 16 4-8h7" fill="none" stroke="#fff" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
          <div>
            <h1>Health Insurance Agent Copilot</h1>
            <p>Cashless Pre-authorisation · Synthetic demo</p>
          </div>
        </div>
        <div className="mode-switch" role="group" aria-label="Question mode">
          <button type="button" className={mode === "claim_triage" ? "selected" : ""}
            aria-pressed={mode === "claim_triage"} onClick={() => changeMode("claim_triage")}>
            {titleCase("Claim Triage")}
          </button>
          <button type="button" className={mode === "clause_lookup" ? "selected" : ""}
            aria-pressed={mode === "clause_lookup"} onClick={() => changeMode("clause_lookup")}>
            {titleCase("Clause Lookup")}
          </button>
        </div>
        <div className="topbar-actions">
          <div className="header-pills" role="status" aria-label="System status">
            <span className="status-pill">Profile: {runtimeLabel(health?.active_profile)}</span>
            <span className="status-pill">Corpus: Synthetic</span>
            <span className="status-pill">Engine: {engineLabel}</span>
            <span className={`status-pill state-pill ${error ? "state-error" : result?.state === "blocked" ? "state-blocked" : ""}`}>
              <span className="status-dot" />State: {stateLabel}
            </span>
          </div>
          <button type="button" className="debug-header-button" onClick={() => setDebugOpen((open) => !open)} aria-expanded={debugOpen}>Debug</button>
          <button type="button" className="reset-button" onClick={clearSession}>Reset</button>
        </div>
      </header>

      <div className="disclaimer">
        <span aria-hidden="true">ⓘ</span>
        Synthetic / de-identified facts only — clause assistance, not a final claim decision.
      </div>

      <main className="console-layout">
        <aside className="left-panel">
          <div className="panel-heading">
            <h2>{titleCase("Case Context")}</h2>
            {mode === "claim_triage" && <span className="required-legend">*Required</span>}
          </div>
          {mode === "claim_triage" && (
            <label className="scenario-label">Demo Scenarios: Select Preset
              <select value={scenarioId} onChange={(event) => applyScenario(event.target.value)}>
                <option value="">Select Preset...</option>
                {DEMO_SCENARIOS.map((scenario) => (
                  <option key={scenario.id} value={scenario.id}>{titleCase(scenario.label)}</option>
                ))}
              </select>
            </label>
          )}

          <section className="identity-section">
            <h3>{titleCase("Policy Identity")}</h3>
            <label>Selected Policy Wording
            <select value={docId} onChange={(event) => selectDocument(event.target.value)}>
              {documents.map((document) => (
                <option key={document.doc_id} value={document.doc_id}>{titleCase(document.product)} — {document.doc_id}</option>
              ))}
            </select>
            </label>
            <div className="schema-fields identity-fields">
              <label>Product *
                <input value={selected?.product || ""} readOnly />
              </label>
              <label>UIN *
                <input value={selected?.uin || ""} readOnly />
              </label>
              <label>Wording Version *
                <input value={selected?.wording_version || ""} readOnly />
              </label>
              {fieldSchema?.modifier_fields?.map((field) => (
                <label key={field.id}>
                  {titleCase(field.label)}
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
              <label className="document-id-field">Document Reference
                <input value={selected?.doc_id || ""} readOnly />
              </label>
            </div>
            <div className={`gate ${selected?.answering_enabled ? "clear" : "blocked"}`}>
              {selected?.answering_enabled
                ? `Synthetic fixture · Audit status: ${titleCase(selected.audit_status)}.`
                : "Provisional fixture · Answering is disabled pending owner audit."}
            </div>
          </section>

          {mode === "claim_triage" && fieldSchema && (
            <>
              {contextGroups.map(([group, title], index) => {
                const fields = fieldSchema[group] || [];
                if (!fields.length) return null;
                const FieldGroup = index === 0 ? "section" : "details";
                return (
                  <FieldGroup className={`field-group ${index === 0 ? "required-fields" : "optional-fields"}`} key={group}>
                    {index === 0 ? <h3>{titleCase(title)}</h3> : <summary>{titleCase(title)}</summary>}
                    <div className="schema-fields">
                      {fields.map((field) => (
                        <label className={field.id === "diagnosis_or_procedure" ? "wide-field" : ""} key={field.id}>
                          {titleCase(field.label)}{field.required_in_claim_triage ? <span className="required-star"> *</span> : ""}
                          {field.identifier_warning && <span className="field-warning">Do Not Enter Direct Identifiers.</span>}
                          <SchemaField field={field} value={claimContext[field.id]}
                            onChange={(value) => updateClaimContext(field.id, value)} />
                        </label>
                      ))}
                    </div>
                  </FieldGroup>
                );
              })}
              {claimTriageMissing && <p className="validation-warning">Complete required fields with valid values. Use Unknown only where it is offered.</p>}
              <section className="entered-facts">
                <h3>{titleCase("Chat-Stated Facts")}</h3>
                <div className="fact-chips">
                  {enteredFacts.length
                    ? enteredFacts.map((field) => (
                      <span className="fact-chip" key={field.id}>
                        {titleCase(field.label)}: {displayFieldValue(field, claimContext[field.id])}
                      </span>
                    ))
                    : <span className="muted-fact">No synthetic claim facts entered.</span>}
                </div>
              </section>
            </>
          )}
          <p className="privacy">Do not enter policy numbers, names, phone, email, Aadhaar, PAN, or other identifiers.</p>
        </aside>

        <section className="main-panel">
          <div className="conversation">
            <div className="chat-history" ref={chatHistoryRef} aria-live="polite">
              {chatTurns.length === 0 && (
                <article className="answer-card empty">
                  <div className="answer-card-header">
                    <div className="answer-badges">
                      <span className="answer-badge">Ready For Your Question</span>
                    </div>
                    <span className="policy-chip">{selected?.product || "Synthetic Policy"} | {selected?.wording_version || "Version Not Set"}</span>
                  </div>
                <div className="answer-content empty-content">
                  <h2>Ask about the selected policy</h2>
                  <p>Enter a specific question. Answers are grounded in the selected wording and relevant regulatory evidence.</p>
                </div>
                </article>
              )}
              {chatTurns.map((turn) => {
                const turnResult = turn.result;
                const evidenceItems = turnResult?.evidence || [];
                const visibleCitations = turnResult?.citations || [];
                const statedFactsUsed = Array.isArray(turnResult?.stated_facts_used)
                  ? turnResult.stated_facts_used
                  : Object.entries(turnResult?.stated_facts_used || {}).map(([key, value]) => `${titleCase(key)}: ${value}`);
                const conditions = [...(turnResult?.conditions || []), ...(turnResult?.exceptions || [])]
                  .filter((item) => !/^audit status:/i.test(item));
                const answerBadge = turnResult
                  ? turnResult.state === "blocked"
                    ? "Answering Disabled"
                    : turnResult.state === "evidence_only"
                      ? "Evidence Only"
                      : conditions.length > 0
                        ? "Answer With Conditions"
                        : "Clause Position"
                  : turn.loading
                    ? "Retrieving Evidence"
                    : "Needs Attention";
                const isFlagged = reviewFlaggedTurnIds.includes(turn.id);

                return (
                  <div className="conversation-turn" key={turn.id}>
                    <div className="user-question">{turn.question}</div>
                    <article className={`answer-card ${turnResult?.state || (turn.error ? "error" : "loading")}`}>
                      <div className="answer-card-header">
                        <div className="answer-badges">
                          <span className={`answer-badge ${turnResult?.state || ""}`}>{answerBadge}</span>
                          {turnResult?.state !== "blocked" && evidenceItems.some((item) => item.source_type === "irdai") && (
                            <span className="answer-badge">IRDAI Evidence Included</span>
                          )}
                        </div>
                        <span className="policy-chip">{selected?.product || "Synthetic Policy"} | {selected?.wording_version || "Version Not Set"}</span>
                      </div>

                      {turn.loading && <div className="answer-content"><p>Retrieving policy and regulatory evidence...</p></div>}
                      {turn.error && <div className="answer-content backend-error"><h2>We could not complete that request</h2><p>{turn.error}</p></div>}
                      {turnResult && (
                        <>
                          <div className="answer-content">
                            {turnResult.override_banner && <div className="regulatory-banner">{turnResult.override_banner}</div>}
                            <h2>{turnResult.state === "blocked" ? "Answering is disabled" : turnResult.state === "evidence_only" ? "Evidence for human review" : "Clause position"}</h2>
                            <p>{turnResult.answer}</p>
                            {conditions.length > 0 && (
                              <section className="answer-section"><h3>Conditions &amp; Exceptions</h3><ul>{conditions.map((item, index) => <li key={index}>{item}</li>)}</ul></section>
                            )}
                            {statedFactsUsed.length > 0 && (
                              <section className="answer-section"><h3>Stated Facts Used</h3><div className="stated-facts-bar">{statedFactsUsed.map((fact, index) => <span key={index}>{fact}</span>)}</div></section>
                            )}
                            {turnResult.what_could_change?.length > 0 && (
                              <div className="what-could-change"><span aria-hidden="true">⚠</span><strong>What could change this position:</strong> {turnResult.what_could_change.join("; ")}
                              </div>
                            )}
                            {turnResult.irdai_position && <section className="answer-section"><h3>Regulatory Context</h3><p>{turnResult.irdai_position}</p></section>}
                            {visibleCitations.length > 0 && <p className="citation-line">Cited Evidence: {visibleCitations.map((alias) => <span className="citation-alias" key={alias}>{alias}</span>)}</p>}
                          </div>
                          {evidenceItems.length > 0 && (
                            <section className="evidence-section">
                              {evidenceItems.map((item, index) => (
                                <details className="evidence-item" key={item.alias} open={index === 1 && item.source_type === "policy"}>
                                  <summary><span className="evidence-chevron" aria-hidden="true" />Evidence <span className="citation-alias">{item.alias}</span> {item.source_type === "irdai" ? "IRDAI" : "Policy"} · {item.clause_id || "Section not specified"} (PDF p. {item.page ?? "N/A"})</summary>
                                  <div className="evidence-meta">Source: {item.doc_id}</div>
                                  <blockquote>{item.excerpt}</blockquote>
                                </details>
                              ))}
                            </section>
                          )}
                          <footer className="answer-footer">
                            <span>Clause assistance only. Final claim decision remains with the TPA and insurer.</span>
                            <div className="answer-actions">
                              {turnResult.audit_note && <button type="button" className="copy-button" onClick={() => copyAuditNote(turnResult.audit_note, turn.id)}>
                                <span aria-hidden="true">▢</span>Copy Audit Note
                              </button>}
                              <button type="button" className={`flag-button ${isFlagged ? "flagged" : ""}`}
                                onClick={() => setReviewFlaggedTurnIds((ids) =>
                                  isFlagged ? ids.filter((id) => id !== turn.id) : [...ids, turn.id]
                                )}>
                                <span aria-hidden="true">⚑</span>{isFlagged ? "Flagged For Review" : "Flag For Review"}
                              </button>
                            </div>
                            {copyStatus && copyStatusTurnId === turn.id && <span className="copy-status" role="status">{copyStatus}</span>}
                            {isFlagged && <span className="review-status" role="status">Flagged locally for this browser session.</span>}
                          </footer>
                        </>
                      )}
                    </article>
                  </div>
                );
              })}
            </div>

            <form className="composer" onSubmit={ask}>
              <div className="composer-input">
                <textarea value={question} onChange={(event) => setQuestion(event.target.value)} placeholder="Ask a clause or follow-up question..." required aria-label="Question" />
                <button type="submit" aria-label="Send question" disabled={!sessionId || !docId || claimTriageMissing || loading}>
                  {loading ? <span className="spinner" aria-hidden="true" /> : <svg viewBox="0 0 24 24" aria-hidden="true"><path d="m3 11 18-8-7 18-3-7-8-3Zm8 3 5-5" /></svg>}
                </button>
              </div>
              <p>Do not enter policy numbers, names, or IDs.</p>
            </form>
          </div>
        </section>
      </main>

      {debugOpen && (
        <aside className="debug-drawer">
          <h2>Debug Drawer</h2>
          <p>Profile: {runtimeLabel(health?.active_profile)}</p>
          <p>Generator: {engineLabel}</p>
          <p>Config Hash: {debug?.config_hash || "N/A"}</p>
          <p>Gate Reason: {selected?.answering_enabled ? "Answering Enabled" : "Provisional Or Quarantined"}</p>
          <p>Policy Pool: {debug?.policy_pool?.length ?? 0}; IRDAI Pool: {debug?.irdai_pool?.length ?? 0}</p>
          <p>Latency: {JSON.stringify(debug?.latency_ms || {})}</p>
          <button type="button" className="debug-close" onClick={() => setDebugOpen(false)}>Close Debug</button>
        </aside>
      )}
    </div>
  );
}
