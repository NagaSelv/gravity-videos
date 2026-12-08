// Scheduled daily: refreshes the numbers and saves the day's snapshot for the growth chart,
// so history builds up even on days nobody opens the Stats page.
import { buildStats, cache, saveSnapshot } from "../lib/stats-core.mjs";

export default async () => {
  const data = await buildStats();
  await cache().setJSON("latest", data);
  const day = await saveSnapshot(data);
  console.log(`stats snapshot saved for ${day}: ${data.rows.length} rows`);
};

// 23:30 Singapore time (15:30 UTC), so each day's point is its end-of-day total.
export const config = { schedule: "30 15 * * *" };
