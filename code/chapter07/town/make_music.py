"""Render an original 48-second loop using only the Python standard library.

No samples, downloaded songs or external services. Run only to rebuild the
included WAV; normal users only need app.py. Notes and release tails wrap at
the buffer boundary, so the final bar leads back into the first.
"""
from array import array
import json
import math
from pathlib import Path
import sys
import wave

RATE = 24000
BPM = 80
BEAT = 60 / BPM
SECONDS = 48
SIZE = RATE * SECONDS
TAU = math.tau


def build():
    left = array('f', [0]) * SIZE
    right = array('f', [0]) * SIZE

    def note(midi, beat, duration, level, pan=0, voice='pluck'):
        hz = 440 * 2 ** ((midi - 69) / 12)
        start = round(beat * BEAT * RATE)
        count = round(duration * RATE)
        l_gain = math.sqrt((1 - pan) / 2) * level
        r_gain = math.sqrt((1 + pan) / 2) * level
        for i in range(count):
            t = i / RATE
            phase = TAU * hz * t
            end = min(1, max(0, (duration - t) / .18))
            if voice == 'pad':
                env = min(1, t / .6) * min(1, (duration - t) / 1.2)
                value = (math.sin(phase) + .2 * math.sin(phase * 1.0015)) * env
            elif voice == 'bell':
                env = (1 - math.exp(-t / .012)) * math.exp(-t / .85) * end
                value = (math.sin(phase) + .13 * math.sin(phase * 2) * math.exp(-t * 3)) * env
            else:
                env = (1 - math.exp(-t / .009)) * math.exp(-t / .42) * end
                value = (math.sin(phase) + .24 * math.sin(phase * 2) + .07 * math.sin(phase * 3)) * env
            j = (start + i) % SIZE
            left[j] += value * l_gain
            right[j] += value * r_gain

    # Cmaj7, Fmaj7, Am7, G6: an original, unhurried lantern-walk motif.
    chords = [(48, [60, 64, 67, 71]), (41, [60, 64, 65, 69]),
              (45, [60, 64, 67, 69]), (43, [59, 62, 67, 69])]
    motifs = [[(0, 76), (1.5, 79), (3, 74)], [(0.5, 76), (2, 72)],
              [(0, 76), (2, 81), (3, 79)], [(0.5, 74), (2.5, 71)],
              [(0, 72), (1, 76), (2.5, 79)], [(1, 77), (3, 76)],
              [(0.5, 76), (2, 74), (3, 72)], [(1, 74), (2.5, 71)]]
    for bar in range(16):
        base = bar * 4
        bass, chord = chords[bar % 4]
        note(bass, base, 3.4, .045, 0, 'pad')
        for k, pitch in enumerate(chord[:3]):
            note(pitch - 12, base + .04 * k, 3.65, .014, (k - 1) * .25, 'pad')
        for k, offset in enumerate([0, .5, 1.5, 2, 2.5, 3.5]):
            note(chord[[0, 2, 1, 3, 2, 1][k]], base + offset,
                 1.65, .042 if k % 2 else .05, -.22 if k % 2 else .22)
        for offset, pitch in motifs[bar % 8]:
            note(pitch, base + offset, 2.5, .047, .08, 'bell')

    # Circular room reflections preserve release tails at the repeat point.
    dry_l, dry_r = array('f', left), array('f', right)
    for delay, level in [(.19, .12), (.31, .075), (.49, .04)]:
        shift = round(delay * RATE)
        for i in range(SIZE):
            j = (i - shift) % SIZE
            left[i] += dry_r[j] * level
            right[i] += dry_l[j] * level
    dc_l, dc_r = sum(left) / SIZE, sum(right) / SIZE
    peak = max(max(abs(x - dc_l) for x in left), max(abs(x - dc_r) for x in right))
    scale = .62 / peak
    pcm = array('h')
    energy = 0
    for l, r in zip(left, right):
        l, r = (l - dc_l) * scale, (r - dc_r) * scale
        energy += l * l + r * r
        pcm.extend((round(l * 32767), round(r * 32767)))
    if sys.byteorder != 'little':
        pcm.byteswap()
    target = Path(__file__).parent / 'static/audio/lantern-walk.wav'
    target.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(target), 'wb') as output:
        output.setparams((2, 2, RATE, SIZE, 'NONE', 'not compressed'))
        output.writeframes(pcm.tobytes())
    seam = max(abs(left[-1] - left[0]), abs(right[-1] - right[0])) * scale
    report = {'title': '灯下散步', 'duration_seconds': SECONDS, 'bpm': BPM,
              'sample_rate': RATE, 'channels': 2, 'peak': .62,
              'rms_dbfs': round(10 * math.log10(energy / (SIZE * 2)), 2),
              'loop_boundary_step': seam, 'bytes': target.stat().st_size,
              'source': 'original score and additive synthesis in make_music.py'}
    assert seam < .04, report
    (target.parent / 'lantern-walk.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), 'utf8')
    print(json.dumps(report, ensure_ascii=False))


if __name__ == '__main__':
    build()
