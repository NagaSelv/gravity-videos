// Edit or delete one video on a connected channel. Shared by /api/youtube/edit and /api/youtube/delete.
import { json, requireOwnerOrKey } from "./session.mjs";
import { accessTokenFor, channelsStore, canEdit } from "./google.mjs";

const API = "https://www.googleapis.com/youtube/v3/videos";

async function youtube(url, token, init = {}) {
  const res = await fetch(url, { ...init, headers: { authorization: `Bearer ${token}`, "content-type": "application/json" } });
  if (res.status === 204) return {};
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data?.error?.message || `YouTube ${res.status}`);
  return data;
}

const view = (v) => ({
  title: v.snippet.title, description: v.snippet.description || "", tags: v.snippet.tags || [],
  privacy: v.status?.privacyStatus, publishAt: v.status?.publishAt || null,
  views: +v.statistics?.viewCount || 0, comments: +v.statistics?.commentCount || 0,
});

export function checkFields({ title, description, tags }) {
  if (title === undefined && description === undefined && tags === undefined) return "Nothing to change: send a title, description or tags.";
  if (title !== undefined && (typeof title !== "string" || !title.trim() || [...title].length > 100)) return "The title must be 1 to 100 characters.";
  if (description !== undefined && (typeof description !== "string" || Buffer.byteLength(description) > 5000)) return "The description must be under 5,000 bytes.";
  if (tags !== undefined && !(Array.isArray(tags) && tags.every((t) => typeof t === "string"))) return "Tags must be a list of words.";
  if (/[<>]/.test(`${title || ""}${description || ""}`)) return "YouTube doesn't allow < or > in titles and descriptions.";
  return null;
}

/** Checks the request, finds the video on that channel, then runs `act`. */
export async function withVideo(req, act) {
  if (req.method !== "POST") return json({ error: "method_not_allowed" }, 405);
  const denied = requireOwnerOrKey(req);
  if (denied) return denied;
  const body = await req.json().catch(() => ({}));
  const { channelId, videoId } = body;
  if (!channelId || !/^[\w-]{11}$/.test(videoId || "")) return json({ error: "bad_request", message: "channelId and videoId are required" }, 400);
  const ch = await channelsStore().get(channelId, { type: "json" });
  if (!ch) return json({ error: "unknown_channel", message: "This channel isn't connected." }, 404);
  if (!canEdit(ch)) return json({ error: "needs_permission", message: `Connect ${ch.title} again on the dashboard to allow editing and deleting.` }, 403);
  try {
    const token = await accessTokenFor(channelId);
    const read = async () => (await youtube(`${API}?part=snippet,status,statistics&id=${videoId}`, token)).items?.[0];
    const video = await read();
    if (!video || video.snippet.channelId !== channelId) return json({ error: "not_found", message: `That video isn't on ${ch.title}.` }, 404);
    return await act({ body, token, video, read, videoId });
  } catch (e) {
    return json({ error: "youtube_error", message: e.message }, 502);
  }
}

export async function edit({ body, token, video, read, videoId }) {
  const problem = checkFields(body);
  if (problem) return json({ error: "bad_request", message: problem }, 400);
  // YouTube clears any snippet field that is left out, so send the current ones back.
  const s = video.snippet;
  const snippet = { title: body.title ?? s.title, description: body.description ?? s.description ?? "", tags: body.tags ?? s.tags ?? [], categoryId: s.categoryId };
  for (const k of ["defaultLanguage", "defaultAudioLanguage"]) if (s[k]) snippet[k] = s[k];
  const before = view(video);
  await youtube(`${API}?part=snippet`, token, { method: "PUT", body: JSON.stringify({ id: videoId, snippet }) });
  const after = view(await read());
  return json({ ok: true, videoId, before, after, scheduleKept: before.publishAt === after.publishAt && before.privacy === after.privacy });
}

// Deleting can't be undone, so the caller must send the video's exact current title.
// A wrong or missing title deletes nothing and returns what the video is.
export async function remove({ body, token, video, videoId }) {
  const v = view(video);
  if (body.confirmTitle !== v.title)
    return json({ error: "confirm_title", message: `Nothing deleted. This video is "${v.title}" (${v.privacy}, ${v.views} views, ${v.comments} comments). Send that exact title to delete it.`, video: v }, 409);
  await youtube(`${API}?id=${videoId}`, token, { method: "DELETE" });
  return json({ ok: true, videoId, deleted: v });
}
