"""Synthesize sparse original sound cues from plan.beats, replacing model audio.

beats entries: kind, shot_id, offset_seconds; optional duration_seconds,
frequency_hz, amplitude. Supported kinds: low_drum, rising_note,
electronic_tap, signature_low, signature_high, water_pour, metal_lid.
No voices or sampled sounds. Water is filtered noise, metal is additive synthesis.
"""
from __future__ import annotations

import argparse
from array import array
from datetime import datetime, timezone
import hashlib
import math
from pathlib import Path
import random
import re
import sys
import wave

from gudang_assemble import execute, inspect_video, sha256, write_evidence
from gudang_timeline import FPS, load_plan

RATE = 48000
DEFAULTS = {'low_drum': (.42, 76, .23), 'rising_note': (.48, 294, .14),
            'electronic_tap': (.12, 1350, .19), 'signature_low': (.28, 220, .22),
            'signature_high': (.55, 660, .19), 'water_pour': (2.9, 1800, .18),
            'metal_lid': (.30, 960, .065)}


def synthesize(plan, shots, total_frames):
    samples = array('d', [0.0]) * (total_frames * (RATE // FPS))
    by_id = {s['id']: s for s in shots}
    cues = []
    randomizer = random.Random(20261108)
    beats = plan.get('beats')
    if not isinstance(beats, list) or not beats:
        raise ValueError('plan.beats must explicitly specify at least one cue')
    for beat in beats:
        kind = beat['kind']
        if kind not in DEFAULTS:
            raise ValueError(f'Unsupported electronic cue kind: {kind}')
        shot = by_id[str(beat['shot_id'])]
        default_duration, default_frequency, default_gain = DEFAULTS[kind]
        duration = float(beat.get('duration_seconds', default_duration))
        frequency = float(beat.get('frequency_hz', default_frequency))
        gain = float(beat.get('amplitude', default_gain))
        offset = float(beat['offset_seconds'])
        if not all(math.isfinite(v) for v in (duration, frequency, gain, offset)):
            raise ValueError('Cue values must be finite')
        max_duration = 5 if kind == 'water_pour' else 2
        if not (0 < duration <= max_duration and 20 <= frequency <= 8000 and 0 < gain <= .4):
            raise ValueError(f'Cue must have 0–{max_duration}s duration, 20–8000Hz frequency, and amplitude 0–0.4')
        if offset < 0 or offset + duration > shot['target_seconds'] + 1e-9:
            raise ValueError('Cue must fit entirely inside its named shot')
        start = shot['timeline_start_seconds'] + offset
        first, count = round(start*RATE), round(duration*RATE)
        if first+count > len(samples):
            raise ValueError('Cue exceeds timeline')
        cues.append(dict(kind=kind, shot_id=shot['id'], offset_seconds=offset,
                         start_seconds=start, duration_seconds=duration,
                         frequency_hz=frequency, amplitude=gain))
        prior_noise = 0
        water_low = water_soft = water_bass = 0.0
        water_alpha = 1-math.exp(-2*math.pi*frequency/RATE)
        bass_alpha = 1-math.exp(-2*math.pi*90/RATE)
        for n in range(count):
            t = n/RATE
            attack_seconds, release_seconds = (.18, .35) if kind == 'water_pour' else (.008, .035)
            attack, release = min(1, t/attack_seconds), min(1, (duration-t)/release_seconds)
            envelope = (.5-.5*math.cos(math.pi*attack))*(.5-.5*math.cos(math.pi*release))
            if kind == 'low_drum':
                phase = 2*math.pi*(frequency*t+18*.025*(1-math.exp(-t/.025)))
                value = math.sin(phase)*math.exp(-t/.14)
            elif kind == 'electronic_tap':
                noise = randomizer.uniform(-1, 1)
                value = (.65*(noise-prior_noise)*.5+.35*math.sin(2*math.pi*frequency*t))*math.exp(-t/.025)
                prior_noise = noise
            elif kind == 'water_pour':
                # Two low-pass stages soften hiss; subtract slow bass drift.
                # The remaining broad band varies gently like a small stream.
                water_low += water_alpha*(randomizer.uniform(-1, 1)-water_low)
                water_soft += water_alpha*(water_low-water_soft)
                water_bass += bass_alpha*(water_soft-water_bass)
                flow = .72+.14*math.sin(2*math.pi*2.7*t)+.10*math.sin(2*math.pi*6.3*t+.8)
                value = 2.6*(water_soft-water_bass)*flow
            elif kind == 'metal_lid':
                # Brief, inharmonic small-object contact, without low bell modes.
                value = (math.sin(2*math.pi*frequency*t)*math.exp(-t/.075)
                         + .34*math.sin(2*math.pi*frequency*1.63*t)*math.exp(-t/.050)
                         + .18*math.sin(2*math.pi*frequency*2.71*t)*math.exp(-t/.030))
            else:
                value = (math.sin(2*math.pi*frequency*t)+.24*math.sin(2*math.pi*frequency*2.73*t)*math.exp(-t/.1))*math.exp(-t/.25)
            samples[first+n] += value*gain*envelope
    peak = max(map(abs, samples), default=0)
    scale = min(1, .4/peak) if peak else 1
    pcm = array('h')
    peak_pcm = 0
    for value in samples:
        quantized = round(value*scale*32767)
        peak_pcm = max(peak_pcm, abs(quantized))
        pcm.extend((quantized, quantized))
    if sys.byteorder != 'little':
        pcm.byteswap()
    return pcm, cues, {'frames':len(samples), 'rate':RATE, 'channels':2,
                       'peak_dbfs':20*math.log10(peak_pcm/32768) if peak_pcm else None,
                       'gain_applied':scale, 'clipped_samples':0}


def video_frame_signature(path, evidence):
    stdout, _ = execute(['-v','error','-xerror','-i',path,'-map','0:v:0','-an',
                         '-fps_mode','passthrough','-f','framemd5','-'], evidence)
    records = [line.strip() for line in stdout.splitlines() if line.strip() and not line.startswith('#')]
    return {'frames':len(records), 'decoded_frame_records_sha256':
            hashlib.sha256('\n'.join(records).encode('utf8')).hexdigest()}


def build(plan_path, video, output):
    plan_path, video = Path(plan_path).resolve(strict=True), Path(video).resolve(strict=True)
    output = Path(output).resolve()
    wav_path = output.with_suffix('.wav')
    evidence_path = output.with_suffix('.evidence.json')
    targets = [output, wav_path, evidence_path]
    if output.suffix.lower() != '.mp4' or len(set(targets)) != 3:
        raise ValueError('Output must be an MP4')
    if any(p in (plan_path, video) or p.exists() for p in targets):
        raise FileExistsError('Choose new output paths; sources and previous versions are preserved')
    evidence = dict(kind='plan_driven_electronic_score', status='started', commands=[],
                    started_utc=datetime.now(timezone.utc).isoformat(), paid_api_calls=0,
                    external_samples=[], human_laughter=False, human_applause=False,
                    original_audio_used=False, audio_listened=False,
                    plan_sha256=sha256(plan_path), video_sha256=sha256(video),
                    synthesis_script_sha256=sha256(__file__),
                    sound_sources='original procedural synthesis only; no recordings or downloaded samples')
    try:
        plan, shots, frames = load_plan(plan_path)
        info = inspect_video(video, evidence)
        if info['decoded_frames'] != frames or abs(info['decoded_duration_seconds']-frames/FPS) > .001 or info['fps'] != FPS:
            raise ValueError('Input video must exactly match the planned timeline at 24fps')
        pcm, cues, verification = synthesize(plan, shots, frames)
        output.parent.mkdir(parents=True, exist_ok=True)
        with wave.open(str(wav_path), 'wb') as stream:
            stream.setnchannels(2)
            stream.setsampwidth(2)
            stream.setframerate(RATE)
            stream.writeframes(pcm.tobytes())
        evidence.update(cues=cues, audio_verification=verification, total_seconds=frames/FPS,
                        wav_path=str(wav_path), wav_sha256=sha256(wav_path))
        execute(['-v','error','-i',video,'-i',wav_path,'-map','0:v:0','-map','1:a:0',
                 '-c:v','copy','-c:a','aac','-b:a','192k','-t',str(frames/FPS),
                 '-movflags','+faststart',output],evidence)
        result = inspect_video(output,evidence)
        if result['decoded_frames'] != frames or abs(result['decoded_duration_seconds']-frames/FPS)>.001 or not result['has_audio']:
            raise RuntimeError('Scored output failed timeline verification')
        _, log = execute(['-v','info','-xerror','-i',output,'-map','0:a:0','-vn','-af','volumedetect','-f','null','-'],evidence)
        maximum = re.search(r'max_volume:\s*([-\d.]+) dB',log)
        if not maximum or float(maximum[1]) > -1:
            raise RuntimeError('AAC peak check failed')
        original_frames = video_frame_signature(video, evidence)
        scored_frames = video_frame_signature(output, evidence)
        if original_frames != scored_frames or original_frames['frames'] != frames:
            raise RuntimeError('Decoded video frames changed when replacing audio')
        evidence.update(status='complete',verification=result,output=str(output),
                        output_sha256=sha256(output),aac_peak_dbfs=float(maximum[1]),
                        video_frames_unchanged=True,input_frame_signature=original_frames,
                        output_frame_signature=scored_frames)
    except Exception as exc:
        evidence.update(status='failed',error=str(exc))
        raise
    finally:
        evidence['finished_utc']=datetime.now(timezone.utc).isoformat()
        write_evidence(evidence_path,evidence)
    return evidence


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan',required=True)
    parser.add_argument('--video',required=True)
    parser.add_argument('--output',required=True)
    args=parser.parse_args()
    result=build(args.plan,args.video,args.output)
    print(f"Saved {result['total_seconds']:g}s electronic score: {result['output']}; no model audio or human voices")


if __name__ == '__main__':
    main()
