// Daily competitor snapshot: the last 50 uploads of each tracked channel (and our own channel),
// with views/likes/comments at the time of the run, so growth at ~1d/3d/7d can be read later.
// Runs in GitHub Actions (.github/workflows/competitors-track.yml). No dependencies: Node 20+.
//
// Reads competitors/tracked.json. Writes:
//   competitors/videos.json                 metadata per video (title, description, tags, duration, published, channel)
//   competitors/snapshots/<SGT date>.json   { takenAt, stats: { videoId: [views, likes, comments] } }
// Quota: ~2 units per channel (~35 a day).
//
// Env: POSTER_URL, POSTER_API_KEY.

import fs from "node:fs";

const { POSTER_URL, POSTER_API_KEY } = process.env;
const API = "https://www.googleapis.com/youtube/v3";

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
async function yt(endpoint, params) {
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
const sgDate = (d = new Date()) => new Date(d.getTime() + 8 * 3600e3).toISOString().slice(0, 10);

async function main() {
  const tracked = JSON.parse(fs.readFileSync("competitors/tracked.json", "utf8"));
  const { channels } = await poster("/api/channels");
  const mine = channels.find((c) => (c.handle || "").toLowerCase() === tracked.self.toLowerCase());
  if (!mine) throw new Error(`${tracked.self} is not connected to the poster`);
  ({ accessToken: token } = await poster("/api/youtube/token", {
    method: "POST",
    body: JSON.stringify({ channelId: mine.id }),
  }));

  const list = [{ id: mine.id, title: mine.title, handle: tracked.self, self: true }, ...tracked.channels];

  // Channel stats + uploads playlist.
  const info = new Map();
  for (let i = 0; i < list.length; i += 50) {
    const data = await yt("channels", { part: "statistics,contentDetails", id: list.slice(i, i + 50).map((c) => c.id).join(",") });
    for (const c of data.items || []) info.set(c.id, c);
  }

  const metaPath = "competitors/videos.json";
  const meta = fs.existsSync(metaPath) ? JSON.parse(fs.readFileSync(metaPath, "utf8")) : {};
  const stats = {};
  const channelStats = {};
  const errors = [];

  for (const ch of list) {
    const c = info.get(ch.id);
    if (!c) {
      errors.push(`${ch.title}: channel not found`);
      continue;
    }
    channelStats[ch.id] = {
      title: ch.title,
      self: Boolean(ch.self),
      subscribers: c.statistics.hiddenSubscriberCount ? null : +c.statistics.subscriberCount || 0,
      videos: +c.statistics.videoCount || 0,
    };
    try {
      const pl = await yt("playlistItems", {
        part: "contentDetails",
        playlistId: c.contentDetails.relatedPlaylists.uploads,
        maxResults: "50",
      });
      const ids = (pl.items || []).map((x) => x.contentDetails.videoId);
      if (!ids.length) continue;
      const v = await yt("videos", { part: "snippet,contentDetails,statistics", id: ids.join(",") });
      for (const x of v.items || []) {
        const s = x.statistics || {};
        stats[x.id] = [+s.viewCount || 0, +s.likeCount || 0, +s.commentCount || 0];
        if (!meta[x.id]) {
          meta[x.id] = {
            channelId: ch.id,
            channel: ch.title,
            self: Boolean(ch.self),
            title: x.snippet.title,
            description: (x.snippet.description || "").slice(0, 500),
            tags: (x.snippet.tags || []).slice(0, 20),
            published: x.snippet.publishedAt,
            seconds: seconds(x.contentDetails.duration),
            firstSeen: new Date().toISOString(),
          };
        }
      }
    } catch (e) {
      errors.push(`${ch.title}: ${e.message}`);
    }
  }

  fs.mkdirSync("competitors/snapshots", { recursive: true });
  const day = sgDate();
  const snapPath = `competitors/snapshots/${day}.json`;
  fs.writeFileSync(snapPath, JSON.stringify({ takenAt: new Date().toISOString(), channels: channelStats, errors, stats }) + "\n");
  fs.writeFileSync(metaPath, JSON.stringify(meta, null, 1) + "\n");
  fs.writeFileSync(".poster-changed", `${snapPath} ${metaPath}\n`);
  console.log(`snapshot ${day}: ${Object.keys(stats).length} videos from ${Object.keys(channelStats).length} channels`);
  if (errors.length) console.log("errors:\n" + errors.join("\n"));
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
