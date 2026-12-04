"""Guard vLLM 0.12 optional FA4 discovery on the pinned H20/FA2.8.3 stack.
FA4's bundled CuTe implementation expects CUTLASS 4.1; FlashInfer requires
newer CUTLASS. H20 uses the available FA2/FA3 kernels, not this optional FA4.
"""
import importlib.metadata as md
from pathlib import Path
import sys

def apply():
    if md.version('vllm').split('+')[0] != '0.12.0' or md.version('flash-attn') != '2.8.3':
        raise RuntimeError('Review optional FA4 compatibility for changed versions')
    site=Path(sys.prefix)/'lib'/f'python{sys.version_info.major}.{sys.version_info.minor}'/'site-packages'
    target=site/'vllm/vllm_flash_attn/flash_attn_interface.py'
    original="""    FA4_AVAILABLE = True
except ImportError as e:
    FA4_UNAVAILABLE_REASON = str(e)"""
    replacement="""    FA4_AVAILABLE = True
except (ImportError, AttributeError) as e:  # CH08: optional CuTe API mismatch
    FA4_UNAVAILABLE_REASON = str(e)"""
    source=target.read_text()
    if replacement in source:return
    if source.count(original)!=1:raise RuntimeError('Unexpected vLLM optional import block')
    backup=target.with_suffix('.py.ch08-original')
    if not backup.exists():backup.write_text(source)
    target.write_text(source.replace(original,replacement))

if __name__=='__main__':apply()
