// GET /api/comments?since=ISO → comments from other people on the poster's YouTube channels and Instagram posts
// since that time (default: the last 7 days), each marked replied or not. Used by the daily stats report.
import { json, isAuthed, hasApiKey, hasStatsKey } from "../lib/session.mjs";
import { buildComments } from "../lib/comments-core.mjs";

export default async (req) => {
  if (!(isAuthed(req) || hasApiKey(req) || hasStatsKey(req))) return json({ error: "unauthorised" }, 401);
  const url = new URL(req.url);
  const raw = url.searchParams.get("since");
  const since = raw && !Number.isNaN(Date.parse(raw)) ? new Date(raw).toISOString() : new Date(Date.now() - 7 * 864e5).toISOString();
  try {
    return json(await buildComments(since));
  } catch (e) {
    return json({ error: e.message }, 502);
  }
};

export const config = { path: "/api/comments" };
