"""Plan and verify only the temporary trees created by these two integrations."""
import argparse
import hashlib
import json
from pathlib import Path
import socket
import stat

BASE = Path('G:/Horn-Compact').resolve()
CONFIG = Path('C:/Users/Busta/Documents/ChatGPT/PC Local - RyzenNavi/CleanUp-Express/companion_config.json')
TASKS = {
    "109": ("HC-2D-PAINT-FILL-ALPHA-INTEGRATION-MAIN-109", [["HC-BOARD-109-READ.tempd","stage.json"],["HC-2D-PAINT-FILL-ALPHA-INTEGRATION-MAIN-109-RUN.tempd","stage.json"],["HC-2D-PAINT-FILL-ALPHA-INTEGRATION-MAIN-109-RUN2.tempd","stage.json"],["HC-2D-PAINT-FILL-ALPHA-INTEGRATION-MAIN-109-RUN3.tempd","stage.json"],["HC-2D-PAINT-FILL-ALPHA-INTEGRATION-MAIN-109-RUN4.tempd","stage.json"],["HC-2D-PAINT-FILL-ALPHA-INTEGRATION-MAIN-109-RUN5.tempd","stage.json"]])
}

def encode(x):
    return (json.dumps(x, ensure_ascii=False, indent=2) + '\n').encode('utf-8')

def sha(p):
    h = hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda: f.read(1024 * 1024), b''):
            h.update(b)
    return h.hexdigest()

def inspect(task):
    output, entries = TASKS[task]
    files, dirs = [], []
    def visit(p):
        s = p.lstat()
        if stat.S_ISLNK(s.st_mode) or getattr(s, 'st_file_attributes', 0) & 0x400:
            raise RuntimeError('Reparse point requires review: ' + str(p))
        if '\n' in str(p) or '\r' in str(p):
            raise RuntimeError('Invalid path')
        if stat.S_ISDIR(s.st_mode):
            for child in sorted(p.iterdir()):
                visit(child)
            dirs.append(str(p))
        elif stat.S_ISREG(s.st_mode):
            row = {'path': str(p), 'bytes': s.st_size, 'mtime_ns': s.st_mtime_ns}
            if s.st_size <= 1024 * 1024:
                row['sha256'] = sha(p)
            files.append(row)
        else:
            raise RuntimeError('Unexpected file type: ' + str(p))
    for name, marker in entries:
        p = BASE / name
        if p.parent != BASE or not name.endswith('.tempd') or not (p / marker).is_file():
            raise RuntimeError('Missing task marker: ' + str(p))
        visit(p)
    dirs.sort(key=lambda p: (-len(Path(p).parts), p))
    return BASE / output, {'project': 'Horn Compact', 'task': task, 'owner': 'Main Panther',
                           'status': 'planned', 'files': files, 'directories_after_files': dirs}

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--task', choices=TASKS, required=True)
    p.add_argument('--mode', choices=('plan', 'prepare', 'finish'), required=True)
    a = p.parse_args()
    root = BASE / 'cleanup.yaml'
    out = BASE / TASKS[a.task][0]
    if a.mode == 'finish':
        plan = json.loads((out / 'cleanup-executed.yaml').read_text(encoding='utf-8'))
        state = json.loads(root.read_text(encoding='utf-8'))
        snap = Path(state['snapshot'])
        if sha(snap) != state['snapshot_sha256'] or state['task'] != a.task:
            raise RuntimeError('Snapshot mismatch')
        cfg = json.loads(CONFIG.read_text(encoding='utf-8-sig'))
        exe = (CONFIG.parent / cfg['app_path']).resolve()
        conclusion = (exe.parent / 'conclusion.txt').read_text(encoding='utf-8-sig')
        listing = (exe.parent / 'lista.txt').read_text(encoding='utf-8-sig')
        if 'status: completed' not in conclusion or listing.strip():
            raise RuntimeError('CleanUp Express did not complete')
        remaining = [n for n in [r['path'] for r in plan['files']] + plan['directories_after_files']
                     if Path(n).exists()]
        if remaining:
            raise RuntimeError('Targets remain: ' + repr(remaining[:10]))
        receipt = {'format': 'hc-cleanup-result/1', 'task': a.task, 'status': 'completed',
                   'files': len(plan['files']), 'directories': len(plan['directories_after_files']),
                   'all_targets_absent': True, 'conclusion': conclusion,
                   'snapshot': str(snap), 'snapshot_sha256': state['snapshot_sha256']}
        (out / 'cleanup-result.json').write_bytes(encode(receipt))
        done = {'project': 'Horn Compact', 'task': a.task, 'status': 'completed', 'files': [],
                'directories_after_files': [], 'receipt': 'cleanup-result.json',
                'snapshot_sha256': state['snapshot_sha256']}
        (out / 'cleanup.yaml').write_bytes(encode(done))
        root.write_bytes(encode({**done, 'last_execution': receipt}))
        print(json.dumps(receipt))
        return
    # No active test emulator may own any of these trees.
    for port in (5038, 5048, 5560, 5561):
        with socket.socket() as s:
            if s.connect_ex(('127.0.0.1', port)) == 0:
                raise RuntimeError('A test port is still active: ' + str(port))
    out, plan = inspect(a.task)
    if a.mode == 'plan':
        if json.loads(root.read_text(encoding='utf-8')).get('status') != 'completed':
            raise RuntimeError('Another cleanup is pending')
        raw = encode(plan)
        digest = hashlib.sha256(raw).hexdigest()
        snap = BASE / ('cleanup-executed-main' + a.task + '-' + digest[:12] + '.yaml')
        with snap.open('xb') as f:
            f.write(raw)
        (out / 'cleanup.yaml').write_bytes(raw)
        (out / 'cleanup-executed.yaml').write_bytes(raw)
        root.write_bytes(encode({**plan, 'snapshot': str(snap), 'snapshot_sha256': digest}))
        print(json.dumps({'files': len(plan['files']), 'directories': len(plan['directories_after_files']),
                          'snapshot_sha256': digest}))
        return
    state = json.loads(root.read_text(encoding='utf-8'))
    if json.loads((out / 'cleanup.yaml').read_text(encoding='utf-8')) != plan:
        raise RuntimeError('Task manifest changed')
    if any(state.get(k) != plan[k] for k in ('files', 'directories_after_files')):
        raise RuntimeError('Root manifest changed')
    if sha(Path(state['snapshot'])) != state['snapshot_sha256']:
        raise RuntimeError('Snapshot changed')
    cfg = json.loads(CONFIG.read_text(encoding='utf-8-sig'))
    exe = (CONFIG.parent / cfg['app_path']).resolve()
    if exe != (CONFIG.parent / 'dist/CleanUpExpress.exe').resolve() or not exe.is_file():
        raise RuntimeError('Unexpected CleanUp Express')
    listing = exe.parent / 'lista.txt'
    if listing.read_text(encoding='utf-8-sig').strip():
        raise RuntimeError('Cleanup list is not empty')
    targets = [r['path'] for r in plan['files']] + plan['directories_after_files']
    listing.write_text('\n'.join(targets) + '\n', encoding='utf-8')
    print(json.dumps({'targets': len(targets), 'list': str(listing)}))

if __name__ == '__main__':
    main()
