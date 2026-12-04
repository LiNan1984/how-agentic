"""Local shot normalization, subtitle overlay and actual MP4 assembly."""
from pathlib import Path
import hashlib
import subprocess
from PIL import Image, ImageDraw, ImageFont
import imageio_ffmpeg


def font(size):
    for name in ('C:/Windows/Fonts/msyh.ttc', '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'):
        if Path(name).exists():
            return ImageFont.truetype(name, size)
    return ImageFont.load_default(size=size)


def command(args):
    p = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), '-hide_banner', '-loglevel', 'error', '-y', *map(str, args)],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=180)
    if p.returncode:
        raise RuntimeError('视频合成失败：' + p.stderr.decode(errors='replace')[-1200:])


def rehearsal_frame(shot, path):
    im = Image.new('RGB', (1280, 720), '#171f2b')
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((75, 70, 1205, 650), radius=25, fill='#223343', outline='#dbb76e', width=2)
    d.text((115, 110), '片场 / 流程预演', font=font(28), fill='#dbb76e')
    d.text((115, 205), shot['id'].upper() + '  ' + shot['title'], font=font(56), fill='white')
    action = shot['action']
    for n in range(0, len(action), 23):
        d.text((115, 320+n//23*52), action[n:n+23], font=font(32), fill='#c7d5df')
    d.text((115, 565), '固定分镜卡 · 无模型调用 · 非生成式成片', font=font(26), fill='#dbb76e')
    im.save(path)


def make_card_clip(shot, image, output):
    command(['-loop', '1', '-i', image, '-f', 'lavfi', '-i', 'anullsrc=r=48000:cl=stereo',
             '-t', shot['seconds'], '-r', 24, '-c:v', 'libx264', '-preset', 'ultrafast',
             '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-shortest', output])


def require_source_frames(path, seconds):
    """Count decodable frames at the output rate; never hide missing action."""
    result = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), '-hide_banner', '-loglevel', 'error',
        '-xerror', '-i', str(path), '-map', '0:v:0', '-an', '-vf', 'fps=24',
        '-f', 'null', '-', '-progress', 'pipe:1', '-nostats'], capture_output=True, timeout=180)
    if result.returncode:
        raise ValueError('源视频无法完整解码')
    progress = dict(line.split('=',1) for line in result.stdout.decode().splitlines() if '=' in line)
    if progress.get('progress') != 'end' or int(progress.get('frame','0')) < round(seconds*24):
        raise ValueError('源视频短于计划剪辑时长；请调整分镜或补足素材，不能冻结补齐')


def assemble(plan, clips, folder, rehearsal=False):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    normalized = []
    subtitle_lines = []
    at = 0
    for shot, clip in zip(plan['shots'], clips, strict=True):
        require_source_frames(clip, shot['seconds'])
        overlay = Image.new('RGBA', (1280, 720), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)
        caption = shot.get('caption', '')
        if caption:
            draw.rectangle((0, 613, 1280, 720), fill=(0, 0, 0, 145))
            for line, start in enumerate(range(0, len(caption), 24)):
                draw.text((640, 627+line*38), caption[start:start+24], font=font(28), anchor='mt', fill='white')
        overlay_path = folder / (shot['id'] + '-caption.png')
        overlay.save(overlay_path)
        probe = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), '-i', str(clip)],
                               capture_output=True, timeout=30).stderr.decode(errors='replace')
        has_audio = 'Audio:' in probe
        out = folder / (shot['id'] + '.mp4')
        args = ['-i', clip, '-i', overlay_path]
        if not has_audio:
            args += ['-f', 'lavfi', '-i', 'anullsrc=r=48000:cl=stereo']
        args += ['-filter_complex',
                 '[0:v]scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2,'
                 f"setsar=1,fps=24,trim=end_frame={round(shot['seconds']*24)},setpts=N/(24*TB)[v];[v][1:v]overlay=0:0[out]",
                 '-map', '[out]', '-map', '0:a:0' if has_audio else '2:a:0',
                 '-af', 'apad', '-t', str(shot['seconds']), '-ar', '48000', '-ac', '2',
                 '-c:v', 'libx264', '-preset', 'fast', '-crf', '20', '-pix_fmt', 'yuv420p', '-c:a', 'aac', out]
        command(args)
        normalized.append(out)
        def stamp(t):
            ms = round(t*1000)
            return f'{ms//3600000:02d}:{ms//60000%60:02d}:{ms//1000%60:02d},{ms%1000:03d}'
        subtitle_lines.append(f"{len(normalized)}\n{stamp(at)} --> {stamp(at+shot['seconds'])}\n{caption}\n")
        at += shot['seconds']
    concat = folder / 'concat.txt'
    concat.write_text(''.join(f"file '{x.name}'\n" for x in normalized), encoding='utf8')
    output = folder / ('rehearsal.mp4' if rehearsal else 'film.mp4')
    command(['-f', 'concat', '-safe', '1', '-i', concat, '-c', 'copy', '-movflags', '+faststart', output])
    command(['-i', output, '-f', 'null', '-'])
    (folder / 'captions.srt').write_text('\n'.join(subtitle_lines), encoding='utf8')
    return dict(path=str(output), sha256=hashlib.sha256(output.read_bytes()).hexdigest(),
                duration_seconds=at, shots=len(clips), rehearsal=rehearsal,
                subtitles='按镜头显示，不是语音逐字对齐', visual_review='pending')
