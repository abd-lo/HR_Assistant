import React, { useState } from "react";
import { apiFetch, setToken } from "../api.js";

export default function LoginPage({ onLogin }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const data = await apiFetch("/auth/login", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });
      setToken(data.access_token);
      onLogin(data.user);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="login-wrap">
      <div className="card">
        <h2 style={{ marginBottom: 4 }}>HR Policy Assistant</h2>
        <p className="muted" style={{ marginBottom: 16 }}>
          Sign in with your company account
        </p>

        {error && <div className="alert error">{error}</div>}

        <form onSubmit={handleSubmit}>
          <div className="form-row">
            <label>Email</label>
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="alice@company.com"
              required
            />
          </div>
          <div className="form-row">
            <label>Password</label>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
          </div>
          <button type="submit" disabled={loading} style={{ width: "100%" }}>
            {loading ? "Signing in..." : "Sign In"}
          </button>
        </form>

        <div className="muted" style={{ marginTop: 16, fontSize: 12 }}>
          <strong>Seed accounts:</strong>
          <div>Admin: admin@company.com / admin123</div>
          <div>HR: hr@company.com / hr123</div>
          <div>Employee: alice@company.com / employee123</div>
          <div>Employee: bob@company.com / employee123</div>
        </div>
      </div>
    </div>
  );
}
