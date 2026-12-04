"""Read the owned film; validate a small model edit before exporting a new plan."""
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path

from chat import parse_object, save

CHAPTER = Path(__file__).resolve().parents[1]
import sys
sys.path.insert(0, str(CHAPTER / 'film_studio'))
from gudang_resources import resolve_media

SOURCE = CHAPTER / 'film_studio/examples/gudang/timing-plan-sound-v3.json'
CUE_DURATION = {'low_drum': .42, 'rising_note': .48, 'electronic_tap': .12,
                'signature_low': .28, 'signature_high': .55,
                'water_pour': 2.9, 'metal_lid': .30}
PATCH_SCHEMA = '''最后只返回 JSON 对象：
{"status":"ready 或 conflict","reason":"判断依据与修改说明",
 "wait_seconds":2,"wait_cues":[
 {"kind":"low_drum","offset_seconds":0.3,"duration_seconds":0.42},
 {"kind":"rising_note","offset_seconds":1.3,"duration_seconds":0.48}]}
ready 时必须给出实际方案数值，不要照抄示例。wait_cues 按原顺序保留等待段两种声音，
可调整时间与长度；其他镜头、素材、动作、声音保持原样。不能满足约束则 status=conflict，说明冲突。'''


def load_material():
    plan = json.loads(SOURCE.read_text(encoding='utf8'))
    # Check the original media before any paid model request.
    for shot in plan['shots']:
        resolve_media(SOURCE.parent, shot['source_path'])
        for name in shot.get('reference_images', []):
            resolve_media(SOURCE.parent, name)
    return plan, {'title': plan['title'], 'fps': plan['fps'],
        'total_seconds': plan['total_seconds'],
        'shots': [{k: s[k] for k in ('id', 'title', 'target_seconds', 'action', 'editorial_mode')}
                  for s in plan['shots']], 'beats': deepcopy(plan['beats'])}


def number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError('Expected a finite numeric value')
    return value


def build_plan(original, patch, constraints):
    if patch.get('status') != 'ready' or not isinstance(patch.get('reason'), str) or not patch['reason'].strip():
        raise ValueError('A ready proposal with reasons is required')
    wait = number(patch['wait_seconds'])
    frames = wait * 24
    # Pingpong uses two equal, whole-frame halves.
    if frames != int(frames):
        raise ValueError('Waiting duration must use whole frames')
    if int(frames) % 2 or not constraints['min_wait_seconds'] <= wait <= 3:
        raise ValueError('Waiting duration violates the permitted interval/frame boundary')
    total = sum(s['target_seconds'] for s in original['shots'] if s['id'] != 's03') + wait
    if total > constraints['max_total_seconds']:
        raise ValueError('Total duration exceeds the confirmed limit')
    cues = patch['wait_cues']
    old_cues = [b for b in original['beats'] if b['shot_id'] == 's03']
    if not isinstance(cues, list) or [b.get('kind') for b in cues] != [b['kind'] for b in old_cues]:
        raise ValueError('Keep the existing waiting cues and their order')
    plan = deepcopy(original)
    new_cues = []
    for old, changed in zip(old_cues, cues):
        if set(changed) != {'kind', 'offset_seconds', 'duration_seconds'}:
            raise ValueError('Only waiting cue position and length can change')
        cue = dict(old, offset_seconds=number(changed['offset_seconds']),
                   duration_seconds=number(changed['duration_seconds']))
        new_cues.append(cue)
    iterator = iter(new_cues)
    plan['beats'] = [next(iterator) if b['shot_id'] == 's03' else b for b in plan['beats']]
    cursor = 0
    for shot in plan['shots']:
        if shot['id'] == 's03':
            shot.update(target_seconds=wait, seconds=wait, source_window_seconds=wait/2,
                duration_reason=patch['reason'],
                action=f'复用源片前 {wait/2:g} 秒并反放一次，保持餐罩关闭，总长 {wait:g} 秒。',
                video_prompt='仅使用现有素材作往返剪辑，不提交视频生成请求。')
        shot['timeline_start_seconds'] = cursor
        cursor += shot['target_seconds']
        # Exported plan remains usable outside the source material directory.
        for key in ('source_path',):
            shot[key] = str(resolve_media(SOURCE.parent, shot[key]))
        if 'reference_images' in shot:
            shot['reference_images'] = [str(resolve_media(SOURCE.parent, x)) for x in shot['reference_images']]
    by_id = {s['id']: s for s in plan['shots']}
    for cue in plan['beats']:
        offset, duration = number(cue['offset_seconds']), number(cue.get('duration_seconds', CUE_DURATION[cue['kind']]))
        maximum = 5 if cue['kind'] == 'water_pour' else 2
        if offset < 0 or not 0 < duration <= maximum or offset + duration > by_id[cue['shot_id']]['target_seconds'] + 1e-9:
            raise ValueError('A sound cue extends outside its shot')
    plan.update(title='咕铛的厨房：后期修改候选', version='learner-edit-candidate',
        total_seconds=cursor, total_frames=round(cursor*24),
        coordination_status='awaiting_human_confirmation', api_review_approved=False,
        video_accepted=False, coordination_note='文字方案通过范围检查，等待你确认、导出并审片。')
    # Old absolute-time descriptions and generation approval do not apply to this edit.
    plan['sound_policy'] = {'model_audio_used': False, 'audio_listened': False,
        'timing_basis': '使用 beats 中的镜头内偏移；全片起点由新时间线计算。'}
    plan['revision'] = {'source_sha256': hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
        'reason': patch['reason'], 'changed_shots': ['s03'], 'new_media_requests': 0}
    return plan


def export_proposal(reply, session, original, constraints):
    patch = parse_object(reply)
    save(session.output / 'proposal.json', patch)
    if patch.get('status') == 'conflict':
        if not isinstance(patch.get('reason'), str) or not patch['reason'].strip():
            raise ValueError('Conflict must explain the incompatible requirements')
        return {'status': 'conflict', 'reason': patch['reason'], 'plan_exported': False}
    plan = build_plan(original, patch, constraints)
    save(session.output / 'edit-plan.json', plan)
    return {'status': 'awaiting_human_confirmation', 'plan': 'edit-plan.json',
        'total_seconds': plan['total_seconds'], 'new_media_requests': 0,
        'checks': '修改范围、总长、往返帧边界与声音范围；未评价节奏和画面'}
