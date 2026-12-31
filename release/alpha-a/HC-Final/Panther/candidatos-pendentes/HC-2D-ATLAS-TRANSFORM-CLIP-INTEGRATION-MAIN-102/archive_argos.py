"""Transfer verified private Horn Compact artifacts to Argos without overwriting files."""
import hashlib
import os
from pathlib import Path
import stat
import subprocess
import shlex

BASE = Path('G:/Horn-Compact')
NAMES = ["HC-2D-ATLAS-TRANSFORM-CLIP-INTEGRATION-MAIN-102"]
REMOTE = '/home/busta/armazenamento/HD-NTFS/Horn-Compact'
SSH = 'C:/Windows/System32/OpenSSH/ssh.exe'
SFTP = 'C:/Windows/System32/OpenSSH/sftp.exe'
CONNECTION = [SSH, '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=10', 'busta@192.168.0.17']

def sha(p):
    h = hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda: f.read(1024 * 1024), b''):
            h.update(b)
    return h.hexdigest()

def main():
    entries = []
    for name in NAMES:
        root = BASE / name
        expected = {}
        for line in (root / 'SHA256SUMS').read_text(encoding='utf-8').splitlines():
            digest, rel = line.split('  ', 1)
            if Path(rel).is_absolute() or '..' in Path(rel).parts or sha(root / rel) != digest:
                raise SystemExit('Invalid local manifest: ' + name + '/' + rel)
            expected[rel] = digest
        actual = set()
        for parent, dirs, files in os.walk(root, followlinks=False):
            for n in dirs + files:
                path = Path(parent) / n
                s = path.lstat()
                if stat.S_ISLNK(s.st_mode) or getattr(s, 'st_file_attributes', 0) & 0x400:
                    raise SystemExit('Unexpected link: ' + str(path))
            for n in files:
                actual.add((Path(parent) / n).relative_to(root).as_posix())
        if actual != set(expected) | {'SHA256SUMS'}:
            raise SystemExit('Unexpected local files: ' + name)
        expected['SHA256SUMS'] = sha(root / 'SHA256SUMS')
        entries.append((root, expected))
    def ssh(command):
        r = subprocess.run(CONNECTION + [command], capture_output=True, timeout=600,
                           creationflags=subprocess.CREATE_NO_WINDOW)
        if r.returncode:
            raise SystemExit('SSH failed: ' + r.stderr.decode(errors='replace'))
        return r.stdout.decode('utf-8')
    targets, commands = [], []
    for root, expected in entries:
        target = REMOTE + '/' + root.name
        def inventory(path):
            q = shlex.quote(path)
            output = ssh('if test -d ' + q + '; then find ' + q +
                         ' -type l -print; find ' + q + ' -type f -exec sha256sum {} +; fi')
            found = {}
            for line in output.splitlines():
                digest, sep, filename = line.partition('  ')
                if not sep or len(digest) != 64 or not filename.startswith(path + '/'):
                    raise SystemExit('Unexpected remote path or link: ' + line)
                found[filename[len(path) + 1:]] = digest
            return found
        found = inventory(target)
        if any(expected.get(n) != h for n, h in found.items()):
            # Preserve a conflicting earlier transfer in its entirety.
            target += '-' + expected['SHA256SUMS'][:8]
            found = inventory(target)
        if any(expected.get(n) != h for n, h in found.items()):
            raise SystemExit('Conflicting destination: ' + target)
        targets.append(target)
        directories = {target}
        for rel in expected:
            if any(c in rel for c in '\n\r"*?[]'):
                raise SystemExit('Unsupported filename: ' + rel)
            parent = Path(rel).parent
            while str(parent) != '.':
                directories.add(target + '/' + parent.as_posix())
                parent = parent.parent
        ssh('mkdir -p ' + ' '.join(shlex.quote(d) for d in sorted(directories, key=len)))
        for rel in sorted(expected):
            if rel not in found:
                local = (root / rel).as_posix()
                commands.append('put "' + local + '" "' + target + '/' + rel + '"')
    if commands:
        transfer = subprocess.run([SFTP, '-b', '-', '-o', 'BatchMode=yes', '-o',
                                   'ConnectTimeout=10', 'busta@192.168.0.17'],
                                  input=('\n'.join(commands) + '\n').encode('utf-8'),
                                  capture_output=True, timeout=1200, creationflags=subprocess.CREATE_NO_WINDOW)
        if transfer.returncode:
            raise SystemExit('SFTP failed: ' + transfer.stderr.decode(errors='replace'))
    command = 'set -e; ' + '; '.join(
        '(cd ' + shlex.quote(n) + ' && sha256sum -c --quiet SHA256SUMS && sha256sum SHA256SUMS)'
        for n in targets)
    result = subprocess.run(CONNECTION + [command], capture_output=True, timeout=600,
                            creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode:
        raise SystemExit('Remote verification failed: ' + (result.stdout + result.stderr).decode(errors='replace'))
    print(result.stdout.decode(errors='replace'))

if __name__ == '__main__':
    main()
