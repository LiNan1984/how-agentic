"""A resumable, single-request video pilot using an imported image.

Submit once, then poll the durable job. An ambiguous acknowledgement never
causes an automatic resubmission. Credentials come only from the environment.
"""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import time
from urllib.parse import urlparse
import httpx
from core import save_json, WorkspaceLease


def safe_message(value):
    value = str(value)
    for name in ('FILM_GATEWAY_KEY','FILM_VIDEO_KEY'):
        key = os.environ.get(name, '')
        if key:
            value = value.replace(key, '[redacted]')
    return re.sub(r'https?://\S+', '[url]', value)[:500]


class VideoPilot:
    def __init__(self, folder, base='https://image.kuaipao.pro'):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.base = base.rstrip('/')
        parsed = urlparse(self.base)
        if parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.query or parsed.fragment:
            raise ValueError('Invalid video service base URL')
        self.journal = self.folder/'job.json'

    def headers(self):
        key = os.environ.get('FILM_VIDEO_KEY') or os.environ.get('FILM_GATEWAY_KEY')
        if not key:
            raise ValueError('FILM_GATEWAY_KEY is not configured')
        return {'Authorization': 'Bearer '+key}

    def read(self):
        job = json.loads(self.journal.read_text(encoding='utf8'))
        if job['base_url'] != self.base:
            raise ValueError('Use the original service to resume this job')
        return job

    def submit(self, image, prompt, model='doubao-seedance-2.0-特价', resolution='720p', seconds=5, extra_images=None):
        if self.journal.exists():
            return self.read()
        if isinstance(seconds, bool) or not isinstance(seconds, int) or not 4 <= seconds <= 15:
            raise ValueError('This Seedance route requires integer generation seconds from 4 to 15; editorial duration is separate')
        raw = Path(image).read_bytes()
        reference_bytes = [raw] + [Path(path).read_bytes() for path in (extra_images or [])]
        if len(reference_bytes) > 9:
            raise ValueError('At most nine reference images')
        payload = dict(model=model, prompt=prompt, seconds=seconds, resolution=resolution,
                       aspect_ratio='16:9', reference_images=['data:image/png;base64,'+base64.b64encode(data).decode() for data in reference_bytes])
        job = dict(state='submitting', base_url=self.base, model=model, seconds=seconds,
                   resolution=resolution, prompt=prompt, input_sha256=hashlib.sha256(raw).hexdigest(),
                   reference_sha256=[hashlib.sha256(data).hexdigest() for data in reference_bytes],
                   attempts=1, created=time.time(), reference_semantics='reference_image_not_guaranteed_first_frame')
        save_json(self.journal, job)
        try:
            with httpx.Client(timeout=180) as client:
                response = client.post(self.base+'/v2/videos', headers=self.headers(), json=payload)
            job['http_status'] = response.status_code
            if response.status_code >= 400:
                job['state'] = 'rejected' if response.status_code < 500 else 'unknown'
                try:
                    error = response.json().get('error', {})
                    job['error'] = {k:safe_message(error[k]) for k in ('code','message','type') if k in error}
                except (ValueError, TypeError):
                    job['error'] = {'type': 'non_json_response'}
            else:
                body = response.json()
                task_id = body['id']
                if not isinstance(task_id, str) or not re.fullmatch('[A-Za-z0-9_-]+', task_id):
                    raise ValueError('Invalid returned task ID')
                job.update(state='queued', task_id=task_id, returned_model=body.get('model'))
        except (httpx.ConnectError, httpx.ConnectTimeout) as error:
            # Connection establishment failed before HTTP submission. Keep the
            # journal; a deliberate new attempt must use a separate folder.
            job.update(state='not_submitted', error={'type': type(error).__name__})
        except Exception as error:
            job.update(state='unknown', error={'type': type(error).__name__})
        save_json(self.journal, job)
        return job

    def poll(self):
        job = self.read()
        if job['state'] not in ('queued','in_progress'):
            return job
        with httpx.Client(timeout=60) as client:
            response = client.get(self.base+'/v2/videos/'+job['task_id'], headers=self.headers())
        if response.status_code != 200:
            # A failed observation is not a failed generation.
            job['last_poll_http'] = response.status_code
            save_json(self.journal, job)
            return job
        body = response.json()
        job.update(last_polled=time.time(), remote_status=body.get('status'), returned_model=body.get('model',job.get('returned_model')))
        if body['status'] == 'completed':
            job.update(state='ready_download', video_url=body['video_url'], usage=body.get('usage'), expires_at=body.get('expires_at'))
        elif body['status'] == 'failed':
            job.update(state='failed', error={k:safe_message(v) for k,v in (body.get('error') or {}).items()})
        else:
            job['state'] = 'in_progress'
        save_json(self.journal, job)
        return job

    def download(self):
        job = self.read()
        if job['state'] != 'ready_download':
            return job
        url = job['video_url']
        if urlparse(url).scheme != 'https':
            raise ValueError('Video download must use HTTPS')
        temp = self.folder/'pilot.part'
        with httpx.stream('GET', url, timeout=180, follow_redirects=True) as response:
            response.raise_for_status()
            length = 0
            with temp.open('wb') as f:
                for chunk in response.iter_bytes():
                    length += len(chunk)
                    if length > 250_000_000:
                        raise ValueError('Video exceeds 250 MB')
                    f.write(chunk)
        output = self.folder/'pilot.mp4'
        os.replace(temp, output)
        job.update(state='complete', output=output.name, output_sha256=hashlib.sha256(output.read_bytes()).hexdigest())
        save_json(self.journal, job)
        return job


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['submit','poll','download'])
    parser.add_argument('--folder', required=True)
    parser.add_argument('--base', default='https://image.kuaipao.pro')
    parser.add_argument('--image')
    parser.add_argument('--prompt')
    parser.add_argument('--seconds', type=int, default=5, help='Generation duration; the edit plan may use less')
    parser.add_argument('--reference', action='append', default=[], help='Additional ordered reference image, repeatable')
    args = parser.parse_args()
    pilot = VideoPilot(args.folder, args.base)
    lease = WorkspaceLease(args.folder)
    try:
        if args.action == 'submit':
            if not args.image or not args.prompt:
                parser.error('submit requires --image and --prompt file')
            result = pilot.submit(args.image, Path(args.prompt).read_text(encoding='utf-8-sig'), seconds=args.seconds, extra_images=args.reference)
        else:
            result = getattr(pilot, args.action)()
        print(json.dumps({k:result.get(k) for k in ('state','task_id','http_status','remote_status','error','output')},ensure_ascii=False))
    finally:
        lease.close()


if __name__ == '__main__':
    main()
