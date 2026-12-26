"""Verify the original Freefall gitlink runtime source; emit an exact lock.

No installation, remote download, process execution, user configuration,
credential access, model, or device. The official complete lock is kept
available unchanged; ordinary Linux excludes only the upstream optional
local-STT and non-Linux packages from its exact documented base profile.
"""
from pathlib import Path
import argparse,hashlib,json,re,tomllib

def digest(data):
    return hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()

def verify(source,lock):
    # Source must be the actual pinned upstream checkout or the same exact
    # package source in the application bundle, never arbitrary imports.
    for name,sha in lock['files'].items():
        p=source/name
        if not p.is_file() or p.is_symlink() or p.resolve()!=p or digest(p.read_bytes())!=sha:
            raise ValueError('original Freefall runtime source mismatch: '+name)
    expected={name for name in lock['files'] if name.startswith('src/freefall/')}
    found={str(p.relative_to(source)) for p in (source/'src/freefall').rglob('*') if p.is_file()}
    if found!=expected:raise ValueError('original Freefall package inventory mismatch')

def ordinary_linux(source):
    names={re.split(r'==',v,1)[0].lower() for v in tomllib.loads((source/'pyproject.toml').read_text())['project']['dependencies'] if 'sys_platform' not in v}
    blocks=[];cur=None
    for line in (source/'scripts/brain-lock.txt').read_text().splitlines():
        if re.match(r'^[a-zA-Z][a-zA-Z0-9_.-]*==',line):
            if cur:blocks.append(cur)
            cur=[line]
        elif cur is not None and line.startswith('    --hash='):cur.append(line)
    if cur:blocks.append(cur)
    chosen=[b for b in blocks if b[0].split('==',1)[0].lower() in names]
    if {b[0].split('==',1)[0].lower() for b in chosen}!=names:raise ValueError('original ordinary dependency lock incomplete')
    return ('\n'.join('\n'.join(b) for b in chosen)+'\n').encode()

def main():
    p=argparse.ArgumentParser()
    p.add_argument('original_source',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--profile',required=True,choices=('ordinary-linux','original-full'))
    a=p.parse_args()
    lock=json.loads(Path(__file__).with_name('freefall_original_source_lock.json').read_text())
    source=a.original_source.resolve(strict=True)
    verify(source,lock)
    data=ordinary_linux(source) if a.profile=='ordinary-linux' else (source/'scripts/brain-lock.txt').read_bytes()
    sha=hashlib.sha256(data).hexdigest()
    if a.profile=='ordinary-linux' and sha!=lock['ordinary_linux_lock_sha256']:raise ValueError('ordinary lock mismatch')
    with a.output.open('xb') as f:f.write(data)
    print(a.profile,sha)
if __name__=='__main__':main()
