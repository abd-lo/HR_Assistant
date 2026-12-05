import React, { useEffect, useState } from "react";
import { apiFetch, getToken, setToken } from "./api.js";
import LoginPage from "./pages/LoginPage.jsx";
import EmployeePage from "./pages/EmployeePage.jsx";
import HrPage from "./pages/HrPage.jsx";
import AdminPage from "./pages/AdminPage.jsx";

export default function App() {
  const [user, setUser] = useState(null);
  const [checking, setChecking] = useState(true);

  useEffect(() => {
    const token = getToken();
    if (!token) {
      setChecking(false);
      return;
    }
    apiFetch("/auth/me")
      .then((u) => setUser(u))
      .catch(() => setToken(null))
      .finally(() => setChecking(false));
  }, []);

  function handleLogout() {
    setToken(null);
    setUser(null);
  }

  if (checking) {
    return <div className="container muted">Loading...</div>;
  }

  if (!user) {
    return <LoginPage onLogin={(u) => setUser(u)} />;
  }

  return (
    <div>
      <header className="topbar">
        <h1>HR Policy Assistant</h1>
        <div className="topbar-right">
          <span>
            {user.full_name} ({user.email})
          </span>
          <span className="role-badge">{user.role}</span>
          <button className="secondary" onClick={handleLogout}>
            Logout
          </button>
        </div>
      </header>

      <main className="container">
        {user.role === "employee" && <EmployeePage user={user} />}
        {user.role === "hr" && <HrPage user={user} />}
        {user.role === "admin" && <AdminPage user={user} />}
      </main>
    </div>
  );
}
