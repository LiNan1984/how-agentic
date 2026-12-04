"""FFmpeg execution, media inspection and evidence helpers for the timeline."""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
import uuid

import imageio_ffmpeg


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def write_evidence(path, evidence):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + '.tmp-' + uuid.uuid4().hex)
    temporary.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    temporary.replace(path)


def execute(arguments, evidence, timeout=240):
    command = [imageio_ffmpeg.get_ffmpeg_exe(), '-hide_banner', '-nostdin', *map(str, arguments)]
    item = {'argv': command, 'started_utc': datetime.now(timezone.utc).isoformat()}
    evidence['commands'].append(item)
    try:
        result = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, timeout=timeout, shell=False)
    except subprocess.TimeoutExpired:
        item['status'] = 'timeout'
        raise RuntimeError('FFmpeg timed out; see evidence for the exact command') from None
    item.update(returncode=result.returncode, finished_utc=datetime.now(timezone.utc).isoformat())
    stdout = result.stdout.decode('utf8', errors='replace')
    stderr = result.stderr.decode('utf8', errors='replace')
    if result.returncode:
        item['stderr_tail'] = stderr[-6000:]
        raise RuntimeError('FFmpeg failed: ' + stderr[-1500:])
    return stdout, stderr


def inspect_video(path, evidence):
    # Fully decode the video; the final progress record reports actual frames/time.
    stdout, stderr = execute(['-v', 'info', '-xerror', '-i', path, '-map', '0:v:0', '-an',
                              '-fps_mode', 'passthrough', '-f', 'null', '-',
                              '-progress', 'pipe:1', '-nostats'], evidence)
    progress = {}
    for line in stdout.splitlines():
        if '=' in line:
            key, value = line.split('=', 1)
            progress[key] = value.strip()
    if progress.get('progress') != 'end':
        raise ValueError('Video decode did not report completion')
    frame_count = int(progress.get('frame', '0'))
    seconds = int(progress.get('out_time_us', '0')) / 1_000_000
    video_line = next((line for line in stderr.splitlines() if 'Stream #' in line and 'Video:' in line), '')
    dimensions = re.search(r'\b(\d{2,5})x(\d{2,5})\b', video_line)
    fps = re.search(r'\b([\d.]+) fps\b', video_line)
    return {'decoded_frames': frame_count, 'decoded_duration_seconds': seconds,
            'width': int(dimensions[1]) if dimensions else None,
            'height': int(dimensions[2]) if dimensions else None,
            'fps': float(fps[1]) if fps else None,
            'has_audio': any('Stream #' in line and 'Audio:' in line for line in stderr.splitlines())}
