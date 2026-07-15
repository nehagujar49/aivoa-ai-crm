import React, { useState, useEffect, useRef } from "react";
import {
  useAppDispatch,
  useAppSelector,
  setFormState,
  clearForm,
  addMessage,
  setChatStatus,
  setChatError,
  clearChat,
  setGroqApiKey,
  setUseMock,
  setSavedLogs,
  addSavedLog,
  setLoadingLogs,
} from "./store/store";
import {
  Send,
  Settings,
  Database,
  Sparkles,
  Check,
  AlertCircle,
  History,
  User,
  Calendar,
  TrendingUp,
  Layers,
  FileText,
  Clock,
  ShieldCheck,
  RefreshCw,
  Info,
} from "lucide-react";

const BACKEND_URL = "http://localhost:8000";

export default function App() {
  const dispatch = useAppDispatch();

  // Pull data from Redux store
  const form = useAppSelector((state) => state.form);
  const { messages, status, error } = useAppSelector((state) => state.chat);
  const { groqApiKey, useMock, savedLogs, loadingLogs } = useAppSelector((state) => state.crm);

  // Local UI state
  const [inputMessage, setInputMessage] = useState("");
  const [showSettings, setShowSettings] = useState(false);
  const [tempApiKey, setTempApiKey] = useState(groqApiKey);
  const [saveStatus, setSaveStatus] = useState("idle"); // idle | saving | success | error
  const [saveMessage, setSaveMessage] = useState("");

  const chatEndRef = useRef(null);

  // Auto-scroll chat to the bottom whenever messages change
  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, status]);

  // Load saved logs when the page first opens
  useEffect(() => {
    fetchSavedLogs();
  }, []);

  // Fetch all saved interaction logs from the backend
  const fetchSavedLogs = async () => {
    dispatch(setLoadingLogs(true));
    try {
      const response = await fetch(`${BACKEND_URL}/api/interactions`);
      if (response.ok) {
        const data = await response.json();
        dispatch(setSavedLogs(data));
      }
    } catch (e) {
      console.error("Failed to load logs:", e);
    } finally {
      dispatch(setLoadingLogs(false));
    }
  };

  // Save API key from the settings modal
  const handleSaveSettings = (e) => {
    e.preventDefault();
    dispatch(setGroqApiKey(tempApiKey));
    setShowSettings(false);
  };

  // Quick-fill example messages
  const suggestionChips = [
    "Today I met with Dr. John Smith, sentiment was positive, and we discussed Lantus.",
    "I shared the Brochure and clinical trial data with Dr. Smith.",
    "Actually, the sentiment was negative and the doctor seemed busy.",
    "Schedule a follow-up meeting with Dr. Jane Patel next Wednesday to send trial details.",
    "Change the interaction date to yesterday and add Jardiance to discussed products.",
  ];

  // Send a message to the AI backend
  const handleSendMessage = async (textToSend) => {
    if (!textToSend.trim() || status === "loading") return;

    setInputMessage("");
    dispatch(setChatError(null));
    dispatch(addMessage({ role: "user", content: textToSend }));
    dispatch(setChatStatus("loading"));

    // Build the full message history to send to the backend
    const historyPayload = [...messages, { role: "user", content: textToSend }].map((m) => ({
      role: m.role,
      content: m.content,
    }));

    try {
      const response = await fetch(`${BACKEND_URL}/api/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          messages: historyPayload,
          form_state: form,
          groq_api_key: groqApiKey,
          use_mock: useMock,
        }),
      });

      if (!response.ok) throw new Error(`Server error: ${response.status}`);

      const data = await response.json();

      // Update the form and add AI reply
      dispatch(setFormState(data.form_state));
      dispatch(addMessage({
        role: "assistant",
        content: data.message,
        toolRuns: data.tool_runs || [],
      }));
    } catch (err) {
      console.error(err);
      dispatch(setChatError(err.message));
      dispatch(addMessage({
        role: "assistant",
        content: `Sorry, I couldn't connect to the backend. Make sure it's running at ${BACKEND_URL}.`,
      }));
    } finally {
      dispatch(setChatStatus("idle"));
    }
  };

  // Save the current form data as an interaction log in the database
  const handleSaveInteraction = async () => {
    if (!form.hcpName) {
      setSaveStatus("error");
      setSaveMessage("HCP Name is required. Ask the AI to set it first!");
      return;
    }

    setSaveStatus("saving");
    setSaveMessage("");

    try {
      const response = await fetch(`${BACKEND_URL}/api/interactions`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          hcp_name: form.hcpName,
          date: form.date,
          sentiment: form.sentiment,
          products_discussed: form.productsDiscussed,
          summary: form.summary,
          materials_shared: form.materialsShared,
          follow_up_date: form.followUpDate,
          next_action: form.nextAction,
        }),
      });

      if (!response.ok) throw new Error("Failed to save to database.");

      const data = await response.json();
      dispatch(addSavedLog(data.interaction));
      dispatch(clearForm());
      setSaveStatus("success");
      setSaveMessage("Interaction logged to database successfully!");
      dispatch(addMessage({
        role: "assistant",
        content: `Done! I've saved the interaction with ${data.interaction.hcp_name} to the database. Form cleared for your next entry.`,
      }));

      // Auto-hide the success banner after 5 seconds
      setTimeout(() => {
        setSaveStatus("idle");
        setSaveMessage("");
      }, 5000);
    } catch (err) {
      setSaveStatus("error");
      setSaveMessage(err.message || "Failed to log interaction.");
    }
  };

  // Clear the form and chat history
  const handleClearAll = () => {
    dispatch(clearForm());
    dispatch(clearChat());
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", minHeight: "100vh" }}>

      {/* Top header bar */}
      <header className="app-header">
        <div className="header-inner">
          <div className="header-brand">
            <div className="brand-icon"><Database size={20} /></div>
            <div>
              <h1 className="brand-title">AIVOA Ai</h1>
              <p className="brand-subtitle">Healthcare Professional Module</p>
            </div>
          </div>

          <div className="header-actions">
            <div className="status-badge">
              <span className={`status-dot ${useMock ? "mock" : "live"}`}></span>
              <span>{useMock ? "Offline Mock Mode" : "Groq API Connected"}</span>
            </div>
            <button
              className="icon-btn"
              onClick={() => { setTempApiKey(groqApiKey); setShowSettings(true); }}
              title="Settings"
            >
              <Settings size={18} />
            </button>
          </div>
        </div>
      </header>

      {/* Main two-column layout */}
      <main className="main-grid">

        {/* LEFT: HCP Interaction Form (read-only, AI fills it) */}
        <section className="card">
          {/* Info banner */}
          <div className="info-banner">
            <Info size={16} />
            <span><strong>AI-First:</strong> Use the chat on the right to fill in these fields automatically.</span>
          </div>

          <div className="section-header">
            <h2 className="section-title"><FileText size={18} /> HCP Interaction Details</h2>
            {form.hcpName && <span className="ready-badge"><Check size={12} /> Log Ready</span>}
          </div>

          <div className="form-grid">
            {/* HCP Name */}
            <div className="field">
              <label className="field-label"><User size={12} /> HCP NAME</label>
              <input className="field-input" value={form.hcpName} disabled placeholder="Ask AI (e.g. Dr. John Smith)" />
            </div>

            {/* Date */}
            <div className="field">
              <label className="field-label"><Calendar size={12} /> MEETING DATE</label>
              <input className="field-input" type="date" value={form.date} disabled />
            </div>

            {/* Specialty */}
            <div className="field">
              <label className="field-label">SPECIALTY</label>
              <input className="field-input" value={form.hcpSpecialty} disabled placeholder="Auto-filled from database" />
            </div>

            {/* Clinic */}
            <div className="field">
              <label className="field-label">CLINIC / HOSPITAL</label>
              <input className="field-input" value={form.clinicName} disabled placeholder="Auto-filled from database" />
            </div>

            {/* Location */}
            <div className="field full-width">
              <label className="field-label">LOCATION</label>
              <input className="field-input" value={form.location} disabled placeholder="Auto-filled from database" />
            </div>

            {/* Sentiment */}
            <div className="field">
              <label className="field-label"><TrendingUp size={12} /> SENTIMENT</label>
              <div className="sentiment-row">
                {["Positive", "Neutral", "Negative"].map((s) => (
                  <span key={s} className={`sentiment-chip ${form.sentiment === s ? s.toLowerCase() : "off"}`}>{s}</span>
                ))}
              </div>
            </div>

            {/* Products */}
            <div className="field">
              <label className="field-label"><Layers size={12} /> PRODUCTS DISCUSSED</label>
              <div className="tags-box">
                {form.productsDiscussed.length > 0
                  ? form.productsDiscussed.map((p) => <span key={p} className="tag">{p}</span>)
                  : <span className="placeholder-text">None tagged yet</span>}
              </div>
            </div>

            {/* Summary */}
            <div className="field full-width">
              <label className="field-label">DISCUSSION SUMMARY</label>
              <textarea className="field-input" value={form.summary} disabled rows={3} placeholder="Ask AI to write a summary." />
            </div>

            {/* Materials */}
            <div className="field full-width">
              <label className="field-label">MATERIALS DISTRIBUTED</label>
              <div className="materials-grid">
                {["Brochure", "Clinical Trial Data", "Samples"].map((m) => {
                  const checked = form.materialsShared.includes(m);
                  return (
                    <div key={m} className={`material-item ${checked ? "checked" : ""}`}>
                      <span className={`checkbox ${checked ? "checked" : ""}`}>
                        {checked && <Check size={10} strokeWidth={3} />}
                      </span>
                      {m}
                    </div>
                  );
                })}
              </div>
            </div>

            {/* Follow-up */}
            <div className="field">
              <label className="field-label"><Clock size={12} /> FOLLOW-UP DATE</label>
              <input className="field-input" value={form.followUpDate || "No date set"} disabled />
            </div>

            {/* Next action */}
            <div className="field">
              <label className="field-label">NEXT ACTION</label>
              <input className="field-input" value={form.nextAction || "None specified"} disabled />
            </div>
          </div>

          {/* Save/error banner */}
          {saveMessage && (
            <div className={`alert-banner ${saveStatus}`}>
              {saveStatus === "success" ? <ShieldCheck size={16} /> : <AlertCircle size={16} />}
              <span>{saveMessage}</span>
            </div>
          )}

          {/* Form actions */}
          <div className="form-actions">
            <button className="btn-secondary" onClick={handleClearAll}>Clear Screen</button>
            <button
              className={`btn-primary ${!form.hcpName ? "disabled" : ""}`}
              onClick={handleSaveInteraction}
              disabled={saveStatus === "saving"}
            >
              <Database size={14} />
              {saveStatus === "saving" ? "Saving..." : "Log Interaction to Database"}
            </button>
          </div>
        </section>

        {/* RIGHT: AI Chat */}
        <section className="card chat-card">
          {/* Chat header */}
          <div className="chat-header">
            <div className="chat-title-group">
              <div className="chat-icon"><Sparkles size={16} /></div>
              <div>
                <h3 className="chat-title">AI Assistant Copilot</h3>
                <span className="chat-subtitle">LangGraph Engine</span>
              </div>
            </div>
            <div className="mode-badge">
              Mode: <span className={useMock ? "amber" : "green"}>{useMock ? "Simulation" : "Groq LLM"}</span>
            </div>
          </div>

          {/* Messages */}
          <div className="chat-messages">
            {messages.map((m, idx) => (
              <div key={idx} className={`message-wrap ${m.role}`}>
                <div className={`message-bubble ${m.role}`}>
                  <p>{m.content}</p>
                </div>
                {m.toolRuns && m.toolRuns.length > 0 && (
                  <div className="tool-badges">
                    <span className="tool-label">Tools triggered:</span>
                    {m.toolRuns.map((tool, tIdx) => (
                      <span key={tIdx} className="tool-badge">
                        <span className="tool-dot"></span>{tool}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            ))}

            {/* Loading indicator */}
            {status === "loading" && (
              <div className="message-wrap assistant">
                <div className="message-bubble assistant loading">
                  <RefreshCw size={14} className="spin" /> Analyzing with LangGraph...
                </div>
              </div>
            )}

            {/* Error */}
            {error && (
              <div className="error-banner">
                <AlertCircle size={14} /> {error}
              </div>
            )}

            <div ref={chatEndRef} />
          </div>

          {/* Suggestion chips */}
          <div className="chips-bar">
            <span className="chips-label">Try asking:</span>
            {suggestionChips.map((chip, i) => (
              <button
                key={i}
                className="chip"
                onClick={() => handleSendMessage(chip)}
                disabled={status === "loading"}
                title={chip}
              >
                {chip}
              </button>
            ))}
          </div>

          {/* Chat input */}
          <form
            className="chat-input-bar"
            onSubmit={(e) => { e.preventDefault(); handleSendMessage(inputMessage); }}
          >
            <input
              className="chat-input"
              type="text"
              value={inputMessage}
              onChange={(e) => setInputMessage(e.target.value)}
              disabled={status === "loading"}
              placeholder="Message your CRM assistant..."
            />
            <button
              type="submit"
              className={`send-btn ${inputMessage.trim() && status !== "loading" ? "active" : ""}`}
              disabled={!inputMessage.trim() || status === "loading"}
            >
              <Send size={16} />
            </button>
          </form>
        </section>
      </main>

      {/* Bottom: Saved logs history */}
      <section className="logs-section">
        <div className="card">
          <div className="section-header">
            <h3 className="section-title"><History size={18} /> Database Interaction Logs</h3>
            <button className="btn-secondary small" onClick={fetchSavedLogs} disabled={loadingLogs}>
              <RefreshCw size={12} className={loadingLogs ? "spin" : ""} /> Refresh
            </button>
          </div>

          {loadingLogs && savedLogs.length === 0 ? (
            <p className="empty-state">Loading from database...</p>
          ) : savedLogs.length === 0 ? (
            <div className="empty-state-box">
              <Database size={32} color="#444" />
              <p>No interactions saved yet.</p>
              <small>Log an interaction above to see it appear here.</small>
            </div>
          ) : (
            <div className="logs-grid">
              {savedLogs.map((log) => (
                <div key={log.id} className="log-card">
                  <div className="log-card-header">
                    <div>
                      <h4 className="log-name">{log.hcp_name}</h4>
                      <p className="log-date"><Clock size={10} /> Logged: {new Date(log.created_at).toLocaleDateString()}</p>
                    </div>
                    {log.sentiment && (
                      <span className={`sentiment-chip small ${log.sentiment.toLowerCase()}`}>{log.sentiment}</span>
                    )}
                  </div>

                  <p className="log-summary">{log.summary || "No summary."}</p>

                  {log.products_discussed.length > 0 && (
                    <div className="log-tags">
                      {log.products_discussed.map((p, i) => <span key={i} className="log-tag">{p}</span>)}
                    </div>
                  )}

                  {(log.follow_up_date || log.next_action) && (
                    <div className="log-followup">
                      <span className="followup-label">Next Step:</span>
                      {log.follow_up_date && <span>Date: {log.follow_up_date}</span>}
                      {log.next_action && <span>Action: {log.next_action}</span>}
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </section>

      {/* Settings modal */}
      {showSettings && (
        <div className="modal-overlay" onClick={() => setShowSettings(false)}>
          <div className="modal" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h3><Settings size={18} /> API Configuration</h3>
              <button className="close-btn" onClick={() => setShowSettings(false)}>✕</button>
            </div>

            <form onSubmit={handleSaveSettings}>
              {/* Mock mode toggle */}
              <div className="toggle-row">
                <div>
                  <strong>Offline Mock Mode</strong>
                  <p>Run without API billing</p>
                </div>
                <button
                  type="button"
                  className={`toggle ${useMock ? "on" : ""}`}
                  onClick={() => dispatch(setUseMock(!useMock))}
                >
                  <span className={`toggle-thumb ${useMock ? "on" : ""}`} />
                </button>
              </div>

              {/* API key */}
              <div className="field" style={{ marginTop: "1rem" }}>
                <label className="field-label">
                  GROQ API KEY
                  {!useMock && !groqApiKey && <span className="key-warning"> ⚠ Key needed</span>}
                </label>
                <input
                  className="field-input"
                  type="password"
                  value={tempApiKey}
                  onChange={(e) => setTempApiKey(e.target.value)}
                  placeholder="gsk_..."
                  style={{ opacity: 1, cursor: "text", color: "#e4e4e7" }}
                />
                <p className="field-hint">Stored locally in your browser. Never shared.</p>
              </div>

              <div className="modal-actions">
                <button type="button" className="btn-secondary" onClick={() => setShowSettings(false)}>Cancel</button>
                <button type="submit" className="btn-primary">Save Settings</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
