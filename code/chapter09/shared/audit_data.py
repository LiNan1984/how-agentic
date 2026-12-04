"""Audit the pinned food-serving subset before training; no task-success claims."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image, ImageDraw
from torchcodec.decoders import VideoDecoder


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', required=True)
    p.add_argument('--selection', help='Optional exported episode metadata; otherwise read the pinned dataset metadata')
    p.add_argument('--output', required=True)
    args = p.parse_args()
    root, out = Path(args.root), Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    if args.selection:
        episodes = json.loads(Path(args.selection).read_text(encoding='utf-8-sig'))
    else:
        # Select this task before converting Arrow rows to Python objects.
        # The source metadata also contains statistics for many unrelated tasks.
        camera = 'videos/observation.images.cam_high'
        columns = ['episode_index', 'length', 'data/chunk_index', 'data/file_index',
                   camera+'/chunk_index', camera+'/file_index', camera+'/from_timestamp']
        metadata = pd.read_parquet(root / 'meta/episodes/chunk-000/file-000.parquet',
                                   columns=columns,
                                   filters=[('episode_index', '>=', 13200), ('episode_index', '<=', 13749)])
        episodes = metadata.sort_values('episode_index').to_dict('records')
    # These episode IDs belong to place_burger_fries only at the pinned revision.
    assert sorted(int(e['episode_index']) for e in episodes) == list(range(13200, 13750))
    files = sorted({f"data/chunk-{e['data/chunk_index']:03d}/file-{e['data/file_index']:03d}.parquet" for e in episodes})
    ids = [int(e['episode_index']) for e in episodes]
    columns = ['episode_index', 'frame_index', 'timestamp', 'action', 'observation.state']
    data = pd.concat([pd.read_parquet(root / name, columns=columns,
                                    filters=[('episode_index', 'in', ids)])
                      for name in files], ignore_index=True)
    assert len(ids) == len(set(ids)) == 550
    assert len(data) == sum(e['length'] for e in episodes)
    hashes = {}
    lengths = []
    for episode_id, group in data.groupby('episode_index'):
        group = group.sort_values('frame_index')
        assert np.array_equal(group.frame_index.to_numpy(), np.arange(len(group)))
        assert np.allclose(group.timestamp, np.arange(len(group)) / 30, atol=1e-5)
        a, s = np.stack(group.action), np.stack(group['observation.state'])
        assert a.shape == s.shape == (len(group), 14)
        assert np.isfinite(a).all() and np.isfinite(s).all()
        key = hashlib.sha256(a.tobytes() + s.tobytes()).hexdigest()
        hashes.setdefault(key, []).append(int(episode_id))
        lengths.append(len(group))

    # Use exact integer frame indices, not float-based floor seeking at boundaries.
    # The latter can accidentally show the preceding episode's last frame.
    selected = [0, 24, 49, 50, 100, 200, 300, 400, 549]
    sheet = Image.new('RGB', (960, 810), 'white')
    decoders = {}
    draw = ImageDraw.Draw(sheet)
    for tile, offset in enumerate(selected):
        e = episodes[offset]
        key = 'videos/observation.images.cam_high'
        path = root / f"{key}/chunk-{e[key+'/chunk_index']:03d}/file-{e[key+'/file_index']:03d}.mp4"
        if path not in decoders:
            decoders[path] = VideoDecoder(str(path), num_ffmpeg_threads=2)
        index = round(e[key+'/from_timestamp'] * 30)
        frame = decoders[path][index]
        picture = Image.fromarray(frame.permute(1, 2, 0).numpy()).resize((320, 240))
        x, y = (tile % 3) * 320, (tile // 3) * 270
        sheet.paste(picture, (x, y + 30))
        draw.text((x + 8, y + 8), f"Episode {e['episode_index']} / frame 0", fill='black')
    sheet.save(out / 'initial-scenes.jpg', quality=95)

    # Stable grouped split. Exact duplicate trajectories cannot cross boundaries.
    # Source metadata does not expose seed/layout IDs: do not call this a layout-disjoint split.
    keys = sorted(hashes)
    np.random.default_rng(20261128).shuffle(keys)
    n = len(keys)
    splits = {}
    for name, group_keys in [('train', keys[:int(n*.8)]),
                             ('validation', keys[int(n*.8):int(n*.9)]),
                             ('test', keys[int(n*.9):])]:
        splits[name] = sorted(i for key in group_keys for i in hashes[key])
    train = data[data.episode_index.isin(splits['train'])]
    stats = {}
    for key in ['observation.state', 'action']:
        values = np.stack(train[key]).astype(np.float64)
        stats[key] = {'mean': values.mean(0).tolist(), 'std': values.std(0).tolist(),
                      'min': values.min(0).tolist(), 'max': values.max(0).tolist(),
                      'count': [len(values)]}
    (out / 'split.json').write_text(json.dumps(splits, indent=2))
    (out / 'train-stats.json').write_text(json.dumps(stats, indent=2))
    report = {
        'dataset': 'lerobot/robotwin_unified',
        'revision': '1287871839fae2296bc27b88a5457c3e1eba8e1f',
        'task': 'place_burger_fries', 'episodes': len(ids), 'frames': len(data),
        'state_dim': 14, 'action_dim': 14, 'encoded_fps': 30,
        'unique_exact_trajectories': len(hashes), 'finite_values': True,
        'episode_length_range': [min(lengths), max(lengths)],
        'split_seed': 20261128, 'split_counts': {k: len(v) for k,v in splits.items()},
        'stats_source': 'training episodes only',
        'source_control': 'Dataset video timestamps use 30 fps; this task collected an observation every 15 physics ticks at 250 Hz.',
        'limitations': ['The native simulation adapter holds each target for 15 physics ticks; it is not the official TOPP evaluation runner.',
                       'No source seed/layout IDs; split is episode-disjoint, not proven layout-disjoint.',
                       'Offline action validation does not measure closed-loop task success.'],
    }
    (out / 'audit.json').write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2), flush=True)


if __name__ == '__main__':
    main()
