"use client";

import { useEffect, useState } from "react";

async function request(path, options) {
  const response = await fetch("/api" + path, options);
  const body = await response.json();
  if (!response.ok) throw new Error(body.error?.detail || "Yêu cầu thất bại.");
  return body;
}

export default function Account() {
  const [session, setSession] = useState(null);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(true);
  useEffect(() => setBusy(false), []);

  async function submit(event) {
    event.preventDefault();
    const form = event.currentTarget;
    const register = event.nativeEvent.submitter?.value === "register";
    const options = {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify(Object.fromEntries(new FormData(form))),
    };
    setBusy(true);
    setMessage("");
    try {
      if (register) {
        await request("/register", options);
        setMessage("Đã tạo tài khoản. Bạn có thể đăng nhập.");
      } else {
        const tokens = await request("/login", options);
        const headers = { Authorization: "Bearer " + tokens.access_token };
        const user = await request("/users/me", { headers });
        setSession({ user, headers });
        form.reset();
      }
    } catch (error) {
      setMessage(error.message);
    } finally {
      setBusy(false);
    }
  }

  async function logout() {
    setBusy(true);
    try {
      await request("/logout", { method: "POST", headers: session.headers });
      setSession(null);
      setMessage("Bạn đã đăng xuất.");
    } catch (error) {
      setMessage(error.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <main>
      <h1>{session ? "Hồ sơ của bạn" : "Tài khoản"}</h1>
      {session ? <section>
        <p>{session.user.email}</p>
        <p>Vai trò: {session.user.role}</p>
        <button disabled={busy} onClick={logout}>Đăng xuất</button>
      </section> : <form method="post" onSubmit={submit}>
        <label>Email<input name="email" type="email" autoComplete="username" required /></label>
        <label>Mật khẩu<input name="password" type="password" autoComplete="current-password" required minLength={8} /></label>
        <div><button disabled={busy} value="login">Đăng nhập</button>
        <button disabled={busy} className="secondary" value="register">Tạo tài khoản</button></div>
      </form>}
      <p role="status">{message}</p>
    </main>
  );
}
