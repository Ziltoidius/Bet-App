import React, { useEffect, useState } from "react";
import { Activity, LockKeyhole, ArrowRight } from "lucide-react";

const endpoint = "http://127.0.0.1:8000/api/simulator/";
let csrf = "";

export async function request(path, { body, signal } = {}) {
  const response = await fetch(endpoint + path, {
    method: body ? "POST" : "GET",
    credentials: "include",
    cache: "no-store",
    signal,
    headers: body
      ? { "Content-Type": "application/json", "X-CSRFToken": csrf }
      : {},
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!response.ok) {
    if (path !== "login" && [401, 403].includes(response.status))
      window.dispatchEvent(new Event("session-ended"));
    const data = await response.json().catch(() => ({}));
    if (response.status === 429)
      throw new Error("Too many sign-in attempts. Try again in a minute.");
    if (response.status === 403)
      throw new Error(
        "Your security token changed. Reload the page and sign in again.",
      );
    throw new Error(
      typeof data.detail === "string"
        ? data.detail
        : "The local API could not complete this request.",
    );
  }
  return response.json();
}

export function Session({ children }) {
  const [user, setUser] = useState(null);
  const [pending, busy] = useState(true);
  const [error, fail] = useState("");
  async function bootstrap() {
    busy(true);
    fail("");
    try {
      const data = await request("session");
      csrf = data.csrf;
      setUser(data.username ? data : null);
    } catch {
      csrf = "";
      fail(
        "Local API unavailable. Start the Django service on port 8000 and retry.",
      );
    } finally {
      busy(false);
    }
  }
  useEffect(() => {
    bootstrap();
    function end() {
      setUser(null);
      bootstrap();
    }
    window.addEventListener("session-ended", end);
    return () => window.removeEventListener("session-ended", end);
  }, []);
  useEffect(() => {
    if (!user) return;
    const timer = setTimeout(
      () => setUser(null),
      Math.max(0, user.expires * 1000 - Date.now()),
    );
    return () => clearTimeout(timer);
  }, [user]);
  async function login(e) {
    e.preventDefault();
    const body = Object.fromEntries(new FormData(e.currentTarget));
    busy(true);
    fail("");
    try {
      setUser(await request("login", { body }));
    } catch (e) {
      fail(e.message);
    } finally {
      busy(false);
    }
  }
  async function logout() {
    try {
      await request("logout", { body: {} });
      setUser(null);
      fail("");
    } catch {
      setUser(null);
      fail("Could not confirm sign-out. Reload to check the session.");
    }
  }
  if (user) return children(user.username, logout);
  return (
    <main className="signin">
      <form className="panel" onSubmit={login}>
        <div className="brand">
          <span className="logo">
            <Activity size={23} strokeWidth={3} />
          </span>
          Touchline
        </div>
        <h1>Match simulator</h1>
        <p>Sign in with your local Django staff account.</p>
        <label>
          Username
          <input
            name="username"
            autoComplete="username"
            maxLength={150}
            required
          />
        </label>
        <label>
          Password
          <input
            type="password"
            name="password"
            autoComplete="current-password"
            maxLength={1024}
            required
          />
        </label>
        {error && (
          <p className="warning" role="alert">
            {error}
          </p>
        )}
        {csrf || pending ? (
          <button className="primary" disabled={pending}>
            {pending ? "Connecting…" : "Sign in"}
            <ArrowRight size={17} />
          </button>
        ) : (
          <button className="primary" type="button" onClick={bootstrap}>
            Retry connection
          </button>
        )}
        <div className="safe">
          <LockKeyhole size={15} />
          Local access only
        </div>
      </form>
    </main>
  );
}
