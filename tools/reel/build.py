# Cut a talking-head reel from line-by-line clips, per a reel config (see README.md).
# Usage: python3 -I build.py CONFIG_JSON CLIPS_DIR WORDS_JSON OUT_DIR
import json, re, subprocess, sys, os

cfg_path, clips, words_json, out = sys.argv[1:5]
C = json.load(open(cfg_path))
W = json.load(open(words_json))
NAME = C['name']
SPEED = C.get('speed', 1.25)
WHY_SECS = C.get('why_secs', 9.0)
HFLIP = 'hflip,' if C.get('unmirror', True) else ''  # front-camera clips come out mirrored
# light voice clean-up: cut rumble, a touch of clarity, gentle compression. Heavier settings sounded squashed.
VOICE = C.get('voice', 'highpass=f=80,equalizer=f=3000:t=q:w=1:g=2,acompressor=threshold=-20dB:ratio=2:attack=20:release=200:makeup=2')
PAD, MIN_GAP = 0.12, 0.40  # silences longer than MIN_GAP shrink to 2*PAD (jump cut)

def silences(f):
    err = subprocess.run(['ffmpeg', '-i', f, '-af', 'silencedetect=n=-35dB:d=0.3', '-f', 'null', '-'],
                         capture_output=True, text=True).stderr
    s = [float(x) for x in re.findall(r'silence_start: ([\d.]+)', err)]
    e = [float(x) for x in re.findall(r'silence_end: ([\d.]+)', err)]
    return list(zip(s, e))

def subranges(f, a, b):
    rs, cur = [], a
    for s, e in silences(f):
        if s > a and e < b and e - s > MIN_GAP:
            rs.append((cur, s + PAD)); cur = e - PAD
    rs.append((cur, b))
    return rs

def fmt(t):
    h, m = divmod(t, 3600); m, s = divmod(m, 60)
    return f'{int(h)}:{int(m):02d}:{s:05.2f}'

os.makedirs(out, exist_ok=True)
parts, caps, t0, hook_end = [], [], 0.0, None
for n, a, b in C['segments']:
    f = os.path.join(clips, n)
    subs, offs = subranges(f, a, b), []
    for i, (s, e) in enumerate(subs):
        p = os.path.join(out, f'part_{len(parts):03d}.mp4'); d = e - s
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{s}', '-i', f, '-t', f'{d}',
            '-vf', f'{HFLIP}scale=1080:1920,setsar=1,fps=30', '-af', f'aresample=48000,afade=t=in:d=0.015,afade=t=out:st={d-0.015}:d=0.015',
            '-c:v', 'libx264', '-crf', '16', '-preset', 'veryfast', '-c:a', 'aac', '-b:a', '192k', p], check=True)
        parts.append(p); offs.append(t0); t0 += d
    def where(t):  # source time -> output time; times inside a cut gap snap to the next kept range
        for (s, e), o in zip(subs, offs):
            if t < e: return o + max(t - s, 0)
        return t0
    ws_in = [w for w in W[n] if w[1] > a + 0.05 and w[0] < b - 0.05]
    for k, (ws, we, w) in enumerate(ws_in):
        caps.append([where(ws), where(we), w.strip(), k == len(ws_in) - 1])
    if hook_end is None: hook_end = t0

# merge whisper's split tokens ("co" + "-founder") and apply spelling fixes
fixed = []
for c in caps:
    if c[2].startswith('-') and fixed: fixed[-1][2] += c[2]; fixed[-1][1] = c[1]
    else: fixed.append(c)
for c in fixed:
    for k, v in C.get('fixes', {}).items(): c[2] = c[2].replace(k, v)

# short caption lines: max 3 words, break after punctuation and at clip boundaries
chunks, cur = [], []
for c in fixed:
    cur.append(c)
    if len(cur) == 3 or c[3] or re.search(r'[.,?!]$', c[2]): chunks.append(cur); cur = []
if cur: chunks.append(cur)
ass = ['[Script Info]', 'PlayResX: 1080', 'PlayResY: 1920', 'ScriptType: v4.00+', '',
       '[V4+ Styles]', 'Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding',
       'Style: Cap,Inter ExtraBold,76,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,0,0,0,0,100,100,0,0,1,6,2,2,90,90,620,1',
       'Style: Why,Inter ExtraBold,44,&H00000000,&H00000000,&H00FFFFFF,&H00FFFFFF,0,0,0,0,100,100,0,0,3,16,0,8,40,40,250,1',
       'Style: Label,Inter SemiBold,42,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,0,0,0,0,100,100,0,0,1,4,1,8,90,90,470,1',
       'Style: Title,Inter ExtraBold,66,&H00000000,&H00000000,&H00FFFFFF,&H00FFFFFF,0,0,0,0,100,100,0,0,3,18,0,8,90,90,300,1',
       '', '[Events]', 'Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text']
if C.get('title'): ass.append(f"Dialogue: 1,{fmt(0)},{fmt(hook_end)},Title,,0,0,0,,{C['title']}")
if C.get('label'): ass.append(f"Dialogue: 1,{fmt(0)},{fmt(hook_end)},Label,,0,0,0,,{C['label']}")
if C.get('why'): ass.append(f"Dialogue: 1,{fmt(hook_end)},{fmt(hook_end + WHY_SECS)},Why,,0,0,0,,{C['why']}")
for i, ch in enumerate(chunks):
    st = ch[0][0]; en = chunks[i + 1][0][0] if i + 1 < len(chunks) else ch[-1][1] + 0.3
    en = min(en, ch[-1][1] + 0.6)
    ass.append(f"Dialogue: 0,{fmt(st)},{fmt(en)},Cap,,0,0,0,,{' '.join(c[2] for c in ch).rstrip('.,!')}")
ass_path = os.path.join(out, f'{NAME}.ass')
open(ass_path, 'w').write('\n'.join(ass) + '\n')
lst = os.path.join(out, f'{NAME}_list.txt')
open(lst, 'w').write(''.join(f"file '{p}'\n" for p in parts))
final = os.path.join(out, f'{NAME}.mp4')
# captions are timed on the original timeline, so burn them in before speeding up
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', lst,
    '-vf', f'subtitles={ass_path},setpts=PTS/{SPEED},fps=30', '-af', f'atempo={SPEED},{VOICE}',
    '-c:v', 'libx264', '-crf', '19', '-preset', 'medium', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k', '-ar', '48000',
    '-movflags', '+faststart', final], check=True)
# plain gain to -14 LUFS plus a peak limiter: louder without squashing (loudnorm squashed it)
lufs = float(re.findall(r'I:\s+(-?[\d.]+) LUFS', subprocess.run(['ffmpeg', '-i', final, '-af', 'ebur128', '-f', 'null', '-'], capture_output=True, text=True).stderr)[-1])
tmp = final + '.tmp.mp4'
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', final, '-c:v', 'copy', '-af', f'volume={-14 - lufs:.2f}dB,alimiter=limit=0.89:attack=5:release=50',
    '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-movflags', '+faststart', tmp], check=True)
os.replace(tmp, final)
for p in parts: os.remove(p)
dur = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', final], capture_output=True, text=True).stdout)
assert abs(t0 / SPEED - dur) < 0.5, 'duration mismatch'
print(f'{final} {dur:.1f}s at {SPEED}x, {len(chunks)} captions')
