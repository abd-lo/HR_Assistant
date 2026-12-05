import React, { useEffect, useRef, useState } from "react";
import { apiFetch } from "../api.js";

export default function EmployeePage() {
  const [tab, setTab] = useState("chat");
  const messagesEndRef = useRef(null);
  const [sessions, setSessions] = useState([]);
  const [activeSessionId, setActiveSessionId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [pendingDraft, setPendingDraft] = useState(null);
  const [confirming, setConfirming] = useState(false);
  const [balances, setBalances] = useState([]);
  const [requests, setRequests] = useState([]);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  async function loadSessions() {
    try {
      const data = await apiFetch("/chat/sessions");
      setSessions(data);
    } catch (err) {
      setError(err.message);
    }
  }

  async function loadLeaveData() {
    try {
      const [bal, reqs] = await Promise.all([
        apiFetch("/leave-balances"),
        apiFetch("/leave-requests"),
      ]);
      setBalances(bal);
      setRequests(reqs);
    } catch (err) {
      setError(err.message);
    }
  }

  useEffect(() => {
    loadSessions();
    loadLeaveData();
  }, []);

  useEffect(() => {
    if (tab === "chat") {
      messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
    }
  }, [messages, sending, tab]);

  async function openSession(sessionId) {
    setError("");
    setNotice("");
    setPendingDraft(null);
    setActiveSessionId(sessionId);
    try {
      const data = await apiFetch(`/chat/sessions/${sessionId}/messages`);
      setMessages(data);
    } catch (err) {
      setError(err.message);
    }
  }

  function startNewChat() {
    setActiveSessionId(null);
    setMessages([]);
    setPendingDraft(null);
    setError("");
    setNotice("");
  }

  async function handleSend(e) {
    e.preventDefault();
    const text = input.trim();
    if (!text || sending) return;

    setError("");
    setNotice("");
    setSending(true);
    setInput("");

    // Optimistic user bubble
    const tempUserMsg = {
      id: `temp-${Date.now()}`,
      role: "user",
      content: text,
    };
    setMessages((prev) => [...prev, tempUserMsg]);

    try {
      const res = await apiFetch("/chat/messages", {
        method: "POST",
        body: JSON.stringify({
          message: text,
          session_id: activeSessionId,
        }),
      });
      setActiveSessionId(res.session.id);
      setMessages((prev) => [
        ...prev,
        { ...res.assistant_message, model_used: res.model_used },
      ]);
      if (res.leave_draft) {
        setPendingDraft({
          leave_type: res.leave_draft.leave_type,
          start_date: res.leave_draft.start_date,
          end_date: res.leave_draft.end_date,
          reason: res.leave_draft.reason || "",
        });
      }
      loadSessions();
    } catch (err) {
      setError(err.message);
      setMessages((prev) => prev.filter((m) => m.id !== tempUserMsg.id));
    } finally {
      setSending(false);
    }
  }

  async function handleConfirmDraft(e) {
    e.preventDefault();
    if (!pendingDraft) return;
    setConfirming(true);
    setError("");
    try {
      await apiFetch("/leave-requests", {
        method: "POST",
        body: JSON.stringify({
          leave_type: pendingDraft.leave_type,
          start_date: pendingDraft.start_date,
          end_date: pendingDraft.end_date,
          reason: pendingDraft.reason.trim() || null,
        }),
      });
      setPendingDraft(null);
      setNotice("Leave request submitted to HR for review!");
      loadLeaveData();
    } catch (err) {
      setError(err.message);
    } finally {
      setConfirming(false);
    }
  }

  return (
    <div>
      <div className="tabs">
        <button
          className={`tab ${tab === "chat" ? "active" : ""}`}
          onClick={() => setTab("chat")}
        >
          HR Assistant Chat
        </button>
        <button
          className={`tab ${tab === "leave" ? "active" : ""}`}
          onClick={() => {
            setTab("leave");
            loadLeaveData();
          }}
        >
          My Leave Balances & Requests
        </button>
      </div>

      {error && <div className="alert error">{error}</div>}
      {notice && <div className="alert success">{notice}</div>}

      {tab === "chat" && (
        <div className="chat-layout">
          <aside className="sidebar">
            <button onClick={startNewChat}>+ New Chat</button>
            <div className="muted" style={{ marginTop: 6 }}>
              Your Sessions
            </div>
            {sessions.length === 0 && (
              <div className="muted">No previous sessions yet.</div>
            )}
            {sessions.map((s) => (
              <button
                key={s.id}
                className={`session-item ${
                  activeSessionId === s.id ? "active" : ""
                }`}
                onClick={() => openSession(s.id)}
              >
                {s.title}
              </button>
            ))}
          </aside>

          <section className="chat-box">
            <div className="messages">
              {messages.length === 0 && (
                <div className="muted">
                  Ask about company policy, check your leave balance, or draft a
                  leave request.
                </div>
              )}
              {messages.map((m) => (
                <div key={m.id} className={`msg ${m.role}`}>
                  <div>{m.content}</div>
                  {m.cited_sources && m.cited_sources.length > 0 && (
                    <div style={{ marginTop: 6 }}>
                      {m.cited_sources.map((src, i) => (
                        <span key={i} className="pill source">
                          {src.document_title}
                          {src.section_title ? ` — ${src.section_title}` : ""}
                        </span>
                      ))}
                    </div>
                  )}
                  {m.tool_calls && m.tool_calls.length > 0 && (
                    <div style={{ marginTop: 4 }}>
                      {m.tool_calls.map((tc, i) => (
                        <span key={i} className="pill tool">
                          Tool: {tc.tool}
                        </span>
                      ))}
                    </div>
                  )}
                  {m.model_used && (
                    <div style={{ marginTop: 4 }}>
                      <span className="pill">Model: {m.model_used}</span>
                    </div>
                  )}
                </div>
              ))}
              {sending && <div className="msg assistant muted">Thinking...</div>}
              <div ref={messagesEndRef} />
            </div>

            <form className="chat-input-bar" onSubmit={handleSend}>
              <textarea
                rows={2}
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey) {
                    e.preventDefault();
                    handleSend(e);
                  }
                }}
                placeholder="Ask a policy question, check leave balance, or draft leave... (Enter to send, Shift+Enter for new line)"
                disabled={sending}
              />
              <button type="submit" disabled={sending || !input.trim()}>
                Send
              </button>
            </form>
          </section>
        </div>
      )}

      {tab === "leave" && (
        <div>
          <div className="grid-3" style={{ marginBottom: 16 }}>
            {balances.map((b) => (
              <div className="card" key={b.leave_type} style={{ marginBottom: 0 }}>
                <div className="muted" style={{ textTransform: "uppercase" }}>
                  {b.leave_type} Leave
                </div>
                <div style={{ fontSize: 28, fontWeight: 700, margin: "4px 0" }}>
                  {b.remaining_days} days left
                </div>
                <div className="muted">
                  Used {b.used_days} of {b.total_days} days
                </div>
              </div>
            ))}
          </div>

          <div className="card">
            <h3 style={{ marginBottom: 12 }}>My Leave Requests</h3>
            {requests.length === 0 ? (
              <p className="muted">No leave requests submitted yet.</p>
            ) : (
              <table>
                <thead>
                  <tr>
                    <th>Type</th>
                    <th>Dates</th>
                    <th>Reason</th>
                    <th>Status</th>
                    <th>Submitted</th>
                  </tr>
                </thead>
                <tbody>
                  {requests.map((r) => (
                    <tr key={r.id}>
                      <td style={{ textTransform: "capitalize" }}>{r.leave_type}</td>
                      <td>
                        {r.start_date} → {r.end_date}
                      </td>
                      <td>{r.reason || "—"}</td>
                      <td>
                        <span className={`pill ${r.status}`}>{r.status}</span>
                      </td>
                      <td>{new Date(r.created_at).toLocaleString()}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </div>
      )}

      {pendingDraft && (
        <div className="modal-backdrop">
          <div className="modal-card">
            <h3 style={{ marginBottom: 4 }}>Confirm Leave Request</h3>
            <p className="muted" style={{ marginBottom: 14 }}>
              Review or edit the drafted details below before submitting to HR.
            </p>
            {error && <div className="alert error">{error}</div>}
            <form onSubmit={handleConfirmDraft}>
              <div className="form-row">
                <label>Leave Type</label>
                <select
                  value={pendingDraft.leave_type}
                  onChange={(e) =>
                    setPendingDraft({ ...pendingDraft, leave_type: e.target.value })
                  }
                  required
                >
                  <option value="annual">Annual</option>
                  <option value="sick">Sick</option>
                  <option value="unpaid">Unpaid</option>
                </select>
              </div>
              <div className="grid-2">
                <div className="form-row">
                  <label>Start Date</label>
                  <input
                    type="date"
                    value={pendingDraft.start_date}
                    onChange={(e) =>
                      setPendingDraft({ ...pendingDraft, start_date: e.target.value })
                    }
                    required
                  />
                </div>
                <div className="form-row">
                  <label>End Date</label>
                  <input
                    type="date"
                    value={pendingDraft.end_date}
                    onChange={(e) =>
                      setPendingDraft({ ...pendingDraft, end_date: e.target.value })
                    }
                    required
                  />
                </div>
              </div>
              <div className="form-row">
                <label>Reason (optional)</label>
                <textarea
                  rows={3}
                  value={pendingDraft.reason}
                  onChange={(e) =>
                    setPendingDraft({ ...pendingDraft, reason: e.target.value })
                  }
                  placeholder="Optional note for HR..."
                />
              </div>
              <div style={{ display: "flex", gap: 8, justifyContent: "flex-end" }}>
                <button
                  type="button"
                  className="secondary"
                  disabled={confirming}
                  onClick={() => {
                    setPendingDraft(null);
                    setError("");
                  }}
                >
                  Cancel
                </button>
                <button type="submit" className="success" disabled={confirming}>
                  {confirming ? "Submitting..." : "Confirm & Submit to HR"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
