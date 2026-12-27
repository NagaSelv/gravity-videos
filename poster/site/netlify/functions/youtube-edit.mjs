// POST /api/youtube/edit { channelId, videoId, title?, description?, tags? }
// Changes only the fields sent; the schedule, visibility and category stay as they are.
import { withVideo, edit } from "../lib/youtube-manage.mjs";

export default (req) => withVideo(req, edit);
export const config = { path: "/api/youtube/edit" };
