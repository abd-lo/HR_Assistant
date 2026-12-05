import React, { useEffect, useState } from "react";
import { apiFetch } from "../api.js";

export default function AdminPage() {
  const [tab, setTab] = useState("users");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  // Users
  const [users, setUsers] = useState([]);
  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState("employee");
  const [creating, setCreating] = useState(false);

  // Usage
  const [usage, setUsage] = useState({ total_tokens: 0, users: [] });

  // Audit logs
  const [logs, setLogs] = useState([]);

  async function loadUsers() {
    try {
      setUsers(await apiFetch("/admin/users"));
    } catch (err) {
      setError(err.message);
    }
  }

  async function loadUsage() {
    try {
      setUsage(await apiFetch("/admin/usage"));
    } catch (err) {
      setError(err.message);
    }
  }

  async function loadLogs() {
    try {
      setLogs(await apiFetch("/admin/audit-logs?limit=150"));
    } catch (err) {
      setError(err.message);
    }
  }

  useEffect(() => {
    loadUsers();
    loadUsage();
    loadLogs();
  }, []);

  async function handleAddUser(e) {
    e.preventDefault();
    setError("");
    setNotice("");
    setCreating(true);
    try {
      await apiFetch("/admin/users", {
        method: "POST",
        body: JSON.stringify({
          email,
          full_name: fullName,
          password,
          role,
        }),
      });
      setEmail("");
      setFullName("");
      setPassword("");
      setNotice("Account created.");
      loadUsers();
    } catch (err) {
      setError(err.message);
    } finally {
      setCreating(false);
    }
  }

  async function handleRemoveUser(id, userEmail) {
    if (!window.confirm(`Remove user ${userEmail}? Their session will be invalidated immediately.`)) {
      return;
    }
    setError("");
    setNotice("");
    try {
      await apiFetch(`/admin/users/${id}`, { method: "DELETE" });
      setNotice(`Removed ${userEmail}.`);
      loadUsers();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div>
      <div className="tabs">
        <button
          className={`tab ${tab === "users" ? "active" : ""}`}
          onClick={() => {
            setTab("users");
            loadUsers();
          }}
        >
          User Accounts
        </button>
        <button
          className={`tab ${tab === "usage" ? "active" : ""}`}
          onClick={() => {
            setTab("usage");
            loadUsage();
          }}
        >
          AI Usage Dashboard
        </button>
        <button
          className={`tab ${tab === "audit" ? "active" : ""}`}
          onClick={() => {
            setTab("audit");
            loadLogs();
          }}
        >
          Audit Log
        </button>
      </div>

      {error && <div className="alert error">{error}</div>}
      {notice && <div className="alert success">{notice}</div>}

      {tab === "users" && (
        <div>
          <div className="card">
            <h3 style={{ marginBottom: 12 }}>Add HR or Employee Account</h3>
            <form onSubmit={handleAddUser}>
              <div className="grid-2">
                <div className="form-row">
                  <label>Full Name</label>
                  <input
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="Jane Doe"
                    required
                  />
                </div>
                <div className="form-row">
                  <label>Email</label>
                  <input
                    type="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="jane@company.com"
                    required
                  />
                </div>
              </div>
              <div className="grid-2">
                <div className="form-row">
                  <label>Temporary Password</label>
                  <input
                    type="password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    required
                  />
                </div>
                <div className="form-row">
                  <label>Role</label>
                  <select value={role} onChange={(e) => setRole(e.target.value)}>
                    <option value="employee">Employee</option>
                    <option value="hr">HR</option>
                  </select>
                </div>
              </div>
              <button type="submit" disabled={creating}>
                {creating ? "Creating..." : "Create Account"}
              </button>
            </form>
          </div>

          <div className="card">
            <h3 style={{ marginBottom: 12 }}>Active Users ({users.length})</h3>
            <table>
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Email</th>
                  <th>Role</th>
                  <th>Created</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {users.map((u) => (
                  <tr key={u.id}>
                    <td>{u.full_name}</td>
                    <td>{u.email}</td>
                    <td>
                      <span className="pill">{u.role}</span>
                    </td>
                    <td>{new Date(u.created_at).toLocaleString()}</td>
                    <td>
                      {u.role !== "admin" ? (
                        <button
                          className="danger"
                          onClick={() => handleRemoveUser(u.id, u.email)}
                        >
                          Remove
                        </button>
                      ) : (
                        <span className="muted">Protected</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === "usage" && (
        <div>
          <div className="card">
            <div className="muted">Total AI Tokens Consumed</div>
            <div style={{ fontSize: 32, fontWeight: 700, marginTop: 4 }}>
              {usage.total_tokens.toLocaleString()} tokens
            </div>
          </div>

          <div className="card">
            <h3 style={{ marginBottom: 12 }}>Per-User Token Breakdown</h3>
            {usage.users.length === 0 ? (
              <p className="muted">No AI usage recorded yet.</p>
            ) : (
              <table>
                <thead>
                  <tr>
                    <th>User</th>
                    <th>Role</th>
                    <th>Status</th>
                    <th>Calls</th>
                    <th>Input</th>
                    <th>Output</th>
                    <th>Total Tokens</th>
                    <th>Share</th>
                  </tr>
                </thead>
                <tbody>
                  {usage.users.map((u) => {
                    const pct =
                      usage.total_tokens > 0
                        ? (u.total_tokens / usage.total_tokens) * 100
                        : 0;
                    return (
                      <tr key={u.user_id}>
                        <td>
                          <strong>{u.full_name}</strong>
                          <div className="muted">{u.email}</div>
                        </td>
                        <td>
                          <span className="pill">{u.role}</span>
                        </td>
                        <td>
                          <span
                            className={`pill ${u.is_active ? "approved" : "rejected"}`}
                          >
                            {u.is_active ? "active" : "removed"}
                          </span>
                        </td>
                        <td>{u.call_count}</td>
                        <td>{u.input_tokens.toLocaleString()}</td>
                        <td>{u.output_tokens.toLocaleString()}</td>
                        <td>
                          <strong>{u.total_tokens.toLocaleString()}</strong>
                        </td>
                        <td>
                          <div
                            style={{
                              display: "flex",
                              alignItems: "center",
                              gap: 8,
                            }}
                          >
                            <div className="usage-bar-bg">
                              <div
                                className="usage-bar-fill"
                                style={{ width: `${Math.round(pct)}%` }}
                              />
                            </div>
                            <span className="muted" style={{ whiteSpace: "nowrap" }}>
                              {pct.toFixed(1)}%
                            </span>
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            )}
          </div>
        </div>
      )}

      {tab === "audit" && (
        <div className="card">
          <h3 style={{ marginBottom: 12 }}>Audit Log ({logs.length})</h3>
          {logs.length === 0 ? (
            <p className="muted">No audit events recorded yet.</p>
          ) : (
            <table>
              <thead>
                <tr>
                  <th>Time</th>
                  <th>Actor</th>
                  <th>Action</th>
                  <th>Resource</th>
                  <th>Details</th>
                </tr>
              </thead>
              <tbody>
                {logs.map((l) => (
                  <tr key={l.id}>
                    <td style={{ whiteSpace: "nowrap" }}>
                      {new Date(l.created_at).toLocaleString()}
                    </td>
                    <td>{l.actor_email}</td>
                    <td>
                      <span className="pill">{l.action}</span>
                    </td>
                    <td>
                      {l.resource_id ? (
                        <details>
                          <summary style={{ cursor: "pointer" }}>
                            {l.resource_type || "resource"} ({l.resource_id.slice(0, 8)}…)
                          </summary>
                          <div
                            style={{
                              fontSize: 12,
                              fontFamily: "monospace",
                              marginTop: 4,
                              wordBreak: "break-all",
                            }}
                          >
                            {l.resource_id}
                          </div>
                        </details>
                      ) : (
                        l.resource_type || "—"
                      )}
                    </td>
                    <td style={{ fontSize: 12, fontFamily: "monospace" }}>
                      {l.details ? JSON.stringify(l.details) : "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}
    </div>
  );
}
