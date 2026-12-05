import React, { useEffect, useState } from "react";
import { apiFetch } from "../api.js";

export default function HrPage() {
  const [tab, setTab] = useState("policies");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  // Policies state
  const [policies, setPolicies] = useState([]);
  const [editingId, setEditingId] = useState(null);
  const [title, setTitle] = useState("");
  const [content, setContent] = useState("");
  const [savingPolicy, setSavingPolicy] = useState(false);

  // Leave inbox state
  const [leaveRequests, setLeaveRequests] = useState([]);

  // Session browser state
  const [employees, setEmployees] = useState([]);
  const [selectedEmpId, setSelectedEmpId] = useState("");
  const [empSessions, setEmpSessions] = useState([]);
  const [selectedSessionId, setSelectedSessionId] = useState("");
  const [transcript, setTranscript] = useState([]);

  async function loadPolicies() {
    try {
      setPolicies(await apiFetch("/hr/policies"));
    } catch (err) {
      setError(err.message);
    }
  }

  async function loadLeaveInbox() {
    try {
      setLeaveRequests(await apiFetch("/hr/leave-requests"));
    } catch (err) {
      setError(err.message);
    }
  }

  async function loadEmployees() {
    try {
      setEmployees(await apiFetch("/hr/employees"));
    } catch (err) {
      setError(err.message);
    }
  }

  useEffect(() => {
    loadPolicies();
    loadLeaveInbox();
    loadEmployees();
  }, []);

  function handleFileUpload(e) {
    const file = e.target.files?.[0];
    if (!file) return;
    if (!title) {
      setTitle(file.name.replace(/\.(txt|md)$/i, "").replace(/[_-]+/g, " "));
    }
    const reader = new FileReader();
    reader.onload = () => setContent(String(reader.result || ""));
    reader.readAsText(file);
  }

  async function handleSavePolicy(e) {
    e.preventDefault();
    setError("");
    setNotice("");
    setSavingPolicy(true);
    try {
      if (editingId) {
        await apiFetch(`/hr/policies/${editingId}`, {
          method: "PUT",
          body: JSON.stringify({ title, content }),
        });
        setNotice("Policy updated and re-embedded.");
      } else {
        await apiFetch("/hr/policies", {
          method: "POST",
          body: JSON.stringify({ title, content }),
        });
        setNotice("Policy uploaded and embedded into vector store.");
      }
      setEditingId(null);
      setTitle("");
      setContent("");
      loadPolicies();
    } catch (err) {
      setError(err.message);
    } finally {
      setSavingPolicy(false);
    }
  }

  function startEditPolicy(doc) {
    setEditingId(doc.id);
    setTitle(doc.title);
    setContent(doc.content);
    setError("");
    setNotice("");
  }

  async function handleDeletePolicy(id) {
    if (!window.confirm("Delete this policy document and all its vectors?")) return;
    setError("");
    setNotice("");
    try {
      await apiFetch(`/hr/policies/${id}`, { method: "DELETE" });
      if (editingId === id) {
        setEditingId(null);
        setTitle("");
        setContent("");
      }
      setNotice("Policy and its vectors removed immediately.");
      loadPolicies();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleReviewLeave(requestId, status) {
    setError("");
    setNotice("");
    try {
      await apiFetch(`/hr/leave-requests/${requestId}`, {
        method: "PATCH",
        body: JSON.stringify({ status }),
      });
      setNotice(`Leave request ${status}.`);
      loadLeaveInbox();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleSelectEmployee(empId) {
    setSelectedEmpId(empId);
    setSelectedSessionId("");
    setTranscript([]);
    setEmpSessions([]);
    if (!empId) return;
    try {
      setEmpSessions(await apiFetch(`/hr/employees/${empId}/sessions`));
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleSelectSession(sessionId) {
    setSelectedSessionId(sessionId);
    try {
      setTranscript(await apiFetch(`/hr/sessions/${sessionId}/messages`));
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div>
      <div className="tabs">
        <button
          className={`tab ${tab === "policies" ? "active" : ""}`}
          onClick={() => {
            setTab("policies");
            loadPolicies();
          }}
        >
          Policy Documents
        </button>
        <button
          className={`tab ${tab === "inbox" ? "active" : ""}`}
          onClick={() => {
            setTab("inbox");
            loadLeaveInbox();
          }}
        >
          Leave Request Inbox ({leaveRequests.filter((r) => r.status === "pending").length})
        </button>
        <button
          className={`tab ${tab === "sessions" ? "active" : ""}`}
          onClick={() => {
            setTab("sessions");
            loadEmployees();
          }}
        >
          Employee Session Browser
        </button>
      </div>

      {error && <div className="alert error">{error}</div>}
      {notice && <div className="alert success">{notice}</div>}

      {tab === "policies" && (
        <div>
          <div className="card">
            <h3 style={{ marginBottom: 12 }}>
              {editingId ? "Edit Policy Document" : "Upload New Policy Document"}
            </h3>
            <form onSubmit={handleSavePolicy}>
              <div className="grid-2">
                <div className="form-row">
                  <label>Document Title</label>
                  <input
                    value={title}
                    onChange={(e) => setTitle(e.target.value)}
                    placeholder="e.g. Company Leave Policy"
                    required
                  />
                </div>
                <div className="form-row">
                  <label>Load from .txt or .md file (optional)</label>
                  <input
                    type="file"
                    accept=".txt,.md"
                    onChange={handleFileUpload}
                  />
                </div>
              </div>
              <div className="form-row">
                <label>Policy Content</label>
                <textarea
                  rows={8}
                  value={content}
                  onChange={(e) => setContent(e.target.value)}
                  placeholder="Paste or upload policy text here..."
                  required
                />
              </div>
              <div style={{ display: "flex", gap: 8 }}>
                <button type="submit" disabled={savingPolicy}>
                  {savingPolicy
                    ? "Embedding & Saving..."
                    : editingId
                    ? "Update Policy"
                    : "Upload Policy"}
                </button>
                {editingId && (
                  <button
                    type="button"
                    className="secondary"
                    onClick={() => {
                      setEditingId(null);
                      setTitle("");
                      setContent("");
                    }}
                  >
                    Cancel Edit
                  </button>
                )}
              </div>
            </form>
          </div>

          <div className="card">
            <h3 style={{ marginBottom: 12 }}>Active Policies ({policies.length})</h3>
            {policies.length === 0 ? (
              <p className="muted">No policy documents uploaded yet.</p>
            ) : (
              <table>
                <thead>
                  <tr>
                    <th>Title</th>
                    <th>Updated</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {policies.map((p) => (
                    <tr key={p.id}>
                      <td>
                        <strong>{p.title}</strong>
                        <div className="muted" style={{ marginTop: 4 }}>
                          {p.content.slice(0, 140)}
                          {p.content.length > 140 ? "..." : ""}
                        </div>
                      </td>
                      <td>{new Date(p.updated_at).toLocaleString()}</td>
                      <td style={{ whiteSpace: "nowrap" }}>
                        <button
                          className="secondary"
                          style={{ marginRight: 8 }}
                          onClick={() => startEditPolicy(p)}
                        >
                          Edit
                        </button>
                        <button
                          className="danger"
                          onClick={() => handleDeletePolicy(p.id)}
                        >
                          Delete
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </div>
      )}

      {tab === "inbox" && (
        <div className="card">
          <h3 style={{ marginBottom: 12 }}>Submitted Leave Requests</h3>
          {leaveRequests.length === 0 ? (
            <p className="muted">No leave requests submitted yet.</p>
          ) : (
            <table>
              <thead>
                <tr>
                  <th>Employee</th>
                  <th>Type</th>
                  <th>Dates</th>
                  <th>Reason</th>
                  <th>Status</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {leaveRequests.map((r) => (
                  <tr key={r.id}>
                    <td>
                      <strong>{r.employee_name}</strong>
                      <div className="muted">{r.employee_email}</div>
                    </td>
                    <td style={{ textTransform: "capitalize" }}>{r.leave_type}</td>
                    <td>
                      {r.start_date} → {r.end_date}
                    </td>
                    <td>{r.reason || "—"}</td>
                    <td>
                      <span className={`pill ${r.status}`}>{r.status}</span>
                    </td>
                    <td style={{ whiteSpace: "nowrap" }}>
                      {r.status === "pending" ? (
                        <>
                          <button
                            className="success"
                            style={{ marginRight: 6 }}
                            onClick={() => handleReviewLeave(r.id, "approved")}
                          >
                            Approve
                          </button>
                          <button
                            className="danger"
                            onClick={() => handleReviewLeave(r.id, "rejected")}
                          >
                            Reject
                          </button>
                        </>
                      ) : (
                        <span className="muted">Reviewed</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}

      {tab === "sessions" && (
        <div className="card">
          <h3 style={{ marginBottom: 12 }}>Employee Session Browser</h3>
          <div className="form-row" style={{ maxWidth: 360 }}>
            <label>1. Select Employee</label>
            <select
              value={selectedEmpId}
              onChange={(e) => handleSelectEmployee(e.target.value)}
            >
              <option value="">-- Choose an employee --</option>
              {employees.map((e) => (
                <option key={e.id} value={e.id}>
                  {e.full_name} ({e.email})
                </option>
              ))}
            </select>
          </div>

          {selectedEmpId && (
            <div className="chat-layout" style={{ marginTop: 12 }}>
              <aside className="sidebar">
                <div className="muted">2. Sessions ({empSessions.length})</div>
                {empSessions.length === 0 && (
                  <div className="muted">No chat sessions yet.</div>
                )}
                {empSessions.map((s) => (
                  <button
                    key={s.id}
                    className={`session-item ${
                      selectedSessionId === s.id ? "active" : ""
                    }`}
                    onClick={() => handleSelectSession(s.id)}
                  >
                    <div>{s.title}</div>
                    <div className="muted" style={{ fontSize: 11 }}>
                      {new Date(s.updated_at).toLocaleString()}
                    </div>
                  </button>
                ))}
              </aside>

              <section className="chat-box">
                <div className="messages">
                  {!selectedSessionId && (
                    <div className="muted">
                      Select a session to inspect its transcript, cited sources,
                      and tool calls.
                    </div>
                  )}
                  {transcript.map((m) => (
                    <div key={m.id} className={`msg ${m.role}`}>
                      <div style={{ fontSize: 11, opacity: 0.75, marginBottom: 4 }}>
                        {m.role.toUpperCase()} •{" "}
                        {new Date(m.created_at).toLocaleString()}
                      </div>
                      <div>{m.content}</div>
                      {m.cited_sources && m.cited_sources.length > 0 && (
                        <div style={{ marginTop: 8 }}>
                          {m.cited_sources.map((src, i) => (
                            <span key={i} className="pill source">
                              Cite: {src.document_title}
                              {src.section_title ? ` — ${src.section_title}` : ""} (
                              {src.score})
                            </span>
                          ))}
                        </div>
                      )}
                      {m.tool_calls && m.tool_calls.length > 0 && (
                        <div style={{ marginTop: 6 }}>
                          {m.tool_calls.map((tc, i) => (
                            <div key={i} className="pill tool">
                              Tool: {tc.tool} ({tc.status})
                              {tc.model ? ` [${tc.model}]` : ""}
                              {tc.args && Object.keys(tc.args).length > 0
                                ? ` ${JSON.stringify(tc.args)}`
                                : ""}
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </section>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
