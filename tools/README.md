# Daily High Score Challenge video pipeline

```
pip install pillow --break-system-packages   # if missing; ffmpeg must be installed
python3 tools/make_video.py RECORDING.mp4 "25 NOV 2026" caps.json videos/2026-11-25-hsc.mp4 /tmp/work
```

- Input: the developer's phone recording of a High Score Challenge try (1080 x 2400, game music + sound effects).
- Output: 1080 x 1920, recording length + 8 s: opening card (first 3 s), captioned try, results held 4 s, closing card 4 s.
- caps.json: `[{"s": 3.0, "e": 7.6, "text": "Line one|Line with *gold* words"}]`, times in the recording's timeline.
  Example: tools/example-caps-2026-11-24.json.
- **Music (from 25 Nov 2026):** the game's own track (Tunetank via Pixabay) gets YouTube Content ID claims
  (SourceAudio), so until the claim is released every video uses our own composition instead:
  `--music tools/assets/gravity-arcade.m4a` (made by `tools/compose_music.py`, 2:40, loops if needed).
  Recording with the game's music still in it: `--music …` alone (the recording's audio is dropped).
  Recording with music OFF, sound effects ON: `--music … --sfx` (sound effects mixed over the new music).
- Hook opening and speed ramps (standard from 5 Dec 2026, all channels): `--hook hook.json --speed speed.json`.
  hook.json: `{"t": 40.0, "text": "ONE WORD FOR THE|+300 BONUS...", "sub": "CAN YOU SEE IT?", "emoji": "😭", "find": "1 WORD TO FIND", "dur": 3.0}`
  (the play screen at recording time t, best-drop line ringed, a speech bubble; replaces the title card).
  speed.json: `[[28.5, 51.5, 3], [61, 81.5, 4]]` (recording-time stretches played fast with a ">> FAST" badge;
  keep ~1 s normal speed before each drop). Captions and hook t stay in recording time. Example: videos/2026-12-05-hsc.*.json.
- Assets: Bungee and Poppins Bold (OFL), the title frame (icon crop), music-tail.m4a (the game's own music, from the trailer).
- Publish from `https://raw.githubusercontent.com/NagaSelv/gravity-videos/main/videos/<file>`.
