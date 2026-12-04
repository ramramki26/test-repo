# Transcribe every .mp4 in a folder with word timings.
# Usage: HF_HUB_DISABLE_XET=1 python3 -I transcribe.py CLIPS_DIR OUT_WORDS_JSON
# Needs: pip install faster-whisper; network access to huggingface.co and us.aws.cdn.hf.co.
import sys, json, glob, os, subprocess
import numpy as np
from faster_whisper import WhisperModel

def load(f):  # decode with ffmpeg: faster-whisper's own decoder breaks on the installed PyAV
    return np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', f, '-ac', '1', '-ar', '16000', '-f', 'f32le', '-'],
                                        capture_output=True, check=True).stdout, np.float32)

m = WhisperModel('small.en', compute_type='int8')
out = {}
for f in sorted(glob.glob(os.path.join(sys.argv[1], '*.mp4'))):
    segs, _ = m.transcribe(load(f), word_timestamps=True, beam_size=5)
    words = [(w.start, w.end, w.word) for s in segs for w in s.words]
    out[os.path.basename(f)] = words
    print(os.path.basename(f), '|', ''.join(w[2] for w in words).strip())
json.dump(out, open(sys.argv[2], 'w'))
