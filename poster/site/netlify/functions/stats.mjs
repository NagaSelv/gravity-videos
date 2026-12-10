// GET /api/stats → per-video numbers (cached 30 min; ?refresh=1 forces a fresh fetch).
// GET /api/stats/history → the daily snapshots, for the growth chart.
import { json, requireOwnerOrKey } from "../lib/session.mjs";
import { buildStats, cache, saveSnapshot, historyStore } from "../lib/stats-core.mjs";

const CACHE_MS = 30 * 60 * 1000;

async function history() {
  const store = historyStore();
  const { blobs } = await store.list();
  const days = (await Promise.all(blobs.map((b) => store.get(b.key, { type: "json" })))).filter(Boolean);
  days.sort((a, b) => a.day.localeCompare(b.day));
  return json({ days });
}

export default async (req) => {
  const denied = requireOwnerOrKey(req); // the daily stats report (nst-stats Action) uses the API key
  if (denied) return denied;
  const url = new URL(req.url);
  if (url.pathname === "/api/stats/history") return history();
  const refresh = url.searchParams.get("refresh") === "1";
  const c = cache();
  if (!refresh) {
    const hit = await c.get("latest", { type: "json" });
    if (hit && Date.now() - new Date(hit.fetchedAt).getTime() < CACHE_MS) {
      await saveSnapshot(hit).catch(() => {}); // keeps today's point current
      return json({ ...hit, cached: true });
    }
  }
  try {
    const data = await buildStats();
    await c.setJSON("latest", data);
    await saveSnapshot(data).catch(() => {});
    return json({ ...data, cached: false });
  } catch (e) {
    const stale = await c.get("latest", { type: "json" });
    if (stale) return json({ ...stale, cached: true, error: e.message });
    return json({ error: e.message }, 502);
  }
};

export const config = { path: ["/api/stats", "/api/stats/history"] };
