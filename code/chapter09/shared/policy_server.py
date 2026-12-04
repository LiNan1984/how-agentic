"""Local SmolVLA inference endpoint for a separately hosted physics simulator.

Accepts three RGB images, the 14-channel command state and an instruction.
Returns learned action chunks; there is no scripted action fallback.
"""
import argparse
import base64
from http.server import BaseHTTPRequestHandler, HTTPServer
import io
import hashlib
import json
from pathlib import Path
import time

import numpy as np
from PIL import Image
import torch
from safetensors.torch import load_file
from lerobot.configs.policies import PreTrainedConfig
from lerobot.configs.types import FeatureType, PolicyFeature
from lerobot.policies.smolvla.modeling_smolvla import SmolVLAPolicy
from lerobot.policies.smolvla.processor_smolvla import make_smolvla_pre_post_processors

CAMERAS = ('cam_high','cam_left_wrist','cam_right_wrist')


class PolicyRuntime:
    def __init__(self, checkpoint, processor, stats):
        self.checkpoint = str(Path(checkpoint).resolve())
        digest = hashlib.sha256()
        with (Path(checkpoint)/'model.safetensors').open('rb') as f:
            for block in iter(lambda:f.read(8*1024*1024),b''): digest.update(block)
        self.weight_sha256 = digest.hexdigest()
        self.model_config_sha256 = hashlib.sha256((Path(checkpoint)/'config.json').read_bytes()).hexdigest()
        self.stats_sha256 = hashlib.sha256(Path(stats).read_bytes()).hexdigest()
        self.processor_configs = {
            name: hashlib.sha256((Path(processor)/name).read_bytes()).hexdigest()
            for name in ('config.json','preprocessor_config.json','tokenizer_config.json')
            if (Path(processor)/name).is_file()
        }
        config = PreTrainedConfig.from_pretrained(checkpoint)
        config.vlm_model_name, config.load_vlm_weights = processor, False
        config.device, config.push_to_hub = 'cuda', False
        config.input_features = {'observation.state':PolicyFeature(type=FeatureType.STATE,shape=(14,))}
        config.input_features.update({f'observation.images.{c}':PolicyFeature(type=FeatureType.VISUAL,shape=(3,480,640)) for c in CAMERAS})
        config.output_features = {'action':PolicyFeature(type=FeatureType.ACTION,shape=(14,))}
        self.model = SmolVLAPolicy(config)
        self.model.load_state_dict(load_file(str(Path(checkpoint)/'model.safetensors')),strict=True)
        self.model.to('cuda').eval()
        self.pre, self.post = make_smolvla_pre_post_processors(config,json.loads(Path(stats).read_text()))
        self.calls = 0

    @torch.inference_mode()
    def predict(self, state, images, instruction, seed=None):
        state = np.asarray(state,dtype=np.float32)
        if state.shape != (14,) or not np.isfinite(state).all():
            raise ValueError('state must contain 14 finite values')
        if not isinstance(instruction,str) or not 1 <= len(instruction) <= 2048:
            raise ValueError('instruction must be a non-empty string of at most 2048 characters')
        batch = {'observation.state':torch.from_numpy(state),'task':instruction}
        for camera in CAMERAS:
            image = np.asarray(images[camera])
            if image.shape != (480,640,3) or image.dtype != np.uint8:
                raise ValueError(f'{camera} must be a 640x480 RGB uint8 image')
            batch[f'observation.images.{camera}'] = torch.from_numpy(image.copy()).permute(2,0,1).float()/255
        start = time.perf_counter()
        self.model.reset()
        with torch.random.fork_rng(devices=[0]):
            if seed is not None:
                torch.manual_seed(int(seed))
                torch.cuda.manual_seed_all(int(seed))
            with torch.autocast('cuda',dtype=torch.bfloat16):
                actions = self.model.predict_action_chunk(self.pre(batch))
            actions = self.post(actions)[0].float().cpu().numpy()
        if actions.shape != (50,14) or not np.isfinite(actions).all():
            raise FloatingPointError('Invalid model action chunk')
        self.calls += 1
        return actions, time.perf_counter()-start


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--checkpoint',required=True)
    parser.add_argument('--processor',required=True)
    parser.add_argument('--stats',required=True)
    parser.add_argument('--port',type=int,default=18790)
    parser.add_argument('--log',required=True)
    args = parser.parse_args()
    torch.set_num_threads(4)
    runtime = PolicyRuntime(args.checkpoint,args.processor,args.stats)
    logfile = Path(args.log)
    logfile.parent.mkdir(parents=True,exist_ok=True)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args): pass

        def respond(self,code,data):
            body = json.dumps(data).encode()
            self.send_response(code)
            self.send_header('Content-Type','application/json')
            self.send_header('Content-Length',str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path != '/health':
                return self.respond(404,{'error':'unknown endpoint'})
            self.respond(200,{'ready':True,'checkpoint':runtime.checkpoint,'calls':runtime.calls,
                              'weight_sha256':runtime.weight_sha256,
                              'model_config_sha256':runtime.model_config_sha256,
                              'stats_sha256':runtime.stats_sha256,
                              'processor_configs':runtime.processor_configs,
                              'cameras':CAMERAS,'action_dim':14,'chunk_size':50})

        def do_POST(self):
            if self.path != '/predict':
                return self.respond(404,{'error':'unknown endpoint'})
            try:
                size = int(self.headers.get('Content-Length','0'))
                if not 0<size<=12*1024*1024:
                    raise ValueError('Invalid request size')
                data = json.loads(self.rfile.read(size))
                images = {}
                for camera in CAMERAS:
                    encoded = base64.b64decode(data['images'][camera],validate=True)
                    with Image.open(io.BytesIO(encoded)) as image:
                        if image.size != (640,480): raise ValueError('Incorrect image size')
                        images[camera] = np.asarray(image.convert('RGB'))
                actions,elapsed = runtime.predict(data['state'],images,data['instruction'],data.get('seed'))
                event = {'time':time.time(),'call':runtime.calls,'seconds':elapsed,
                         'checkpoint':runtime.checkpoint,'action_min':actions.min(0).tolist(),
                         'action_max':actions.max(0).tolist()}
                with logfile.open('a') as f: f.write(json.dumps(event)+'\n')
                self.respond(200,{'actions':actions.tolist(),'seconds':elapsed,'checkpoint':runtime.checkpoint})
            except (ValueError,KeyError,TypeError, json.JSONDecodeError) as error:
                self.respond(400,{'error':str(error)})
            except Exception as error:
                print(f'inference error: {type(error).__name__}: {error}',flush=True)
                self.respond(500,{'error':str(error)})

    server = HTTPServer(('127.0.0.1',args.port),Handler)
    print(json.dumps({'ready':True,'port':args.port,'checkpoint':runtime.checkpoint}),flush=True)
    server.serve_forever()


if __name__ == '__main__': main()
