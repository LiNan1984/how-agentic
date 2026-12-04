"""Render a plan-defined, silent timeline without implicit holds or source padding."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
import uuid

from gudang_assemble import execute, inspect_video, sha256, write_evidence

from gudang_resources import resolve_media

FPS = 24


def frame_count(value, name):
    try:
        frames = Decimal(str(value)) * FPS
        if not frames.is_finite() or frames != frames.to_integral_value():
            raise ValueError(f'{name} must specify a whole number of 24 fps frames')
        return int(frames)
    except InvalidOperation:
        raise ValueError(f'{name} must be a finite number') from None


def load_plan(path):
    path = Path(path).resolve(strict=True)
    plan = json.loads(path.read_text(encoding='utf-8-sig'))
    shots = plan.get('shots')
    if not isinstance(shots, list) or not shots:
        raise ValueError('plan.shots must be a nonempty list')
    result, ids = [], set()
    cursor = 0
    for shot in shots:
        shot_id = str(shot['id'])
        if not shot_id or shot_id in ids:
            raise ValueError('Shot ids must be nonempty and unique')
        ids.add(shot_id)
        count = frame_count(shot['target_seconds'], 'target_seconds')
        if not FPS <= count <= 15 * FPS:
            raise ValueError('Each target_seconds must be between 1 and 15 seconds')
        start = frame_count(shot.get('source_in_seconds', 0), 'source_in_seconds')
        if start < 0:
            raise ValueError('source_in_seconds must be nonnegative')
        mode = shot.get('editorial_mode', 'forward')
        if mode not in ('forward', 'pingpong'):
            raise ValueError('editorial_mode must be forward or pingpong')
        window = count
        if mode == 'pingpong':
            if len(result) != 2:
                raise ValueError('pingpong is restricted to the third shot')
            if start != 0:
                raise ValueError('pingpong must reuse the beginning of the third source (source_in_seconds=0)')
            window = frame_count(shot['source_window_seconds'], 'source_window_seconds')
            if window * 2 != count:
                raise ValueError('pingpong source_window_seconds must equal target_seconds / 2')
        elif 'source_window_seconds' in shot:
            if frame_count(shot['source_window_seconds'], 'source_window_seconds') != count:
                raise ValueError('forward source_window_seconds, if supplied, must equal target_seconds')
        source = resolve_media(path.parent, shot['source_path'])
        result.append(dict(id=shot_id, source_path=str(source), target_frames=count,
                           target_seconds=count/FPS, source_in_frames=start,
                           source_in_seconds=start/FPS, source_window_frames=window,
                           source_window_seconds=window/FPS, editorial_mode=mode,
                           timeline_start_frame=cursor, timeline_start_seconds=cursor/FPS,
                           pingpong_endpoint_policy='forward followed by reversed same frames; turnaround and start endpoints each appear twice' if mode == 'pingpong' else None))
        cursor += count
    return plan, result, cursor


def verify(info, frames):
    if (info['decoded_frames'] != frames or
            abs(info['decoded_duration_seconds'] - frames/FPS) > .001 or
            (info['width'], info['height'], info['fps']) != (1280, 720, FPS) or info['has_audio']):
        raise RuntimeError(f'Expected {frames} frames, {frames/FPS:g} seconds, 720p/24fps, no audio; got {info}')


def render(plan_path, output, evidence_path):
    plan_path = Path(plan_path).resolve(strict=True)
    output, evidence_path = Path(output).resolve(), Path(evidence_path).resolve()
    if len({plan_path, output, evidence_path}) != 3:
        raise ValueError('Plan, output and evidence must have distinct paths')
    if output.exists() or evidence_path.exists():
        raise FileExistsError('Use new output and evidence paths')
    if output.suffix.lower() != '.mp4':
        raise ValueError('Output must be an MP4')
    evidence = dict(kind='plan_defined_local_timeline', status='started', commands=[],
                    started_utc=datetime.now(timezone.utc).isoformat(), plan_path=str(plan_path),
                    plan_sha256=sha256(plan_path), paid_api_calls=0, audio_policy='model audio excluded',
                    video_watched=False, audio_listened=False, no_implicit_freeze=True)
    try:
        _, shots, total = load_plan(plan_path)
        sources = {Path(s['source_path']) for s in shots}
        if output in sources or evidence_path in sources:
            raise ValueError('Output/evidence cannot overwrite source media')
        evidence.update(shots=shots, total_frames=total, total_seconds=total/FPS)
        # Decode and validate every input range BEFORE making any edited shot.
        infos = {}
        for shot in shots:
            source = shot['source_path']
            if source not in infos:
                infos[source] = dict(**inspect_video(source, evidence), sha256=sha256(source))
            shot['source'] = infos[source]
            endpoint = (shot['source_in_frames'] + shot['source_window_frames']) / FPS
            if endpoint > shot['source']['decoded_duration_seconds'] + .000001:
                raise ValueError(f"Shot {shot['id']}: source range ends at {endpoint:g}s, available {shot['source']['decoded_duration_seconds']:g}s; padding/freezing forbidden")
        output.parent.mkdir(parents=True, exist_ok=True)
        work = output.parent / (output.stem + '.parts-' + uuid.uuid4().hex[:8])
        work.mkdir()
        evidence['retained_intermediates'] = str(work)
        write_evidence(evidence_path, evidence)
        parts = []
        for i, shot in enumerate(shots):
            part = work / f'shot-{i:03}.mp4'
            start = shot['source_in_frames']
            end = start + shot['source_window_frames']
            base = (f'[0:v:0]setpts=PTS-STARTPTS,fps=24:eof_action=pass,'
                    f'trim=start_frame={start}:end_frame={end},setpts=N/(24*TB),'
                    'scale=1280:720:force_original_aspect_ratio=decrease,'
                    'pad=1280:720:(ow-iw)/2:(oh-ih)/2,setsar=1')
            if shot['editorial_mode'] == 'pingpong':
                graph = base + ',split=2[f][r];[r]reverse,setpts=N/(24*TB)[back];[f][back]concat=n=2:v=1:a=0[out]'
            else:
                graph = base + '[out]'
            execute(['-v', 'error', '-i', shot['source_path'], '-filter_complex', graph,
                     '-map', '[out]', '-an', '-c:v', 'libx264', '-preset', 'fast', '-crf', '20',
                     '-pix_fmt', 'yuv420p', '-fps_mode', 'passthrough', part], evidence)
            info = inspect_video(part, evidence)
            verify(info, shot['target_frames'])
            shot['rendered'] = dict(path=str(part), sha256=sha256(part), **info)
            parts.append(part)
            write_evidence(evidence_path, evidence)
        listing = work / 'concat.txt'
        listing.write_text(''.join(f"file '{p.name}'\n" for p in parts), encoding='utf8')
        execute(['-v', 'error', '-f', 'concat', '-safe', '1', '-i', listing,
                 '-map', '0:v:0', '-an', '-c:v', 'copy', '-movflags', '+faststart', output], evidence)
        info = inspect_video(output, evidence)
        verify(info, total)
        evidence.update(status='complete', output=str(output), output_sha256=sha256(output), verification=info)
    except Exception as exc:
        evidence.update(status='failed', error=str(exc))
        raise
    finally:
        evidence['finished_utc'] = datetime.now(timezone.utc).isoformat()
        write_evidence(evidence_path, evidence)
    return evidence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--evidence', required=True)
    args = parser.parse_args()
    evidence = render(args.plan, args.output, args.evidence)
    print(json.dumps({k: evidence[k] for k in ('status', 'output', 'total_seconds', 'total_frames')}, ensure_ascii=False))


if __name__ == '__main__':
    main()
