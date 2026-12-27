// GET /api/insights?brand=Linguist%20Explains → deeper per-video numbers for the nightly scorecard.
import { json, isAuthed, hasApiKey, hasStatsKey } from "../lib/session.mjs";
import { cache, buildStats } from "../lib/stats-core.mjs";
import { buildInsights } from "../lib/insights-core.mjs";

export default async (req) => {
  if (!(isAuthed(req) || hasApiKey(req) || hasStatsKey(req))) return json({ error: "unauthorised" }, 401);
  const brand = new URL(req.url).searchParams.get("brand") || "Linguist Explains";
  try {
    const stats = (await cache().get("latest", { type: "json" })) || (await buildStats());
    return json(await buildInsights(stats.rows, brand));
  } catch (e) {
    return json({ error: e.message }, 502);
  }
};

export const config = { path: "/api/insights" };
