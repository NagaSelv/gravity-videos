// New comments on the poster's own YouTube channels and Instagram accounts, for the daily stats report.
// YouTube: every comment thread on each connected channel (one paged call per channel, newest first).
// Instagram: the comments on each Instagram post the poster published in the last 30 days.
// TikTok comments aren't available here (Buffer only gives counts); the report takes those counts from /api/stats.
// Comments written by the channel or account itself are left out; `replied` says whether it has answered.
import { channelsStore, accessTokenFor, youtubeGet } from "./google.mjs";
import { igStore, FB_GRAPH } from "./instagram.mjs";
import { loadPosts } from "./stats-core.mjs";

const firstLine = (s) => (s || "").split("\n")[0].trim();
const clip = (s, n = 400) => ((s || "").length > n ? `${s.slice(0, n - 1)}…` : s || "");

function titles(posts) {
  const yt = new Map();
  const ig = new Map();
  for (const p of posts) {
    const title = firstLine(p.youtube?.title) || firstLine(p.instagram?.caption) || p.file;
    for (const [key, r] of Object.entries(p.results || {})) {
      if (key.startsWith("youtube:") && r?.videoId) yt.set(r.videoId, title);
      if (key.startsWith("instagram:") && r?.mediaId) ig.set(r.mediaId, { title, account: r.channel || key.slice(10), date: p.publishAt });
    }
  }
  return { yt, ig };
}

async function youtubeComments(since, ytTitles, errors) {
  const store = channelsStore();
  const { blobs } = await store.list();
  const channels = (await Promise.all(blobs.map((b) => store.get(b.key, { type: "json" })))).filter(Boolean);
  const out = [];
  await Promise.all(
    channels.map(async (ch) => {
      try {
        // Comments are public: with YOUTUBE_API_KEY set they're read with that key (no extra sign-in permission
        // needed); otherwise with the channel's sign-in, which needs the youtube.force-ssl permission.
        const key = process.env.YOUTUBE_API_KEY;
        const token = key ? null : await accessTokenFor(ch.id);
        const get = async (path) => {
          if (!key) return youtubeGet(path, token);
          const res = await fetch(`https://www.googleapis.com/youtube/v3/${path}&key=${encodeURIComponent(key)}`);
          const data = await res.json().catch(() => ({}));
          if (!res.ok) throw new Error(data?.error?.message || `youtube_error_${res.status}`);
          return data;
        };
        let pageToken = "";
        for (let page = 0; page < 5; page++) {
          const q = new URLSearchParams({
            part: "snippet,replies",
            allThreadsRelatedToChannelId: ch.id,
            order: "time",
            maxResults: "100",
            textFormat: "plainText",
          });
          if (pageToken) q.set("pageToken", pageToken);
          const data = await get(`commentThreads?${q}`);
          let older = false;
          for (const t of data.items || []) {
            const top = t.snippet.topLevelComment.snippet;
            const replies = t.replies?.comments || [];
            const ownerReplied = replies.some((r) => r.snippet.authorChannelId?.value === ch.id);
            const videoId = t.snippet.videoId;
            const base = { platform: "youtube", account: ch.title, videoId, video: ytTitles.get(videoId) || videoId, url: `https://www.youtube.com/watch?v=${videoId}&lc=${t.id}` };
            if (top.authorChannelId?.value !== ch.id && top.publishedAt >= since) {
              out.push({ ...base, author: top.authorDisplayName, text: clip(top.textDisplay), publishedAt: top.publishedAt, likes: top.likeCount, replied: ownerReplied, kind: "comment" });
            }
            // Replies from other people inside a thread (only the latest few come back with the thread).
            for (const r of replies) {
              const s = r.snippet;
              if (s.authorChannelId?.value === ch.id || s.publishedAt < since) continue;
              const answered = replies.some((x) => x.snippet.authorChannelId?.value === ch.id && x.snippet.publishedAt > s.publishedAt);
              out.push({ ...base, author: s.authorDisplayName, text: clip(s.textDisplay), publishedAt: s.publishedAt, likes: s.likeCount, replied: answered, kind: "reply" });
            }
            // Threads come newest first by their latest activity; stop once a whole thread is older than `since`.
            const latest = [top.publishedAt, ...replies.map((r) => r.snippet.publishedAt)].sort().pop();
            if (latest < since) older = true;
          }
          pageToken = data.nextPageToken;
          if (older || !pageToken) break;
        }
      } catch (e) {
        errors.push(`YouTube ${ch.title}: ${e.message}`);
      }
    })
  );
  return out;
}

async function instagramComments(since, igMedia, errors) {
  const store = igStore();
  const { blobs } = await store.list();
  const accounts = (await Promise.all(blobs.map((b) => store.get(b.key, { type: "json" })))).filter(Boolean);
  const byHandle = (h) => {
    const n = (h || "").toLowerCase().replace(/^@/, "");
    return accounts.find((a) => a.username.toLowerCase() === n);
  };
  const cutoff = new Date(Date.now() - 30 * 864e5).toISOString();
  const out = [];
  const reported = new Set();
  await Promise.all(
    [...igMedia].map(async ([mediaId, m]) => {
      if (m.date && new Date(m.date).toISOString() < cutoff) return;
      const acc = byHandle(m.account);
      if (!acc) return;
      const q = new URLSearchParams({
        fields: "id,text,username,timestamp,like_count,replies{id,text,username,timestamp}",
        limit: "50",
        access_token: acc.accessToken,
      });
      const data = await fetch(`${FB_GRAPH}/${mediaId}/comments?${q}`).then((r) => r.json()).catch((e) => ({ error: { message: e.message } }));
      if (data.error) {
        const msg = data.error.message || "error";
        if (/does not exist|unsupported get/i.test(msg)) return; // deleted post
        const key = `${acc.username}: ${msg}`;
        if (!reported.has(key)) { reported.add(key); errors.push(`Instagram ${key}`); }
        return;
      }
      const me = acc.username.toLowerCase();
      for (const c of data.data || []) {
        const replies = c.replies?.data || [];
        const toIso = (t) => new Date(t).toISOString();
        const base = { platform: "instagram", account: acc.username, mediaId, video: m.title };
        if ((c.username || "").toLowerCase() !== me && toIso(c.timestamp) >= since) {
          out.push({ ...base, author: c.username, text: clip(c.text), publishedAt: toIso(c.timestamp), likes: c.like_count ?? null, replied: replies.some((r) => (r.username || "").toLowerCase() === me), kind: "comment" });
        }
        for (const r of replies) {
          if ((r.username || "").toLowerCase() === me || toIso(r.timestamp) < since) continue;
          const answered = replies.some((x) => (x.username || "").toLowerCase() === me && toIso(x.timestamp) > toIso(r.timestamp));
          out.push({ ...base, author: r.username, text: clip(r.text), publishedAt: toIso(r.timestamp), likes: null, replied: answered, kind: "reply" });
        }
      }
    })
  );
  return out;
}

export async function buildComments(since) {
  const posts = await loadPosts();
  const { yt, ig } = titles(posts);
  const errors = [];
  const [youtube, instagram] = await Promise.all([youtubeComments(since, yt, errors), instagramComments(since, ig, errors)]);
  const comments = [...youtube, ...instagram].sort((a, b) => b.publishedAt.localeCompare(a.publishedAt));
  return { since, fetchedAt: new Date().toISOString(), comments, errors };
}
