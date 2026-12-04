"""Check the prepared calculator GPU runtime without training or scoring."""
import importlib
import importlib.metadata as metadata
import json
import sys
from pathlib import Path

def main():
    problems=[]; versions={}
    try:
        from runtime_compat import apply
        apply()
        from vllm.vllm_flash_attn.flash_attn_interface import FA2_AVAILABLE, FA3_AVAILABLE
        if not (FA2_AVAILABLE and FA3_AVAILABLE):raise RuntimeError('Expected H20 attention kernels unavailable')
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts/research'))
        from capture_wandb import install_capture
    except Exception as error:
        problems.append(f'Runtime compatibility: {type(error).__name__}: {error}')
    for name in ['torch','vllm','verl','agentlightning','flash_attn']:
        try:
            module=importlib.import_module(name)
            versions[name]=getattr(module,'__version__','imported')
        except Exception as error:
            problems.append(f'{name}: {type(error).__name__}: {error}')
    try:
        import torch
        if not torch.cuda.is_available():
            problems.append('CUDA is unavailable')
        else:
            x=torch.ones((16,16),device='cuda')
            assert (x@x).sum().item()==4096
            torch.cuda.synchronize()
            versions['gpu']=torch.cuda.get_device_name(0)
        if metadata.version('flashinfer-python')!=metadata.version('flashinfer-cubin'):
            problems.append('FlashInfer core and cubin versions differ')
    except Exception as error:
        problems.append(f'GPU prerequisite: {type(error).__name__}: {error}')
    report={'packages':versions,'problems':problems,'training_verified':False}
    destination=Path(__file__).resolve().parents[1]/'audit/calculator-gpu-preflight.json'
    destination.parent.mkdir(parents=True,exist_ok=True)
    destination.write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report,indent=2))
    raise SystemExit(bool(problems))

if __name__=='__main__': main()
