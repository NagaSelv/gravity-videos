// Builds per-video YouTube, Instagram and TikTok numbers for everything the poster published.
// Shared by /api/stats and the daily snapshot job.
import { getStore } from "@netlify/blobs";
import { channelsStore, accessTokenFor } from "./google.mjs";
import { igStore, FB_GRAPH } from "./instagram.mjs";

const REPO = "NagaSelv/gravity-videos";
const CACHE_MS = 30 * 60 * 1000;
const MAX_POSTS = 250;

export const cache = () => getStore({ name: "stats-cache", consistency: "strong" });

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

export async function loadPosts() {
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

// Same title, ignoring case, punctuation and hashtags.
export const titleKey = (t) => String(t || "").toLowerCase().replace(/#\S+/g, "").replace(/[^\p{L}\p{N}]+/gu, " ").trim();

// A video that was deleted and uploaded again by hand has a new id: find it by its title among the channel's uploads.
async function findReplacements(channelId, token, wanted, known) {
  const found = new Map(); // old id → new id
  let page = "";
  for (let i = 0; i < 4 && found.size < wanted.size; i++) {
    const res = await fetch(
      `https://www.googleapis.com/youtube/v3/playlistItems?part=snippet&maxResults=50&playlistId=UU${channelId.slice(2)}${page && `&pageToken=${page}`}`,
      { headers: { authorization: `Bearer ${token}` } }
    );
    const data = await res.json();
    if (!res.ok) throw new Error(data?.error?.message || `YouTube ${res.status}`);
    for (const it of data.items || []) {
      const id = it.snippet?.resourceId?.videoId;
      if (!id || known.has(id)) continue;
      for (const [old, key] of wanted) if (key && !found.has(old) && titleKey(it.snippet.title) === key) found.set(old, id);
    }
    page = data.nextPageToken || "";
    if (!page) break;
  }
  return found;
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
  const analyticsMissing = new Set();
  await Promise.all(
    [...byChannel].map(async ([name, ids]) => {
      const ch = findChannel(name) || channels[0];
      if (!ch) return;
      try {
        const token = await accessTokenFor(ch.id);
        for (let i = 0; i < ids.length; i += 50) {
          const batch = ids.slice(i, i + 50);
          const res = await fetch(
            `https://www.googleapis.com/youtube/v3/videos?part=statistics,status,contentDetails&id=${batch.join(",")}`,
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
              durationSec: isoSeconds(v.contentDetails?.duration),
            };
          }
          for (const id of batch) if (!found.has(id)) out[id] = { state: "deleted" };
        }
        // Deleted and re-uploaded by hand: carry on with the new video, unless another post file already has it.
        try {
          const wanted = new Map();
          for (const p of posts)
            for (const [key, r] of Object.entries(p.results || {}))
              if (key.startsWith("youtube:") && out[r?.videoId]?.state === "deleted" && ids.includes(r.videoId))
                wanted.set(r.videoId, titleKey([].concat(p.youtube || [])[0]?.title));
          if (wanted.size) {
            const swaps = await findReplacements(ch.id, token, wanted, new Set(ids));
            const fresh = [...new Set(swaps.values())];
            if (fresh.length) {
              const res = await fetch(
                `https://www.googleapis.com/youtube/v3/videos?part=statistics,status,contentDetails&id=${fresh.slice(0, 50).join(",")}`,
                { headers: { authorization: `Bearer ${token}` } }
              );
              const data = await res.json();
              if (!res.ok) throw new Error(data?.error?.message || `YouTube ${res.status}`);
              const byId = new Map((data.items || []).map((v) => [v.id, v]));
              const taken = new Set();
              for (const [old, id] of swaps) {
                const v = byId.get(id);
                if (!v || v.status?.privacyStatus !== "public" || taken.has(id)) continue;
                taken.add(id);
                out[old] = {
                  id,
                  url: `https://youtube.com/watch?v=${id}`,
                  replaces: old,
                  views: +v.statistics?.viewCount || 0,
                  likes: +v.statistics?.likeCount || 0,
                  comments: +v.statistics?.commentCount || 0,
                  state: "public",
                  durationSec: isoSeconds(v.contentDetails?.duration),
                };
              }
            }
          }
        } catch (e) {
          errors.push(`${name} replaced videos: ${e.message}`);
        }
        // Watch time comes from the YouTube Analytics API (needs the yt-analytics.readonly permission).
        try {
          const live = ids.filter((id) => out[id] && out[id].state !== "deleted");
          const slot = new Map(live.map((id) => [out[id].id || id, id])); // current id → id in the post file
          for (let i = 0; i < live.length; i += 50) {
            const batch = live.slice(i, i + 50);
            const qs = new URLSearchParams({
              ids: "channel==MINE",
              startDate: "2026-01-01",
              endDate: new Date().toISOString().slice(0, 10),
              metrics: "views,averageViewDuration,averageViewPercentage",
              dimensions: "video",
              filters: `video==${batch.map((id) => out[id].id || id).join(",")}`,
              maxResults: "200",
            });
            const res = await fetch(`https://youtubeanalytics.googleapis.com/v2/reports?${qs}`, {
              headers: { authorization: `Bearer ${token}` },
            });
            const rep = await res.json().catch(() => ({}));
            if (!res.ok) {
              const msg = rep?.error?.message || `YouTube Analytics ${res.status}`;
              if (/scope|insufficient/i.test(msg)) analyticsMissing.add(ch.title);
              else errors.push(`${name} watch time: ${msg}`);
              break;
            }
            for (const [vid, , avgDur, avgPct] of rep.rows || []) {
              const row = out[slot.get(vid)];
              if (!row) continue;
              row.avgWatch = avgDur;
              row.watchPct = avgPct;
            }
          }
        } catch (e) {
          errors.push(`${name} watch time: ${e.message}`);
        }
      } catch (e) {
        errors.push(`${name}: ${e.message}`);
      }
    })
  );
  return { stats: out, errors, analyticsMissing: [...analyticsMissing] };
}

// "PT1M5S" → 65
function isoSeconds(iso) {
  const m = /^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+(?:\.\d+)?)S)?$/.exec(iso || "");
  return m ? (+m[1] || 0) * 3600 + (+m[2] || 0) * 60 + (+m[3] || 0) : null;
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
  let watchError = null;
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
          const [m, ins, watch] = await Promise.all([
            q(r.mediaId, { fields: "like_count,comments_count" }),
            q(`${r.mediaId}/insights`, { metric: "views,reach,saved,shares" }),
            q(`${r.mediaId}/insights`, { metric: "ig_reels_avg_watch_time" }),
          ]);
          if (m.error) {
            out[r.mediaId] = { state: /does not exist|unsupported get/i.test(m.error.message) ? "deleted" : "error", error: m.error.message };
            return;
          }
          const s = { likes: m.like_count ?? null, comments: m.comments_count ?? null, state: "public" };
          if (ins.error) insightsError ??= ins.error.message;
          for (const metric of ins.data || []) s[metric.name] = metric.values?.[0]?.value ?? metric.total_value?.value ?? null;
          const ms = watch.data?.[0]?.values?.[0]?.value ?? watch.data?.[0]?.total_value?.value;
          if (ms != null) s.avgWatch = ms / 1000;
          else if (watch.error) watchError ??= watch.error.message;
          out[r.mediaId] = s;
        })().catch((e) => {
          out[r.mediaId] = { state: "error", error: e.message };
        })
      );
    }
  }
  await Promise.all(jobs);
  return { stats: out, insightsError, watchError };
}

