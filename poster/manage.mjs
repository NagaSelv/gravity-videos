// Edits, deletes or replaces one YouTube video through the poster, then updates its post file to match.
// Runs in GitHub Actions (.github/workflows/manage.yml).
// Env: POSTER_URL, POSTER_API_KEY, ACTION (edit | delete | replace), CHANNEL, VIDEO_ID
//   edit:   TITLE, DESCRIPTION, TAGS (comma separated); empty = leave as it is
//   delete: CONFIRM_TITLE, the video's exact current title (wrong or empty = nothing is deleted, the video's details are shown)
//   replace: NEW_VIDEO (https URL or repo path), optional NEW_THUMBNAIL (repo path). Scheduled videos only: YouTube can't swap a
//            file, so the new version is uploaded and checked first, and only then is the old one deleted.
import fs from "node:fs";
import { loadVideo, loadThumbnail, hasThumbnail, setThumbnail, uploadToYouTube } from "./post.mjs";

const { POSTER_URL, POSTER_API_KEY, ACTION, CHANNEL, VIDEO_ID, TITLE, DESCRIPTION, TAGS, CONFIRM_TITLE, NEW_VIDEO, NEW_THUMBNAIL } = process.env;
const REPLACE_MARGIN_MS = 30 * 60 * 1000; // closer than this to going public: too late to swap safely

