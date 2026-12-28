// Deeper per-video numbers for one brand, read by the nightly scorecard in nst-stats:
//   YouTube Analytics: engaged views, shares, subscribers gained, watch time, traffic sources, retention curve
//   YouTube Reporting: thumbnail impressions and click-through rate (daily rows, about 2 days late)
//   Instagram: skip rate
// Every source fails on its own; its message goes into `errors`.
import { channelsStore, accessTokenFor } from "./google.mjs";
import { igStore, FB_GRAPH } from "./instagram.mjs";

const REACH_TYPE = "channel_reach_basic_a1";
const REPORTING = "https://youtubereporting.googleapis.com/v1";
const MAX_VIDEOS = 60; // newest first; the retention curve costs one request per video

async function all(items, size, fn) {
  const out = [];
  for (let i = 0; i < items.length; i += size) out.push(...(await Promise.all(items.slice(i, i + size).map(fn))));
  return out;
}

async function getJson(url, token, init = {}) {
  const res = await fetch(url, { ...init, headers: { authorization: `Bearer ${token}`, ...(init.headers || {}) } });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data?.error?.message || `HTTP ${res.status}`);
  return data;
}

const report = (token, params) =>
  getJson(
    `https://youtubeanalytics.googleapis.com/v2/reports?${new URLSearchParams({
      ids: "channel==MINE",
      startDate: "2026-01-01",
      endDate: new Date().toISOString().slice(0, 10),
      ...params,
    })}`,
    token
  );

// Share of viewers still watching at a given second, from the 100-point retention curve.
export function watchingAt(curve, seconds, durationSec) {
  if (!curve?.length || !durationSec || seconds > durationSec) return null;
  const x = seconds / durationSec;
  return curve.reduce((a, b) => (Math.abs(b[0] - x) < Math.abs(a[0] - x) ? b : a))[1];
}

async function analytics(token, videos, errors) {
  const out = Object.fromEntries(videos.map((v) => [v.id, {}]));
  const ids = videos.map((v) => v.id);
  if (!ids.length) return out;
  const names = ["views", "engagedViews", "shares", "subscribersGained", "estimatedMinutesWatched", "averageViewDuration", "averageViewPercentage"];
  try {
    const rep = await report(token, { metrics: names.join(","), dimensions: "video", filters: `video==${ids.join(",")}`, maxResults: "200" });
    for (const [id, ...vals] of rep.rows || []) if (out[id]) names.forEach((n, i) => (out[id][n] = vals[i]));
  } catch (e) {
    errors.push(`YouTube Analytics: ${e.message}`);
    return out;
  }
  const seen = videos.filter((v) => out[v.id].views > 0);
  let curveError = null;
  let sourceError = null;
  await all(seen, 6, async (v) => {
    const filters = `video==${v.id}`;
    const [curve, sources] = await Promise.all([
      report(token, { metrics: "audienceWatchRatio", dimensions: "elapsedVideoTimeRatio", filters }).catch((e) => void (curveError ??= e.message)),
      report(token, { metrics: "views,engagedViews", dimensions: "insightTrafficSourceType", filters }).catch((e) => void (sourceError ??= e.message)),
    ]);
    if (curve?.rows?.length) {
      out[v.id].retention = curve.rows;
      out[v.id].at3s = watchingAt(curve.rows, 3, v.durationSec);
      out[v.id].at30s = watchingAt(curve.rows, 30, v.durationSec);
    }
    if (sources?.rows?.length) {
      out[v.id].sources = Object.fromEntries(sources.rows.map(([name, views]) => [name, views]));
      // Studio's "Stayed to watch" isn't in the API; engaged views / views from the Shorts feed is the same idea.
      const feed = sources.rows.find(([name]) => name === "SHORTS");
      if (feed?.[1] > 0) out[v.id].feed = { views: feed[1], engaged: feed[2] };
    }
  });
  if (curveError) errors.push(`YouTube retention: ${curveError}`);
  if (sourceError) errors.push(`YouTube traffic sources: ${sourceError}`);
  return out;
}

export function parseCsv(text) {
  const [head, ...lines] = text.trim().split(/\r?\n/);
  const cols = head.split(",");
  return lines.filter(Boolean).map((l) => Object.fromEntries(l.split(",").map((v, i) => [cols[i], v])));
}

