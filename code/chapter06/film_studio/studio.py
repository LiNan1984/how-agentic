"""Coordinator delegates to independent members; tools remain tools."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
from core import demo_plan, digest, save_json, validate_plan
from providers import Chat, media_provider, generation_duration
from media import assemble, rehearsal_frame, make_card_clip

PLAN_SCHEMA = '''产物必须有 title、logline、style、character 四个非空字符串，以及 shots 数组。
2—8 个镜头，按动作和叙事节奏决定各镜头剪辑时长，不平均分配。镜头字段：id(s01开始连续编号)、title、seconds(1—15秒，建议整数)、action、image_prompt、video_prompt、caption(最多48字)。generation_seconds可选，用于已核对服务支持范围的生成素材时长，必须为不短于seconds的整数。
一位原创主角、至多两个地点、一个清楚的情节变化。参考角色必须写明固定外观。避免依赖字幕解释剧情。
用中文写标题和说明；图像与视频提示可使用英文，注明构图、运动和需要的环境音；不要求对白口型同步。'''


class Studio:
    def __init__(self, store, config):
        self.store, self.config = store, config

    def plan(self, pid, feedback=''):
        p = self.store.get(pid)
        self.store.update(pid, status='planning', error=None)
        if p['mode'] == 'rehearsal':
            self.store.event(pid, '预演', '加载固定示例；没有模型调用')
            plan = p['plan'] or demo_plan()
        else:
            agent = Chat(self.config, self.store, pid)
            if p['plan'] and feedback:
                plan = agent.run('编剧修订', '根据反馈修改原分镜，保留没有问题的镜头。'+PLAN_SCHEMA,
                                 dict(brief=p['brief'], previous=p['plan'], feedback=feedback), validate_plan)
            else:
                story = agent.run('编剧', '为短片创作完整可拍摄的故事。'+PLAN_SCHEMA,
                                  dict(brief=p['brief']), validate_plan)
                def board(indices):
                    expected = [story['shots'][i]['id'] for i in indices]
                    def validate(x):
                        if [t['id'] for t in x['shots']] != expected:
                            raise ValueError('只提交指派的镜头，保持编号和顺序')
                        for original, revised in zip((story['shots'][i] for i in indices), x['shots']):
                            if any(revised.get(k) != original.get(k) for k in ('seconds','generation_seconds')):
                                raise ValueError('保留编剧决定的剪辑与生成时长')
                    return agent.run('分镜'+str(indices[0]+1),
                        '你负责画面与运镜设计。返回 {"shots": [...]}，保留字段，细化 image_prompt 与 video_prompt。'
                        '角色外观和道具必须遵守共同设定，保持相邻镜头的动作连续，保留编剧决定的时长。',
                        dict(story=story, assigned=expected), validate)['shots']
                midpoint = len(story['shots'])//2
                with ThreadPoolExecutor(max_workers=2) as pool:
                    futures = [pool.submit(board, list(range(0, midpoint))),
                               pool.submit(board, list(range(midpoint, len(story['shots']))))]
                    plan = dict(story, shots=[shot for f in futures for shot in f.result()])
                validate_plan(plan)
            for turn in range(2):
                def validate_review(x):
                    if not isinstance(x.get('approved'), bool) or not isinstance(x.get('issues'), list):
                        raise ValueError('必须返回 approved 布尔值及 issues 数组')
                review = agent.run('审阅',
                    '审阅短片是否符合需求、角色描述是否一致、镜头能否衔接。你只审文字，不能声称看过生成画面。'
                    '返回 {"approved":bool,"issues":[{"shot_id":"s01","problem":"具体问题","suggestion":"改法"}]}。',
                    dict(brief=p['brief'], plan=plan), validate_review)
                self.store.event(pid, '审阅', '文字审阅', review=review, round=turn+1)
                if review['approved']:
                    break
                if turn == 0:
                    plan = agent.run('分镜修订', '只修正审阅指出的问题，保留其他镜头。'+PLAN_SCHEMA,
                                     dict(plan=plan, feedback=review), validate_plan)
            save_json(self.store.folder(pid) / 'latest-review.json', review)
        return self.store.commit_plan(pid, plan)

    def produce(self, pid, stage):
        p = self.store.get(pid)
        if p['approved'] != p['revision'] or not p['plan']:
            raise ValueError('请先确认当前版本的分镜')
        if stage not in ('images', 'film', 'pilot'):
            raise ValueError('未知制作阶段')
        self.store.update(pid, status='producing', error=None)
        plan, rev = p['plan'], p['revision']
        folder = self.store.folder(pid)
        rendition = folder / 'renders' / f'v{rev}'
        rendition.mkdir(parents=True, exist_ok=True)
        shots = plan['shots'][:1] if stage == 'pilot' else plan['shots']
        def publish(shot, image=None, video=None):
            # Keep completed shots visible even if a different request fails.
            with self.store.lock:
                current = self.store.get(pid)
                if current['revision'] != rev:
                    raise ValueError('制作期间分镜版本发生变化')
                assets = dict(current.get('assets', {})) if current.get('asset_revision') == rev else {}
                asset = dict(assets.get(shot['id'], {}))
                if image is not None:
                    path = str(image.relative_to(folder))
                    if asset.get('image') != path:
                        asset.pop('video', None)
                    asset['image'] = path
                if video is not None:
                    asset['video'] = str(video.relative_to(folder))
                assets[shot['id']] = asset
                save_json(rendition/'manifest.json', dict(revision=rev, plan_hash=digest(plan), assets=assets))
                self.store.update(pid, assets=assets, asset_revision=rev)
        if p['mode'] == 'rehearsal':
            images, clips = [], []
            for shot in shots:
                frame = rendition / (shot['id'] + '.png')
                rehearsal_frame(shot, frame)
                images.append(frame)
                publish(shot, image=frame)
                if stage in ('film', 'pilot'):
                    clip = rendition / (shot['id'] + '-source.mp4')
                    make_card_clip(shot, frame, clip)
                    clips.append(clip)
                    publish(shot, video=clip)
            self.store.event(pid, '预演', '已生成分镜卡；无付费请求')
        else:
            # Validate every video duration before even creating paid images.
            durations = {shot['id']: generation_duration(self.config['media']['video'],
                            shot['seconds'], shot.get('generation_seconds')) for shot in shots}
            provider = media_provider(self.config, self.store, pid)
            reference = provider.generate('reference', plan['character'] + '. ' + plan['style'] +
                                          '. Single character full body reference, plain background. No text.')
            def image(shot):
                self.store.event(pid, '美术工具', '开始镜头', shot=shot['id'])
                result = provider.generate('image', plan['character']+'. '+plan['style']+'. '+shot['image_prompt'], reference)
                publish(shot, image=result)
                return result
            with ThreadPoolExecutor(max_workers=self.config.get('max_parallel', 2)) as pool:
                images = list(pool.map(image, shots))
            clips = []
            if stage in ('film', 'pilot'):
                def video(pair):
                    shot, image_file = pair
                    self.store.event(pid, '视频工具', '开始镜头', shot=shot['id'])
                    result = provider.generate('video', shot['video_prompt'], image_file,
                                               generation_seconds=durations[shot['id']])
                    publish(shot, video=result)
                    return result
                with ThreadPoolExecutor(max_workers=self.config.get('max_parallel', 2)) as pool:
                    clips = list(pool.map(video, zip(shots, images)))
        if stage == 'pilot':
            return self.store.update(pid, status='pilot_ready')
        if stage == 'images':
            return self.store.update(pid, status='images_ready')
        result = assemble(plan, clips, rendition / 'edit', rehearsal=p['mode']=='rehearsal')
        result.update(revision=rev, path=str(Path(result['path']).relative_to(folder)))
        save_json(rendition / 'delivery.json', result)
        self.store.event(pid, '剪辑工具', '视频可播放，等待人工审片', revision=rev)
        return self.store.update(pid, status='preview_ready', exports=p['exports']+[result])

    def run(self, pid, action, feedback=''):
        try:
            if action == 'plan':
                self.plan(pid, feedback)
            else:
                self.produce(pid, action)
        except Exception as error:
            # Never surface provider response bodies, credentials or signed URLs.
            message = str(error) if isinstance(error, (ValueError, RuntimeError, TimeoutError)) else type(error).__name__
            self.store.update(pid, status='needs_attention', error=message)
            self.store.event(pid, '协调器', '需要处理', error=message)
        finally:
            self.store.release(pid)
