# Reel editing tools

Turns line-by-line talking-head clips into a posted-ready 9:16 reel: best takes, pauses cut, sped up, unmirrored, captions, hook title, name label, "why" card, cleaned-up audio.

## Needs
- ffmpeg (preinstalled in cloud sessions) and `pip install faster-whisper`.
- The cloud environment **test-repo**, which allows huggingface.co, us.aws.cdn.hf.co (speech-to-text model) and drive.google.com, drive.usercontent.google.com (clip downloads).

## Steps
1. **Get the clips.** Ramanan uploads them to a Google Drive folder shared as "anyone with the link" and pastes the link. List the files with `pip install gdown` and `gdown --folder <link>` (this lists ids but its downloads fail through the proxy), then download each with
   `curl -sSL -o NAME.mp4 "https://drive.usercontent.google.com/download?id=ID&export=download&confirm=t"` into a new folder in the scratchpad.
   Chat attachments cap at 30MB, which phone clips usually exceed. The Drive connector can't carry video.
2. **Transcribe:** `HF_HUB_DISABLE_XET=1 python3 -I tools/reel/transcribe.py CLIPS words.json`.
3. **Write the reel config** (`content/reels/<reel>-config.json`, see `reel1-config.json`): for each line, the clip and the start and end of the clean take, in order. Check for false starts ("sorry, take…"): whisper can blur them, so re-transcribe the clip from the real start if a timing looks off, and use `silencedetect` to find where speech starts.
4. **Build:** `python3 -I tools/reel/build.py CONFIG CLIPS words.json OUT`. Check 3 frames (hook, middle, end) and send the mp4 to Ramanan.

## Settings learned on reel 1
- Speed 1.25x. Pauses over 0.4s become jump cuts.
- Front-camera clips are mirrored; `unmirror` (default on) flips them back.
- Audio: the phone already compresses heavily. Keep processing light (`"voice": "highpass=f=80"` or the default). Never use loudnorm or heavy compression: it sounded squashed.
- Captions: 3 words at a time, lower middle (clear of Instagram's buttons). Title box at the top during the hook, then the "why" sentence (written as full lines, max ~40 characters each).
