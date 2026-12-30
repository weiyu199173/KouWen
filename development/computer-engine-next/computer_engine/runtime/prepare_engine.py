"""Prepare an isolated exact upstream Python source copy for KouWen.

This does not launch a socket, change a provider, grant a permission or run a model.
"""
from pathlib import Path
import shutil, subprocess
ROOT=Path(__file__).resolve().parents[2]
UP=ROOT/'upstream'/'freefall'
COMMIT='9c899c04a16f013cac4e5ec325580dcf4c4253e4'
def once(s,a,b):
    if s.count(a)!=1:raise ValueError(f'expected exact unique upstream hunk: {a[:70]}')
    return s.replace(a,b,1)
def prepare(dest):
    dest=Path(dest).resolve()
    if dest.exists():raise FileExistsError(dest)
    revision=subprocess.check_output(['git','-C',str(UP),'rev-parse','HEAD'],text=True).strip()
    clean=subprocess.check_output(['git','-C',str(UP),'status','--porcelain','--untracked-files=no'],text=True).strip()
    if revision!=COMMIT or clean:raise ValueError('wrong or changed upstream source')
    shutil.copytree(UP/'src',dest/'src',ignore=shutil.ignore_patterns('__pycache__'))
    for name in ('LICENSE','README.md','pyproject.toml'):
        shutil.copy2(UP/name,dest/name)
    p=dest/'src/freefall/server/__init__.py';s=p.read_text()
    s=once(s,'def __init__(self, cfg, owner_token=None):','def __init__(self, cfg, owner_token=None, *, session_factory=None):\n        self.session_factory = session_factory or Session')
    s=once(s,'s = Session(self.cfg, ws, task_ids=self.task_ids, defer_task_path=True)','s = self.session_factory(self.cfg, ws, task_ids=self.task_ids, defer_task_path=True)')
    s=once(s,'async def serve(host, port, cfg, on_listening=None, allow_remote=False):','async def serve(host, port, cfg, on_listening=None, allow_remote=False, *, session_factory=None):')
    s=once(s,'hub = Hub(cfg, owner_token=take_owner_token())','owner_token = take_owner_token()\n    if owner_token is not None and session_factory is None:\n        from computer_engine.runtime.session import ComputerSession\n        session_factory = ComputerSession\n    hub = Hub(cfg, owner_token=owner_token, session_factory=session_factory)')
    p.write_text(s)
    # The parser accepts both endpoints. 999 and 1000 are distinct on wide frames.
    p=dest/"src/freefall/commands.py"
    p.write_text(once(p.read_text(),"min(GRID - 1, value)","min(GRID, value)").replace(
        "int(v / GRID * size)", "v * size // GRID"))
    from .upstream_refinements import patch_tree
    patch_tree(dest/'src',once)
    from .patch_scoped_session_seed import patch_tree as patch_seed
    patch_seed(dest/'src',once)
    from .action_ledger_upstream import patch_actions
    patch_actions(dest/'src',once)
    from .native_detail_upstream import patch_tree as patch_detail
    patch_detail(dest/'src',once)
    from .speech_fence_upstream import patch_tree as patch_speech_fence
    patch_speech_fence(dest/'src',once)
    # Keep timing in the actual original provider transport, after constructing
    # its request, not in an IPC dispatch or stand-in HTTP client.
    p=dest/'src/freefall/providers/_http.py';s=p.read_text()
    s=once(s,'    resp = await c.send(c.build_request("POST", url, headers=headers, json=payload), stream=True)',
        '    request = c.build_request("POST", url, headers=headers, json=payload)\n'
        '    probe = getattr(timing, "_kouwen_direct_probe", None)\n'
        '    if probe is not None: probe.before_send()\n'
        '    resp = await c.send(request, stream=True)')
    s=once(s,'async def aclose_all() -> None:',"""
async def warm_if_no_direct_pool(base_url: str) -> bool:
    # Only the actual direct fixed recipient. A previously used client
    # may already have a live pooled connection; never send periodic HEADs
    # or create a second client just to guess connection age.
    if base_url != "https://api.deepseek.com": return False
    entry = _clients.get(base_url)
    if entry is not None and entry[0] is asyncio.get_running_loop() and not entry[1].is_closed:
        return False
    return await warm(base_url)


async def aclose_all() -> None:""")
    p.write_text(s)
    # The original native launcher uses Python -I; ship the engine modules
    # in the same isolated package, not an ambient PYTHONPATH or config.
    package=dest/'src'/'computer_engine';package.mkdir()
    shutil.copy2(ROOT/'computer_engine'/'__init__.py',package/'__init__.py')
    for part in ('runtime','speech'):
        shutil.copytree(ROOT/'computer_engine'/part,package/part,ignore=shutil.ignore_patterns('__pycache__'))
    return dest
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('destination');args=p.parse_args()
    print(prepare(args.destination))