// ---- TikTok (posted through Buffer; read with a personal Buffer API key) ----
const BUFFER_API = "https://api.buffer.com";
const BUFFER_PAGES = 5; // up to 500 sent posts
// Fallback if Buffer's channel list can't be read: the TikTok channels connected in Buffer.
const KNOWN_TIKTOK_CHANNELS = [
  ["6b0a83a18541f09ecbcfcc38", "thetiredlinguist"],
  ["6b05086a8541f09ecb82cfc5", "gravitythewordgam"],
  ["6b04f4628541f09ecb81ea86", "liminawg"],
];

async function buffer(query) {
  const res = await fetch(BUFFER_API, {
    method: "POST",
    headers: { "content-type": "application/json", authorization: `Bearer ${process.env.BUFFER_API_KEY}` },
    body: JSON.stringify({ query }),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok || data.errors?.length) throw new Error(data.errors?.[0]?.message || `Buffer API ${res.status}`);
  return data.data;
}

function brandOf(s) {
  s = (s || "").toLowerCase();
  if (s.includes("limina")) return "Limina";
  if (s.includes("gravity")) return "Gravity";
  if (s.includes("tired")) return "The Tired Linguist";
  if (/linguist ?explains/.test(s)) return "Linguist Explains";
  return "Other";
}

// "videos/x.mp4" from either a repo path or a raw.githubusercontent.com URL (any of the video repos).
function repoPathOf(v) {
  if (!v) return null;
  const m = String(v).match(/raw\.githubusercontent\.com\/[^/]+\/[^/]+\/[^/]+\/(.+)$/i);
  return m ? decodeURIComponent(m[1]) : v;
}

// One key per video: a platform-specific edit ("day09_geoguessr_tiktok.mp4") or a re-cut
// ("day13_krillion_v2_tiktok.mp4") matches the post file's video ("day09_geoguessr.mp4").
function videoKey(path) {
  if (!path) return null;
  return String(path).toLowerCase().replace(/(?:_v\d+)?(?:_tiktok)?(?:_v\d+)?\.(mp4|mov)$/i, ".$1");
}

// The repo path of the video Buffer posted, e.g. "tired-linguist/day08_krillion.mp4".
// Buffer's thumbnail URL carries the original GitHub link in its url= parameter.
function videoPathOf(node) {
  for (const a of node.assets || []) {
    for (const u of [a.thumbnail, a.source]) {
      if (!u) continue;
      try {
        const inner = new URL(u).searchParams.get("url") || u;
        const m = decodeURIComponent(inner).match(/raw\.githubusercontent\.com\/[^/]+\/[^/]+\/[^/]+\/(.+\.(?:mp4|mov))/i);
        if (m) return m[1];
      } catch {}
    }
  }
  return null;
}

async function tiktokStats() {
  if (!process.env.BUFFER_API_KEY) return { posts: [], error: null, missingKey: true };
  try {
    let orgId = process.env.BUFFER_ORG_ID;
    if (!orgId) {
      const a = await buffer(`query { account { organizations { id } } }`);
      orgId = a.account.organizations[0].id;
    }
    const ch = await buffer(`query { channels(input: { organizationId: ${JSON.stringify(orgId)} }) { id name service } }`)
      .catch(() => null);
    let tiktokChannels = new Map((ch?.channels || []).filter((c) => c.service === "tiktok").map((c) => [c.id, c.name]));
    if (!tiktokChannels.size) tiktokChannels = new Map(KNOWN_TIKTOK_CHANNELS);

    const posts = [];
    let after = null;
    let withDuration = true; // video length, for "share watched"; dropped if Buffer's API doesn't have the field
    for (let page = 0; page < BUFFER_PAGES; page++) {
      const chFilter = tiktokChannels.size ? `, channelIds: ${JSON.stringify([...tiktokChannels.keys()])}` : "";
      const query = () => buffer(
        `query {
          posts(first: 100${after ? `, after: ${JSON.stringify(after)}` : ""}, input: { organizationId: ${JSON.stringify(orgId)}, filter: { status: [sent]${chFilter} } }) {
            edges { node {
              id text dueAt sentAt channelId
              assets { __typename ... on VideoAsset { source thumbnail${withDuration ? " video { durationMs }" : ""} } }
              metrics { type value }
              metricsUpdatedAt
            } }
            pageInfo { endCursor hasNextPage }
          }
        }`
      );
      let d;
      try {
        d = await query();
      } catch (e) {
        if (!withDuration) throw e;
        withDuration = false;
        d = await query();
      }
      for (const { node } of d.posts.edges) {
        if (tiktokChannels.size && !tiktokChannels.has(node.channelId)) continue;
        const m = Object.fromEntries((node.metrics || []).map((x) => [x.type, x.value]));
        const account = tiktokChannels.get(node.channelId) || "";
        posts.push({
          id: node.id,
          account,
          brand: brandOf(account),
          title: firstLine(node.text),
          date: node.sentAt || node.dueAt,
          video: videoPathOf(node),
          views: m.views ?? null,
          likes: m.reactions ?? null,
          comments: m.comments ?? null,
          shares: m.shares ?? null,
          reach: m.reach ?? null,
          avgWatch: m.averageTimeWatched ?? null,
          durationSec: (node.assets || []).find((a) => a.video?.durationMs)?.video.durationMs / 1000 || null,
          updatedAt: node.metricsUpdatedAt || null,
          state: "public",
        });
      }
      if (!d.posts.pageInfo.hasNextPage) break;
      after = d.posts.pageInfo.endCursor;
    }
    return { posts, error: null };
  } catch (e) {
    return { posts: [], error: e.message };
  }
}

export async function buildStats() {
  const posts = await loadPosts();
  const [yt, ig, tt] = await Promise.all([youtubeStats(posts), instagramStats(posts), tiktokStats()]);

  // TikTok posts by the repo video they used, so each can join its video's row.
  const ttByVideo = new Map();
  for (const t of tt.posts) {
    if (!t.video) continue;
    const k = videoKey(t.video);
    if (!ttByVideo.has(k)) ttByVideo.set(k, []);
    ttByVideo.get(k).push(t);
  }
  const usedTt = new Set();

  // TikToks uploaded straight to Buffer carry no repo path; match those by caption instead:
  // their first line also appears in the post file (Instagram caption, YouTube title or description).
  const norm = (x) => String(x || "").toLowerCase().normalize("NFKD").replace(/[^a-z0-9]+/g, " ").trim();
  const strings = (o) => (typeof o === "string" ? [o] : o && typeof o === "object" ? Object.entries(o).filter(([k]) => k !== "results").flatMap(([, v]) => strings(v)) : []);
  const postText = new Map(posts.map((p) => [p, norm(strings(p).join(" "))]));
  const captionMatch = (p, rowBrand) => {
    const text = postText.get(p);
    const when = new Date(p.publishAt || 0).getTime();
    return tt.posts
      .filter((t) => !t.video && !usedTt.has(t.id) && (!rowBrand || t.brand === rowBrand))
      .map((t) => ({ t, key: norm(String(t.title || "").split("\n")[0]).slice(0, 40) }))
      .filter(({ t, key }) => key.length >= 20 && text.includes(key) && Math.abs(new Date(t.date).getTime() - when) < 3 * 864e5)
      .sort((a, b) => Math.abs(new Date(a.t.date) - when) - Math.abs(new Date(b.t.date) - when))[0]?.t || null;
  };

  const rows = [];
  for (const p of posts) {
    const res = p.results || {};
    const ytTarget = [].concat(p.youtube || [])[0];
    const igTarget = [].concat(p.instagram || [])[0];
    const ytRes = Object.entries(res).find(([k, r]) => k.startsWith("youtube:") && r?.videoId)?.[1];
    const igRes = Object.entries(res).find(([k, r]) => k.startsWith("instagram:") && r?.mediaId)?.[1];
    if (!ytRes && !igRes) continue;
    const rowBrand = brandOf(`${ytRes?.channel || ""} ${igRes?.channel || ""}`);
    // A post file whose YouTube upload was deleted (and replaced) doesn't take the TikTok numbers.
    const ytDeleted = ytRes && yt.stats[ytRes.videoId]?.state === "deleted";
    const candidates = ytDeleted ? [] : (ttByVideo.get(videoKey(repoPathOf(p.video || p.videoUrl))) || []).filter((t) => !usedTt.has(t.id));
    const ttPost = candidates.find((t) => t.brand === rowBrand) || candidates[0] || (ytDeleted ? null : captionMatch(p, rowBrand)) || null;
    if (ttPost) usedTt.add(ttPost.id);
    const ytS = ytRes ? yt.stats[ytRes.videoId] || {} : {};
    const igS = igRes ? ig.stats[igRes.mediaId] || {} : {};
    const pctOf = (avg, dur) => (avg != null && dur ? Math.min(100, (100 * avg) / dur) : null);
    if (ttPost) ttPost.watchPct = pctOf(ttPost.avgWatch, ttPost.durationSec);
    // Instagram reports no video length; its Reel is the same edit as the YouTube Short.
    if (igRes) igS.watchPct = pctOf(igS.avgWatch, ytS.durationSec);
    rows.push({
      file: p.file,
      date: p.publishAt || igRes?.publishedAt || ytRes?.uploadedAt || null,
      title: ytTarget?.title || firstLine(igTarget?.caption) || p.file,
      youtube: ytRes ? { channel: ytRes.channel, url: ytRes.url, id: ytRes.videoId, ...(yt.stats[ytRes.videoId] || {}) } : null,
      instagram: igRes ? { account: igRes.channel, url: igRes.url, id: igRes.mediaId, ...(ig.stats[igRes.mediaId] || {}) } : null,
      tiktok: ttPost,
    });
  }
  // TikTok posts with no matching post file (e.g. posted before the poster existed) get their own rows.
  for (const t of tt.posts) {
    if (usedTt.has(t.id)) continue;
    t.watchPct = t.avgWatch != null && t.durationSec ? Math.min(100, (100 * t.avgWatch) / t.durationSec) : null;
    rows.push({ file: "", date: t.date, title: t.title || "(TikTok post)", youtube: null, instagram: null, tiktok: t });
  }
  rows.sort((a, b) => (b.date || "").localeCompare(a.date || ""));
  return {
    fetchedAt: new Date().toISOString(),
    rows,
    notes: {
      youtubeErrors: yt.errors,
      instagramInsights: ig.insightsError, // views/reach/saves/shares need instagram_manage_insights
      tiktok: tt.missingKey ? "missing_key" : tt.error,
      youtubeWatchMissing: yt.analyticsMissing, // channels to reconnect for watch time
      instagramWatch: ig.watchError,
      tiktokUpdatedAt: tt.posts.reduce((m, t) => (t.updatedAt && t.updatedAt > m ? t.updatedAt : m), "") || null,
    },
  };
}


// ---- Daily history: one compact snapshot per Singapore day, overwritten through the day ----
export const historyStore = () => getStore({ name: "stats-history", consistency: "strong" });

export function sgDay(d = new Date()) {
  return new Date(d.getTime() + 8 * 3600 * 1000).toISOString().slice(0, 10);
}

export async function saveSnapshot(data) {
  const pick = (p) => (p ? [p.views ?? null, p.likes ?? null, p.comments ?? null] : null);
  const rows = data.rows.map((r) => ({
    k: r.file || `tt:${r.tiktok?.id}`,
    d: r.date,
    t: r.title,
    a: [r.youtube?.channel, r.instagram?.account, r.tiktok?.account].filter(Boolean).join(" "),
    yt: pick(r.youtube),
    ig: pick(r.instagram),
    tt: pick(r.tiktok),
  }));
  const day = sgDay(new Date(data.fetchedAt));
  await historyStore().setJSON(day, { day, at: data.fetchedAt, rows });
  return day;
}
