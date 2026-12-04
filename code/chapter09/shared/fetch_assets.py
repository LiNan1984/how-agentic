"""Read only selected files from pinned public RoboTwin asset ZIPs via HTTP ranges."""
import argparse
from collections import OrderedDict
import fnmatch
import io
import json
from pathlib import Path
import time
import zipfile
import requests

REVISION = '3dc3b798668feb99ac61cc9086d84cbcc3d79186'
SIZES = {'embodiments.zip':219847741, 'objects.zip':3737778549, 'background_texture.zip':10970687027,
         'dataset/place_burger_fries/demo_clean.zip':682205790}


class RemoteFile(io.RawIOBase):
    def __init__(self, name, proxy=None):
        self.url = f'https://huggingface.co/datasets/TianxingChen/RoboTwin2.0/resolve/{REVISION}/{name}'
        self.size, self.pos = SIZES[name], 0
        self.blocks = OrderedDict()
        self.block_size = 1024*1024
        self.session = requests.Session()
        if proxy: self.session.proxies = {'https':proxy}

    def readable(self): return True
    def seekable(self): return True
    def tell(self): return self.pos
    def seek(self, offset, whence=0):
        self.pos = offset if whence == 0 else self.pos+offset if whence == 1 else self.size+offset
        if self.pos < 0: raise ValueError('Negative offset')
        return self.pos

    def block(self, index):
        if index not in self.blocks:
            begin, end = index*self.block_size, min((index+1)*self.block_size, self.size)-1
            for attempt in range(4):
                try:
                    # Distinct query avoids proxies reusing a different Range response.
                    r = self.session.get(self.url+f'?range_start={begin}',
                                         headers={'Range':f'bytes={begin}-{end}'}, timeout=(30,90))
                    r.raise_for_status()
                    if r.status_code != 206 or not r.headers.get('Content-Range','').startswith(f'bytes {begin}-{end}/'):
                        raise RuntimeError('Unexpected HTTP range response')
                    if len(r.content) != end-begin+1: raise RuntimeError('Truncated range')
                    self.blocks[index] = r.content
                    break
                except (requests.RequestException, RuntimeError):
                    if attempt == 3: raise
                    time.sleep(2)
            while len(self.blocks)>8:
                self.blocks.popitem(last=False)
        self.blocks.move_to_end(index)
        return self.blocks[index]

    def read(self, size=-1):
        if size < 0: size = self.size-self.pos
        size = min(size, self.size-self.pos)
        result = bytearray()
        while size > 0:
            index, offset = divmod(self.pos, self.block_size)
            data = self.block(index)
            n = min(size, len(data)-offset)
            result.extend(data[offset:offset+n])
            self.pos += n
            size -= n
        return bytes(result)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive', choices=SIZES, required=True)
    p.add_argument('--output', required=True)
    p.add_argument('--pattern', action='append', default=[])
    p.add_argument('--proxy',help='Optional HTTPS proxy URL')
    args = p.parse_args()
    root = Path(args.output).resolve()
    root.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(RemoteFile(args.archive,args.proxy)) as archive:
        entries = archive.infolist()
        (root/(Path(args.archive).name+'.index.json')).write_text(json.dumps([
            {'name':e.filename,'bytes':e.file_size,'compressed_bytes':e.compress_size,'crc32':e.CRC} for e in entries],indent=2))
        if not args.pattern:
            print(json.dumps({'files':len(entries),'first_names':[e.filename for e in entries[:25]]}),flush=True)
            return
        selected = [e for e in entries if not e.is_dir() and any(fnmatch.fnmatch(e.filename,p) for p in args.pattern)]
        print(f'Selected {len(selected)} files, {sum(e.file_size for e in selected)/1024**2:.1f} MiB expanded',flush=True)
        for e in selected:
            dest = (root/e.filename).resolve()
            if not dest.is_relative_to(root): raise ValueError('Unsafe archive path')
            dest.parent.mkdir(parents=True, exist_ok=True)
            # Reading to EOF checks the ZIP CRC; preserve incomplete output as .part.
            temp = dest.with_suffix(dest.suffix+'.part')
            with archive.open(e) as src, temp.open('wb') as output:
                while block := src.read(1024*1024): output.write(block)
            temp.replace(dest)
        (root/(Path(args.archive).name+'.extracted.json')).write_text(json.dumps({'revision':REVISION,'files':[e.filename for e in selected]},indent=2))
        print('Asset extraction verified',flush=True)


if __name__ == '__main__': main()
