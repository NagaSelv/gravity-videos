// Competitor discovery: finds channels posting daily-puzzle Shorts and profiles them.
// Runs in GitHub Actions (.github/workflows/competitors.yml). No dependencies: Node 20+.
// Reads public YouTube data with the Tired Linguist channel's token (youtube.readonly).
//
// Quota (shared with uploads, 10k units/day): each search = 100 units, everything else ~1 unit.
// Keep QUERIES short; the whole run costs roughly QUERIES.length * 100 + ~150.
//
// Env: POSTER_URL, POSTER_API_KEY. Writes competitors/discovery-<date>.json and .md.

import fs from "node:fs";

const { POSTER_URL, POSTER_API_KEY } = process.env;
const API = "https://www.googleapis.com/youtube/v3";
const TOKEN_CHANNEL = "@thetiredlinguist";
const OWN = ["@thetiredlinguist", "@gravitythewordgame", "@liminawordgame"];

const QUERIES = [
  "wordle today",
  "nyt connections today",
  "krillion",
  "geoguessr daily challenge",
  "nyt strands today",
  "daily puzzle game",
];

// Channels named in chat; guessed handles are fine (a miss just gets reported).
const NAMED = [
  "@ConnorCSolves", "@kennyhaller", "@Rangsk", "@puzzleguy", "@geomousee", "@dailysolver",
  "@FillTheGrid", "@XanderSolves", "@WhySuda", "@GamerSean",
];

const MAX_CHANNELS = 60; // profile at most this many (by search hits)
const SHORT_MAX_S = 180;
const DAY = 86400e3;

