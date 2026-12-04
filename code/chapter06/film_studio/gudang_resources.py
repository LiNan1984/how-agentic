"""Resolve user-created media beside its plan, or original media in the resource pack."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from materials import resource_path

ORIGINAL_MEDIA = {
    's01-video-v1.mp4', 's02-pour-video-v2.mp4', 's03-video-v1.mp4',
    's04-cup-video-v2.mp4', 'reveal-pilot-v1.mp4',
    'character-concept-v1.png', 's01-keyframe-v1.png', 's02-keyframe-v1.png',
    's02-pour-keyframe-v2.png', 'reveal-after-v1.png',
}


def resolve_media(plan_dir, name):
    local = (Path(plan_dir) / name).resolve()
    if local.is_file():
        return local
    if str(name) in ORIGINAL_MEDIA:
        return resource_path('chapter06/film_studio/examples/gudang/' + str(name))
    raise FileNotFoundError(f'未找到计划中的素材：{local}')
