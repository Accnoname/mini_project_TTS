"use client";

import { useState } from "react";

export default function Home() {
  const [visits, setVisits] = useState(null);
  const [database, setDatabase] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function checkServices() {
    setBusy(true);
    setError("");
    try {
      const [visitResponse, databaseResponse] = await Promise.all([
        fetch("/api/visit", { cache: "no-store" }),
        fetch("/api/database", { cache: "no-store" }),
      ]);
      if (!visitResponse.ok || !databaseResponse.ok) {
        throw new Error("Chưa kết nối được dịch vụ. Bạn hãy thử lại.");
      }
      const [visitData, databaseData] = await Promise.all([
        visitResponse.json(), databaseResponse.json(),
      ]);
      setVisits(visitData.visits);
      setDatabase(databaseData.status);
    } catch (failure) {
      setError(failure.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <main>
      <h1>Thực hành Docker</h1>
      <p>Kiểm tra kết nối đến FastAPI, Redis và MySQL qua Nginx.</p>
      <button onClick={checkServices} disabled={busy}>
        {busy ? "Đang kiểm tra…" : "Kiểm tra kết nối"}
      </button>
      <div role="status" aria-live="polite">
        {error ? <p>{error}</p> : visits !== null && <dl>
          <div><dt>Lượt truy cập · Redis</dt><dd>{visits}</dd></div>
          <div><dt>MySQL</dt><dd>{database === "connected" ? "Đã kết nối" : database}</dd></div>
        </dl>}
      </div>
      <a href="/api/docs">Mở tài liệu API</a>
    </main>
  );
}
