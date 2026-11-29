// GET /api/stats → per-video YouTube and Instagram numbers for everything the poster published.
// Reads the post files from GitHub, then asks each platform for current counts.
// Cached for 30 minutes; ?refresh=1 forces a fresh fetch.
import { getStore } from "@netlify/blobs";
import { json, requireAuth } from "../lib/session.mjs";
import { channelsStore, accessTokenFor } from "../lib/google.mjs";
import { igStore, FB_GRAPH } from "../lib/instagram.mjs";

const REPO = "NagaSelv/gravity-videos";
const CACHE_MS = 30 * 60 * 1000;
const MAX_POSTS = 120;

const cache = () => getStore({ name: "stats-cache", consistency: "strong" });

async function listPostFiles() {
  const token = process.env.GITHUB_DISPATCH_TOKEN;
  const res = await fetch(`https://api.github.com/repos/${REPO}/contents/posts?ref=main`, {
    headers: {
      accept: "application/vnd.github+json",
      "user-agent": "tired-linguist-poster-stats",
      ...(token ? { authorization: `Bearer ${token}` } : {}),
    },
  });
  if (!res.ok) throw new Error(`Couldn't list posts on GitHub (${res.status})`);
  const files = await res.json();
  return files
    .filter((f) => f.name.endsWith(".json"))
    .sort((a, b) => b.name.localeCompare(a.name))
    .slice(0, MAX_POSTS);
}

function firstLine(s) {
  return (s || "").split("\n")[0].trim();
}

async function loadPosts() {
  const files = await listPostFiles();
  const posts = await Promise.all(
    files.map((f) =>
      fetch(f.download_url)
        .then((r) => (r.ok ? r.json() : null))
        .then((p) => p && { file: f.name.replace(/\.json$/, ""), ...p })
        .catch(() => null)
    )
  );
  return posts.filter(Boolean);
}

async function youtubeStats(posts) {
  // videoId → channel title, grouped by channel so each channel's token reads its own videos.
  const byChannel = new Map();
  for (const p of posts) {
    for (const [key, r] of Object.entries(p.results || {})) {
      if (!key.startsWith("youtube:") || !r?.videoId) continue;
      const k = r.channel || key.slice(8);
      if (!byChannel.has(k)) byChannel.set(k, []);
      byChannel.get(k).push(r.videoId);
    }
  }
  const store = channelsStore();
  const { blobs } = await store.list();
  const channels = (await Promise.all(blobs.map((b) => store.get(b.key, { type: "json" })))).filter(Boolean);
  const findChannel = (name) => {
    const n = name.toLowerCase();
    return channels.find((c) => c.title.toLowerCase() === n || (c.handle || "").toLowerCase() === n || c.id === name);
  };

  const out = {};
  const errors = [];
  await Promise.all(
    [...byChannel].map(async ([name, ids]) => {
      const ch = findChannel(name) || channels[0];
      if (!ch) return;
      try {
        const token = await accessTokenFor(ch.id);
        for (let i = 0; i < ids.length; i += 50) {
          const batch = ids.slice(i, i + 50);
          const res = await fetch(
            `https://www.googleapis.com/youtube/v3/videos?part=statistics,status&id=${batch.join(",")}`,
            { headers: { authorization: `Bearer ${token}` } }
          );
          const data = await res.json();
          if (!res.ok) throw new Error(data?.error?.message || `YouTube ${res.status}`);
          const found = new Set();
          for (const v of data.items || []) {
            found.add(v.id);
            const s = v.statistics || {};
            const scheduled = v.status?.privacyStatus === "private" && v.status?.publishAt && new Date(v.status.publishAt) > new Date();
            out[v.id] = {
              views: +s.viewCount || 0,
              likes: +s.likeCount || 0,
              comments: +s.commentCount || 0,
              state: scheduled ? "scheduled" : v.status?.privacyStatus || "public",
            };
          }
          for (const id of batch) if (!found.has(id)) out[id] = { state: "deleted" };
        }
      } catch (e) {
        errors.push(`${name}: ${e.message}`);
      }
    })
  );
  return { stats: out, errors };
}

