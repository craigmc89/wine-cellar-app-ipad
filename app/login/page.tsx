"use client";

import { useState } from "react";
import { useSearchParams } from "next/navigation";
import { Suspense } from "react";

/** Password gate for the wine cellar. One shared password (WINE_APP_PASSWORD);
 *  no accounts. On success the server sets the auth cookie and the app opens. */
function LoginForm() {
  const params = useSearchParams();
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const rawNext = params.get("next") || "/";
  // Only same-site paths: an unchecked next is an open redirect
  // (and javascript: URLs must never be navigated to).
  const next = /^\/(?!\/)[^\\:]*$/.test(rawNext) ? rawNext : "/";
  const setup = params.get("setup");

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    let r: Response;
    try {
      r = await fetch("/api/auth", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ password }),
      });
    } catch {
      setBusy(false);
      setError("Couldn't reach the server — check your connection and try again.");
      return;
    }
    setBusy(false);
    if (r.ok) {
      window.location.href = next;
    } else if (r.status === 429) {
      setError("Too many attempts — wait a few minutes and try again.");
    } else if (r.status === 429) {
      setError("Too many attempts — wait a few minutes and try again.");
    } else if (r.status === 503) {
      setError("The app is not set up yet — the password has not been set on the server.");
    } else {
      setError("Wrong password — try again.");
    }
  }

  return (
    <main
      style={{
        minHeight: "100vh",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        background: "#F7F4EE",
        color: "#1F1B18",
        fontFamily: "'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Arial, sans-serif",
        padding: 20,
      }}
    >
      <link rel="icon" type="image/svg+xml" href="/favicon.svg" />
      <link rel="apple-touch-icon" href="/apple-touch-icon.png" />
      <form
        onSubmit={submit}
        style={{
          width: "100%",
          maxWidth: 360,
          background: "#FFFDF9",
          border: "1px solid #E2DBD0",
          borderRadius: 12,
          padding: 28,
          boxSizing: "border-box",
        }}
      >
        <img src="/apple-touch-icon.png" alt="" width={72} height={72} style={{ display: "block", margin: "0 auto", borderRadius: 16 }} />
        <h1 style={{ textAlign: "center", margin: "8px 0 4px", fontSize: 26, fontFamily: "'Fraunces', Georgia, 'Times New Roman', serif" }}>
          Wine Cellar
        </h1>
        <p style={{ textAlign: "center", color: "#665E57", margin: "0 0 20px" }}>
          Enter the cellar password to open your wines.
        </p>
        <p style={{ textAlign: "center", color: "#6E2133", fontSize: 13, margin: "-12px 0 20px" }}>
          iPad app — the same cellar as your phone.
        </p>
        {setup && (
          <p style={{ color: "#6E2133", fontSize: 14 }}>
            The server has no password set yet. Add WINE_APP_PASSWORD in the
            Vercel dashboard, redeploy, and come back here.
          </p>
        )}
        <label htmlFor="cellar-password" style={{ display: "block", fontSize: 14, marginBottom: 6 }}>Password</label>
        <input
          id="cellar-password"
          type="password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          autoComplete="current-password"
          style={{
            width: "100%",
            boxSizing: "border-box",
            padding: "12px 14px",
            fontSize: 16,
            borderRadius: 10,
            border: "1px solid #E2DBD0",
            background: "#EFEAE0",
            color: "#1F1B18",
            marginBottom: 12,
          }}
        />
        {error && <p role="alert" style={{ color: "#A33B2E", margin: "0 0 12px" }}>{error}</p>}
        <button
          type="submit"
          disabled={busy || !password}
          style={{
            width: "100%",
            padding: "12px",
            fontSize: 16,
            borderRadius: 12,
            border: "none",
            background: "#6E2133",
            color: "#FFFDF9",
            fontWeight: 700,
            cursor: busy || !password ? "default" : "pointer",
            opacity: busy || !password ? 0.6 : 1,
          }}
        >
          {busy ? "Opening…" : "Open the cellar"}
        </button>
      </form>
    </main>
  );
}

export default function LoginPage() {
  return (
    <Suspense
      fallback={
        <main
          style={{
            minHeight: "100vh",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            background: "#F7F4EE",
            color: "#1F1B18",
            fontFamily: "'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Arial, sans-serif",
            padding: 20,
          }}
        >
          <p>Wine Cellar — loading…</p>
        </main>
      }
    >
      <LoginForm />
    </Suspense>
  );
}