async function poster(p, init = {}) {
  const res = await fetch(`${POSTER_URL}${p}`, {
    ...init,
    headers: { authorization: `Bearer ${POSTER_API_KEY}`, "content-type": "application/json" },
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(`${p}: ${data.message || data.error || res.status}`);
  return data;
}

let token;
let units = 0;
async function yt(endpoint, params, cost = 1) {
  units += cost;
  const res = await fetch(`${API}/${endpoint}?${new URLSearchParams(params)}`, {
    headers: { authorization: `Bearer ${token}` },
  });
  const data = await res.json();
  if (!res.ok) throw new Error(`${endpoint}: ${data?.error?.message || res.status}`);
  return data;
}

const seconds = (iso) => {
  const m = /PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?/.exec(iso || "") || [];
  return (+m[1] || 0) * 3600 + (+m[2] || 0) * 60 + (+m[3] || 0);
};
const median = (a) => {
  if (!a.length) return null;
  const s = [...a].sort((x, y) => x - y);
  const h = s.length >> 1;
  return s.length % 2 ? s[h] : Math.round((s[h - 1] + s[h]) / 2);
};
const fmt = (n) => (n == null ? "–" : n >= 1e6 ? `${(n / 1e6).toFixed(1)}M` : n >= 1e3 ? `${(n / 1e3).toFixed(1)}K` : String(n));

async function main() {
  const { channels } = await poster("/api/channels");
  const mine = channels.find((c) => (c.handle || "").toLowerCase() === TOKEN_CHANNEL);
  if (!mine) throw new Error(`${TOKEN_CHANNEL} is not connected to the poster`);
  ({ accessToken: token } = await poster("/api/youtube/token", {
    method: "POST",
    body: JSON.stringify({ channelId: mine.id }),
  }));
  const ownIds = new Set(
    channels.filter((c) => OWN.includes((c.handle || "").toLowerCase())).map((c) => c.id)
  );

  // 1. Search recent short videos per query; count hits per channel.
  const hits = new Map(); // channelId -> { n, queries:Set }
  const since = new Date(Date.now() - 30 * DAY).toISOString();
  for (const q of QUERIES) {
    const data = await yt(
      "search",
      { part: "snippet", q, type: "video", videoDuration: "short", publishedAfter: since, maxResults: "50", relevanceLanguage: "en" },
      100
    );
    for (const it of data.items || []) {
      const id = it.snippet.channelId;
      if (ownIds.has(id)) continue;
      const h = hits.get(id) || { n: 0, queries: new Set() };
      h.n++;
      h.queries.add(q);
      hits.set(id, h);
    }
  }

  // 2. Resolve named channels.
  const named = new Map(); // channelId -> handle
  const missing = [];
  for (const handle of NAMED) {
    const data = await yt("channels", { part: "id", forHandle: handle });
    const id = data.items?.[0]?.id;
    if (id) named.set(id, handle);
    else missing.push(handle);
  }

  const ids = [...new Set([...named.keys(), ...[...hits].sort((a, b) => b[1].n - a[1].n).map(([id]) => id).slice(0, MAX_CHANNELS)])];

  // 3. Channel details.
  const info = new Map();
  for (let i = 0; i < ids.length; i += 50) {
    const data = await yt("channels", { part: "snippet,statistics,contentDetails", id: ids.slice(i, i + 50).join(",") });
    for (const c of data.items || []) info.set(c.id, c);
  }

  // 4. Last 50 uploads per channel -> Shorts profile.
  const rows = [];
  for (const id of ids) {
    const c = info.get(id);
    if (!c) continue;
    const uploads = c.contentDetails?.relatedPlaylists?.uploads;
    let vids = [];
    try {
      const pl = await yt("playlistItems", { part: "contentDetails", playlistId: uploads, maxResults: "50" });
      const vidIds = (pl.items || []).map((x) => x.contentDetails.videoId);
      if (vidIds.length) {
        const v = await yt("videos", { part: "snippet,contentDetails,statistics", id: vidIds.join(",") });
        vids = (v.items || []).map((x) => ({
          id: x.id,
          title: x.snippet.title,
          published: x.snippet.publishedAt,
          seconds: seconds(x.contentDetails.duration),
          views: +x.statistics.viewCount || 0,
          likes: +x.statistics.likeCount || 0,
          comments: +x.statistics.commentCount || 0,
        }));
      }
    } catch (e) {
      console.log(`skip ${c.snippet.title}: ${e.message}`);
    }
    const now = Date.now();
    const shorts = vids.filter((v) => v.seconds > 0 && v.seconds <= SHORT_MAX_S);
    const long = vids.filter((v) => v.seconds > SHORT_MAX_S);
    // Median views of Shorts that are 3-60 days old (settled, still recent).
    const settled = shorts.filter((v) => {
      const age = (now - new Date(v.published)) / DAY;
      return age >= 3 && age <= 60;
    });
    const recent30 = shorts.filter((v) => now - new Date(v.published) <= 30 * DAY);
    const top = [...settled].sort((a, b) => b.views - a.views)[0];
    const lastShort = shorts.map((v) => v.published).sort().pop();
    rows.push({
      id,
      title: c.snippet.title,
      handle: c.snippet.customUrl || null,
      named: named.get(id) || null,
      searchHits: hits.get(id)?.n || 0,
      queries: [...(hits.get(id)?.queries || [])],
      subscribers: c.statistics.hiddenSubscriberCount ? null : +c.statistics.subscriberCount || 0,
      totalVideos: +c.statistics.videoCount || 0,
      sampled: vids.length,
      shortsShare: vids.length ? Math.round((shorts.length / vids.length) * 100) : 0,
      shortsLast30d: recent30.length,
      longInSample: long.length,
      medianShortViews: median(settled.map((v) => v.views)),
      lastShort,
      topShort: top ? { title: top.title, views: top.views, url: `https://youtube.com/shorts/${top.id}` } : null,
      description: (c.snippet.description || "").slice(0, 200),
    });
  }

  const tier = (r) =>
    r.subscribers == null ? "unknown" : r.subscribers < 5000 ? "peer" : r.subscribers < 100000 ? "mid" : "big";
  for (const r of rows) r.tier = tier(r);

  const day = new Date().toISOString().slice(0, 10);
  fs.mkdirSync("competitors", { recursive: true });
  const out = { generatedAt: new Date().toISOString(), queries: QUERIES, quotaUnits: units, missingHandles: missing, channels: rows };
  fs.writeFileSync(`competitors/discovery-${day}.json`, JSON.stringify(out, null, 2) + "\n");

  const line = (r) =>
    `| ${r.title}${r.handle ? ` (${r.handle})` : ""} | ${fmt(r.subscribers)} | ${r.shortsShare}% | ${r.shortsLast30d} | ${fmt(r.medianShortViews)} | ${r.searchHits}${r.named ? " · named" : ""} | ${r.topShort ? `${fmt(r.topShort.views)}: ${r.topShort.title.replace(/\|/g, "/")}` : "–"} |`;
  const head = "| Channel | Subs | Shorts % | Shorts/30d | Median Short views | Search hits | Top recent Short |\n|---|---|---|---|---|---|---|";
  const md = [`# Competitor discovery ${day}`, "", `Queries: ${QUERIES.join(", ")}. Quota used: ~${units} units.`, missing.length ? `Handles not found: ${missing.join(", ")}` : "", ""];
  for (const [t, label] of [["peer", "Under 5K subs"], ["mid", "5K–100K subs"], ["big", "100K+ subs"], ["unknown", "Hidden subs"]]) {
    const rs = rows.filter((r) => r.tier === t).sort((a, b) => (b.medianShortViews || 0) - (a.medianShortViews || 0));
    if (rs.length) md.push(`## ${label}`, "", head, ...rs.map(line), "");
  }
  fs.writeFileSync(`competitors/discovery-${day}.md`, md.join("\n"));
  fs.writeFileSync(".poster-changed", `competitors/discovery-${day}.json competitors/discovery-${day}.md\n`);
  console.log(`done: ${rows.length} channels, ~${units} quota units`);
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