async function poster(path, body) {
  const res = await fetch(`${POSTER_URL}${path}`, {
    ...(body ? { method: "POST", body: JSON.stringify(body) } : {}),
    headers: { authorization: `Bearer ${POSTER_API_KEY}`, "content-type": "application/json" },
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw Object.assign(new Error(data.message || data.error || `HTTP ${res.status}`), { data });
  return data;
}

function findPost(videoId) {
  for (const f of fs.readdirSync("posts").filter((f) => f.endsWith(".json"))) {
    const post = JSON.parse(fs.readFileSync(`posts/${f}`, "utf8"));
    const hit = Object.entries(post.results || {}).find(([k, r]) => k.startsWith("youtube:") && r?.videoId === videoId);
    if (hit) return { file: `posts/${f}`, post, key: hit[0], target: [].concat(post.youtube || []).find((x) => `youtube:${x.channel}` === hit[0]) };
  }
  return null;
}

function save({ file, post }) {
  fs.writeFileSync(file, JSON.stringify(post, null, 2) + "\n");
  fs.writeFileSync(".poster-changed", file);
  console.log(`Updated ${file}`);
}

const instagramQueued = (post) =>
  [].concat(post.instagram || []).filter((t) => !["published", "skipped"].includes(post.results?.[`instagram:${t.account}`]?.status));

// Reads a video's current details. The delete endpoint returns them, and deletes nothing, when no title is confirmed.
async function look(channelId, videoId) {
  try {
    await poster("/api/youtube/delete", { channelId, videoId, confirmTitle: "" });
  } catch (e) {
    if (e.data?.error === "confirm_title") return e.data.video;
    throw e;
  }
  throw new Error("Unexpected answer from the poster.");
}

async function replace(channelId) {
  if (!NEW_VIDEO) throw new Error("NEW_VIDEO is required: the new file's https URL or repo path.");
  const found = findPost(VIDEO_ID);
  if (!found?.target) throw new Error("No post file has this video, so the poster can't replace it.");
  const { post, key, target } = found;
  const old = await look(channelId, VIDEO_ID);
  if (old.privacy !== "private" || !old.publishAt) throw new Error(`Nothing changed. "${old.title}" is ${old.privacy}, not scheduled; only scheduled videos can be replaced.`);
  if (new Date(old.publishAt) - Date.now() < REPLACE_MARGIN_MS) throw new Error("Nothing changed. The video goes public in under 30 minutes, too late to swap it safely.");

  const isUrl = /^https?:/.test(NEW_VIDEO);
  delete post.video;
  delete post.videoUrl;
  delete post.videoParts;
  post[isUrl ? "videoUrl" : "video"] = NEW_VIDEO;
  if (NEW_THUMBNAIL) {
    delete post.thumbnailUrl;
    post.thumbnail = NEW_THUMBNAIL;
  }
  // Keep what is on YouTube now, including changes made by hand in Studio.
  Object.assign(target, { title: old.title, description: old.description, tags: old.tags });

  const video = await loadVideo(post);
  const thumb = hasThumbnail(post) ? await loadThumbnail(post) : null;
  console.log(`Uploading the new version (${(video.length / 1e6).toFixed(1)} MB)`);
  const fresh = await uploadToYouTube(target, old.publishAt, video);
  post.results[key] = { ...fresh, replaces: VIDEO_ID };
  save(found); // saved now, so the post file follows the new video even if a later step fails
  if (thumb) {
    try {
      await setThumbnail(target, fresh.videoId, thumb);
      post.results[key].thumbnail = "set";
    } catch (e) {
      console.log(`Thumbnail not set yet, the poster will try again: ${e.message}`);
    }
    save(found);
  }
  const both = `Both versions are now on YouTube and scheduled. Delete the old one (${VIDEO_ID}) in Studio before ${old.publishAt}.`;
  try {
    const now = await look(channelId, fresh.videoId);
    if (now.privacy !== "private" || new Date(now.publishAt).getTime() !== new Date(old.publishAt).getTime()) throw new Error("the new version isn't scheduled as expected");
    await poster("/api/youtube/delete", { channelId, videoId: VIDEO_ID, confirmTitle: old.title });
  } catch (e) {
    throw new Error(`${both} Reason: ${e.message}`);
  }
  console.log(`Replaced "${old.title}": ${VIDEO_ID} deleted, ${fresh.videoId} scheduled for ${old.publishAt}`);
  for (const t of [].concat(post.instagram || []))
    console.log(instagramQueued(post).includes(t) ? `Instagram ${t.account}: will use the new version.` : `Instagram ${t.account}: already published, still the old version.`);
  console.log("TikTok: replace the video in Buffer separately.");
}

async function main() {
  const { channels } = await poster("/api/channels");
  const want = String(CHANNEL).trim().toLowerCase();
  const ch = channels.find((c) => [c.id, c.handle || "", c.title].some((x) => x.toLowerCase() === want));
  if (!ch) throw new Error(`Channel "${CHANNEL}" is not connected.`);
  const target = { channelId: ch.id, videoId: VIDEO_ID };

  if (ACTION === "edit") {
    const change = {
      ...(TITLE ? { title: TITLE } : {}),
      ...(DESCRIPTION ? { description: DESCRIPTION } : {}),
      ...(TAGS ? { tags: TAGS.split(",").map((t) => t.trim()).filter(Boolean) } : {}),
    };
    const out = await poster("/api/youtube/edit", { ...target, ...change });
    console.log(`Title: ${out.before.title}\n    -> ${out.after.title}`);
    console.log(`Visibility: ${out.after.privacy}; scheduled for: ${out.after.publishAt || "-"}; schedule kept: ${out.scheduleKept}`);
    const found = findPost(VIDEO_ID);
    if (found?.target) {
      Object.assign(found.target, change);
      save(found);
    }
    if (!out.scheduleKept) throw new Error("The video's visibility or schedule changed. Check it in YouTube Studio.");
  } else if (ACTION === "delete") {
    const out = await poster("/api/youtube/delete", { ...target, confirmTitle: CONFIRM_TITLE || "" });
    console.log(`Deleted: ${out.deleted.title} (${out.deleted.privacy}, ${out.deleted.views} views)`);
    const found = findPost(VIDEO_ID);
    if (found) {
      const { post, key } = found;
      // "skipped" tells post.mjs never to upload this post to YouTube again.
      post.results[key] = { ...post.results[key], status: "skipped", reason: "deleted from YouTube through the poster", deletedAt: new Date().toISOString() };
      for (const t of instagramQueued(post)) console.log(`Note: the Instagram post for ${t.account} is still queued.`);
      save(found);
    }
  } else if (ACTION === "replace") {
    await replace(ch.id);
  } else throw new Error(`Unknown action "${ACTION}"`);
}

main().catch((e) => {
  console.error(e.message);
  process.exit(1);
});
