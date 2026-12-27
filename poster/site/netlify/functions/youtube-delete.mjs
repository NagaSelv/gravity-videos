// POST /api/youtube/delete { channelId, videoId, confirmTitle } → permanent; confirmTitle must be the exact current title.
import { withVideo, remove } from "../lib/youtube-manage.mjs";

export default (req) => withVideo(req, remove);
export const config = { path: "/api/youtube/delete" };