// Creates the reach job the first time (Google then also delivers the 30 days before it).
async function reach(token, ids, errors) {
  try {
    const { jobs = [] } = await getJson(`${REPORTING}/jobs`, token);
    let job = jobs.find((j) => j.reportTypeId === REACH_TYPE);
    let created = false;
    if (!job) {
      job = await getJson(`${REPORTING}/jobs`, token, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ reportTypeId: REACH_TYPE, name: "Thumbnail reach" }),
      });
      created = true;
    }
    const reports = [];
    let page = "";
    do {
      const r = await getJson(`${REPORTING}/jobs/${job.id}/reports?pageSize=100${page && `&pageToken=${encodeURIComponent(page)}`}`, token);
      reports.push(...(r.reports || []));
      page = r.nextPageToken || "";
    } while (page);
    // A corrected report replaces the earlier one for the same day.
    const newest = new Map();
    for (const r of reports) if (!(newest.get(r.startTime)?.createTime > r.createTime)) newest.set(r.startTime, r);
    const want = new Set(ids);
    const rows = (
      await all([...newest.values()], 8, async (r) => {
        const res = await fetch(r.downloadUrl, { headers: { authorization: `Bearer ${token}` } });
        if (!res.ok) throw new Error(`report download ${res.status}`);
        return parseCsv(await res.text())
          .filter((x) => want.has(x.video_id))
          .map((x) => ({ date: x.date, id: x.video_id, impressions: +x.video_thumbnail_impressions || 0, ctrRaw: +x.video_thumbnail_impressions_ctr || 0 }));
      })
    ).flat();
    return { jobId: job.id, jobCreated: job.createTime || null, createdNow: created, reports: newest.size, rows };
  } catch (e) {
    errors.push(`YouTube click-through rate: ${e.message}`);
    return null;
  }
}

async function instagramSkip(items, errors) {
  const out = {};
  if (!items.length) return out;
  const store = igStore();
  const { blobs } = await store.list();
  const accounts = (await Promise.all(blobs.map((b) => store.get(b.key, { type: "json" })))).filter(Boolean);
  let error = null;
  await all(items, 8, async ({ id, account }) => {
    const token = accounts.find((a) => a.username.toLowerCase() === (account || "").toLowerCase().replace(/^@/, ""))?.accessToken;
    if (!token) return;
    const r = await fetch(`${FB_GRAPH}/${id}/insights?${new URLSearchParams({ metric: "reels_skip_rate", access_token: token })}`)
      .then((x) => x.json())
      .catch((e) => ({ error: e }));
    if (r.error) error ??= r.error.message;
    const v = r.data?.[0]?.values?.[0]?.value ?? r.data?.[0]?.total_value?.value;
    if (v != null) out[id] = { skipRate: v };
  });
  if (error) errors.push(`Instagram skip rate: ${error}`);
  return out;
}

/** rows: the poster's stats rows; brand: the YouTube channel title. */
export async function buildInsights(rows, brand) {
  const errors = [];
  const same = (s) => (s || "").toLowerCase().replace(/[^a-z0-9]/g, "") === brand.toLowerCase().replace(/[^a-z0-9]/g, "");
  const videos = rows
    .filter((r) => r.youtube && same(r.youtube.channel) && r.youtube.state === "public")
    .map((r) => ({ id: r.youtube.id, durationSec: r.youtube.durationSec }))
    .slice(0, MAX_VIDEOS);
  const reels = rows
    .filter((r) => r.instagram && same(r.instagram.account) && r.instagram.state === "public")
    .map((r) => ({ id: r.instagram.id, account: r.instagram.account }))
    .slice(0, MAX_VIDEOS);

  const store = channelsStore();
  const { blobs } = await store.list();
  const channels = (await Promise.all(blobs.map((b) => store.get(b.key, { type: "json" })))).filter(Boolean);
  const ch = channels.find((c) => same(c.title) || same(c.handle));
  let youtube = {};
  let reachData = null;
  if (!ch) errors.push(`${brand} isn't connected to the poster on YouTube.`);
  else {
    try {
      const token = await accessTokenFor(ch.id);
      [youtube, reachData] = await Promise.all([analytics(token, videos, errors), reach(token, videos.map((v) => v.id), errors)]);
    } catch (e) {
      errors.push(`YouTube sign-in: ${e.message}`);
    }
  }
  const instagram = await instagramSkip(reels, errors).catch((e) => (errors.push(`Instagram: ${e.message}`), {}));
  return { fetchedAt: new Date().toISOString(), brand, youtube, reach: reachData, instagram, errors };
}
