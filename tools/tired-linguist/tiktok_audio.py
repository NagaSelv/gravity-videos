"""TikTok copy of a Tired Linguist video: audio mastered to -14 LUFS / -1.5 dBTP (two-pass loudnorm),
video stream copied. Our mix sits near -24 LUFS; TikTok's mobile app boosts it to ~-14 and its limiter
crunches the music, so TikTok gets a pre-mastered copy.  python3 tiktok_audio.py dayNN_<game>.mp4 [out.mp4]
Default output: same folder, dayNN_<game>_tiktok.mp4."""
import json, re, subprocess, sys

src = sys.argv[1]
out = sys.argv[2] if len(sys.argv) > 2 else src.replace('.mp4', '_tiktok.mp4')
TARGET = 'I=-14:TP=-1.5:LRA=11'
r = subprocess.run(['ffmpeg', '-hide_banner', '-i', src, '-af', f'loudnorm={TARGET}:print_format=json', '-f', 'null', '-'],
                   capture_output=True, text=True)
m = json.loads(re.findall(r'\{[^{}]*\}', r.stderr)[-1])
af = (f"loudnorm={TARGET}:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
      f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', src, '-c:v', 'copy', '-af', af, '-ar', '48000', '-c:a', 'aac', '-b:a', '192k',
                '-movflags', '+faststart', out], check=True)
print(out, 'measured', m['input_i'], 'LUFS ->', TARGET)