async function instagramStats(posts) {
  const store = igStore();
  const { blobs } = await store.list();
  const accounts = (await Promise.all(blobs.map((b) => store.get(b.key, { type: "json" })))).filter(Boolean);
  const tokenFor = (handle) => {
    const h = (handle || "").toLowerCase().replace(/^@/, "");
    return (accounts.find((a) => a.username.toLowerCase() === h) || accounts[0])?.accessToken;
  };

  const out = {};
  let insightsError = null;
  const jobs = [];
  for (const p of posts) {
    for (const [key, r] of Object.entries(p.results || {})) {
      if (!key.startsWith("instagram:") || !r?.mediaId) continue;
      const token = tokenFor(r.channel || key.slice(10));
      if (!token) continue;
      jobs.push(
        (async () => {
          const q = (path, params) =>
            fetch(`${FB_GRAPH}/${path}?${new URLSearchParams({ ...params, access_token: token })}`).then((x) => x.json());
          const [m, ins] = await Promise.all([
            q(r.mediaId, { fields: "like_count,comments_count" }),
            q(`${r.mediaId}/insights`, { metric: "views,reach,saved,shares" }),
          ]);
          if (m.error) {
            out[r.mediaId] = { state: /does not exist|unsupported get/i.test(m.error.message) ? "deleted" : "error", error: m.error.message };
            return;
          }
          const s = { likes: m.like_count ?? null, comments: m.comments_count ?? null, state: "public" };
          if (ins.error) insightsError ??= ins.error.message;
          for (const metric of ins.data || []) s[metric.name] = metric.values?.[0]?.value ?? metric.total_value?.value ?? null;
          out[r.mediaId] = s;
        })().catch((e) => {
          out[r.mediaId] = { state: "error", error: e.message };
        })
      );
    }
  }
  await Promise.all(jobs);
  return { stats: out, insightsError };
}

async function buildStats() {
  const posts = await loadPosts();
  const [yt, ig] = await Promise.all([youtubeStats(posts), instagramStats(posts)]);

  const rows = [];
  for (const p of posts) {
    const res = p.results || {};
    const ytTarget = [].concat(p.youtube || [])[0];
    const igTarget = [].concat(p.instagram || [])[0];
    const ytRes = Object.entries(res).find(([k, r]) => k.startsWith("youtube:") && r?.videoId)?.[1];
    const igRes = Object.entries(res).find(([k, r]) => k.startsWith("instagram:") && r?.mediaId)?.[1];
    if (!ytRes && !igRes) continue;
    rows.push({
      file: p.file,
      date: p.publishAt || igRes?.publishedAt || ytRes?.uploadedAt || null,
      title: ytTarget?.title || firstLine(igTarget?.caption) || p.file,
      youtube: ytRes ? { channel: ytRes.channel, url: ytRes.url, id: ytRes.videoId, ...(yt.stats[ytRes.videoId] || {}) } : null,
      instagram: igRes ? { account: igRes.channel, url: igRes.url, id: igRes.mediaId, ...(ig.stats[igRes.mediaId] || {}) } : null,
    });
  }
  rows.sort((a, b) => (b.date || "").localeCompare(a.date || ""));
  return {
    fetchedAt: new Date().toISOString(),
    rows,
    notes: {
      youtubeErrors: yt.errors,
      instagramInsights: ig.insightsError, // views/reach/saves/shares need instagram_manage_insights
    },
  };
}

export default async (req) => {
  const denied = requireAuth(req);
  if (denied) return denied;
  const refresh = new URL(req.url).searchParams.get("refresh") === "1";
  const c = cache();
  if (!refresh) {
    const hit = await c.get("latest", { type: "json" });
    if (hit && Date.now() - new Date(hit.fetchedAt).getTime() < CACHE_MS) return json({ ...hit, cached: true });
  }
  try {
    const data = await buildStats();
    await c.setJSON("latest", data);
    return json({ ...data, cached: false });
  } catch (e) {
    const stale = await c.get("latest", { type: "json" });
    if (stale) return json({ ...stale, cached: true, error: e.message });
    return json({ error: e.message }, 502);
  }
};

export const config = { path: "/api/stats" };
