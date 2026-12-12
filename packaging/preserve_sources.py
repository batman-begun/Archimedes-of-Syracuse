"""Preserve exact dependency Git snapshots, without profiles, local edits or history.

The pack contains the pinned commit and its complete tree, with that commit as
an explicit shallow boundary. Ancestors, refs, hooks, config and working files
are deliberately excluded. Restore needs only Python, Git and this artifact.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import tempfile


def sha256(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def read_json(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('Duplicate JSON key')
            result[key] = value
        return result
    return json.loads(path.read_text(), object_pairs_hook=unique)


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n')


def relative(value):
    path = PurePosixPath(value)
    if (not value or path.is_absolute() or '..' in path.parts or '\\' in value
            or str(path) != value or ':' in value or path == PurePosixPath('.')
            or '.git' in path.parts):
        raise ValueError('Invalid relative path')
    return path


def safe_file(root, name):
    path = root
    for part in relative(name).parts:
        path /= part
        if path.is_symlink():
            raise ValueError('Artifact paths must not be symlinks')
    if not path.is_file():
        raise ValueError('Missing artifact file: ' + name)
    return path


def git_env():
    # Do not inherit Git credentials, filters, alternate objects or configuration.
    env = {key: os.environ[key] for key in ('PATH', 'TMPDIR', 'SYSTEMROOT') if key in os.environ}
    env.update(GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull,
               GIT_TERMINAL_PROMPT='0', GIT_NO_REPLACE_OBJECTS='1',
               GIT_LFS_SKIP_SMUDGE='1', LC_ALL='C')
    return env


def git_args(root, *args):
    return ['git', '--no-replace-objects', '-c', 'core.hooksPath=' + os.devnull,
            '-c', 'core.fsmonitor=false', '-c', 'core.autocrlf=false',
            '-c', 'core.symlinks=true', '-C', str(root), *args]


def git(root, *args, **kwargs):
    return subprocess.check_output(git_args(root, *args), env=git_env(), **kwargs)


def tree_entries(root, commit, *, trees=False):
    args = ['ls-tree', '-rz', '--full-tree']
    if trees:
        args.append('-t')
    result = []
    for record in git(root, *args, commit).split(b'\0'):
        if not record:
            continue
        info, name = record.split(b'\t', 1)
        mode, kind, oid = info.decode('ascii').split()
        name = name.decode('utf-8')
        relative(name)
        result.append({'path': name, 'mode': mode, 'kind': kind, 'oid': oid})
    return result


def blob_inventory(root, entries, *, materialize=None):
    process = subprocess.Popen(git_args(root, 'cat-file', '--batch'), env=git_env(),
                               stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    records = []
    try:
        for entry in entries:
            if entry['kind'] != 'blob' or entry['mode'] not in ('100644', '100755', '120000'):
                raise ValueError('External Git objects/submodules require separate retention: ' + entry['path'])
            process.stdin.write((entry['oid'] + '\n').encode())
            process.stdin.flush()
            header = process.stdout.readline().decode().split()
            if len(header) != 3 or header[:2] != [entry['oid'], 'blob']:
                raise ValueError('Invalid Git blob response')
            data = process.stdout.read(int(header[2]))
            if len(data) != int(header[2]) or process.stdout.read(1) != b'\n':
                raise ValueError('Incomplete Git blob')
            if data.startswith(b'version https://git-lfs.github.com/spec/v1\n'):
                raise ValueError('LFS payload requires separate retention: ' + entry['path'])
            if materialize is not None:
                target = materialize
                for part in relative(entry['path']).parts:
                    target /= part
                    if target.is_symlink():
                        raise ValueError('Source path traverses a symlink')
                target.parent.mkdir(parents=True, exist_ok=True)
                if entry['mode'] == '120000':
                    target.symlink_to(os.fsdecode(data))
                else:
                    target.write_bytes(data)
                    target.chmod(0o755 if entry['mode'] == '100755' else 0o644)
            records.append(dict(entry, size=len(data), sha256=hashlib.sha256(data).hexdigest()))
        process.stdin.close()
        if process.wait() != 0:
            raise ValueError('Git blob inventory failed')
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()
        process.stdout.close()
        if not process.stdin.closed:
            process.stdin.close()
    return records


def new_destination(path):
    path = Path(path).expanduser().absolute()
    if any(item.is_symlink() for item in (path, *path.parents)):
        raise ValueError('Destination must not have symlink ancestors')
    if path.exists():
        raise ValueError('Destination must be new')
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def capture(lock_path, sources, destination):
    lock = read_json(lock_path)
    dependencies = lock['dependencies']
    if set(sources) != set(dependencies):
        raise ValueError('Supply exactly the dependency names in the lock')
    destination = new_destination(destination)
    stage = Path(tempfile.mkdtemp(prefix='.preserve-', dir=destination.parent))
    try:
        shutil.copy2(lock_path, stage / 'dependencies.lock.json')
        shutil.copy2(Path(__file__), stage / 'preserve_sources.py')
        captured = {}
        for name, dep in dependencies.items():
            if not re.fullmatch(r'[a-zA-Z0-9_-]+', name) or not re.fullmatch(r'[0-9a-f]{40}', dep['commit']):
                raise ValueError('Invalid dependency name or commit')
            source, commit = sources[name], dep['commit']
            if git(source, 'rev-parse', commit + '^{commit}').decode().strip() != commit:
                raise ValueError('Pinned commit unavailable')
            for path, expected in dep.get('files', {}).items():
                relative(path)
                if hashlib.sha256(git(source, 'show', commit + ':' + path)).hexdigest() != expected:
                    raise ValueError('Dependency pin mismatch: ' + name + '/' + path)
            entries = tree_entries(source, commit)
            inventory = blob_inventory(source, entries)
            objects = {commit, git(source, 'rev-parse', commit + '^{tree}').decode().strip()}
            objects.update(entry['oid'] for entry in tree_entries(source, commit, trees=True))
            pack_name = name + '.pack'
            with (stage / pack_name).open('xb') as out:
                subprocess.run(git_args(source, 'pack-objects', '--stdout'),
                               input=('\n'.join(sorted(objects)) + '\n').encode(),
                               stdout=out, env=git_env(), check=True)
            inventory_name = name + '.inventory.json'
            write_json(stage / inventory_name, inventory)
            # Notices are also directly readable without restoring the source tree.
            notices = stage / 'licenses' / name
            notices.mkdir(parents=True)
            for entry in entries:
                if entry['path'] in ('LICENSE', 'NOTICE', 'COPYING'):
                    (notices / entry['path']).write_bytes(git(source, 'show', commit + ':' + entry['path']))
            captured[name] = dict(dep, pack=pack_name, inventory=inventory_name,
                                  history='pinned commit and complete tree only; explicit shallow boundary',
                                  file_count=len(inventory), object_count=len(objects),
                                  submodules=0, unresolved_lfs_pointers=0)
        files = {p.relative_to(stage).as_posix(): {'sha256': sha256(p), 'size': p.stat().st_size}
                 for p in sorted(stage.rglob('*')) if p.is_file()}
        write_json(stage / 'SOURCES.json', {'schema_version': 1,
                   'created_at': datetime.now(timezone.utc).isoformat(),
                   'scope': 'exact upstream source snapshots; no build closure or runtime claim',
                   'dependencies': captured, 'files': files})
        stage.rename(destination)
        return {'ok': True, 'artifact': str(destination), 'dependencies': list(captured),
                'manifest_sha256': sha256(destination / 'SOURCES.json')}
    finally:
        if stage.exists():
            shutil.rmtree(stage)


def verify(artifact):
    manifest = read_json(safe_file(artifact, 'SOURCES.json'))
    if manifest.get('schema_version') != 1:
        raise ValueError('Unsupported source artifact')
    for name, info in manifest['files'].items():
        path = safe_file(artifact, name)
        if path.stat().st_size != info['size'] or sha256(path) != info['sha256']:
            raise ValueError('Artifact hash mismatch: ' + name)
    lock = read_json(artifact / 'dependencies.lock.json')
    if set(manifest['dependencies']) != set(lock['dependencies']):
        raise ValueError('Dependency inventory mismatch')
    for name, dep in manifest['dependencies'].items():
        if dep['commit'] != lock['dependencies'][name]['commit']:
            raise ValueError('Dependency commit mismatch')
        for field in ('pack', 'inventory'):
            if dep[field] not in manifest['files']:
                raise ValueError('Missing artifact hash')
    return manifest


def restore(artifact, destination):
    manifest = verify(artifact)  # Validate every retained byte before any destination write.
    destination = new_destination(destination)
    stage = Path(tempfile.mkdtemp(prefix='.restore-', dir=destination.parent))
    try:
        for name, dep in manifest['dependencies'].items():
            if not re.fullmatch(r'[a-zA-Z0-9_-]+', name) or not re.fullmatch(r'[0-9a-f]{40}', dep['commit']):
                raise ValueError('Invalid dependency identity')
            root = stage / name
            root.mkdir()
            git(root, 'init', '--quiet', '--template=')
            with safe_file(artifact, dep['pack']).open('rb') as data:
                git(root, 'index-pack', '--stdin', stdin=data)
            # Parent commit IDs remain in the authentic commit object; they are not
            # required by this explicitly one-commit snapshot.
            (root / '.git/shallow').write_text(dep['commit'] + '\n')
            git(root, 'update-ref', 'refs/heads/preserved', dep['commit'])
            git(root, 'symbolic-ref', 'HEAD', 'refs/heads/preserved')
            git(root, 'read-tree', dep['commit'])
            git(root, 'fsck', '--full')
            inventory = read_json(safe_file(artifact, dep['inventory']))
            tree = tree_entries(root, dep['commit'])
            expected_tree = [{key: entry[key] for key in ('path', 'mode', 'kind', 'oid')}
                             for entry in inventory]
            if tree != expected_tree or len(inventory) != dep['file_count']:
                raise ValueError('Restored Git tree differs')
            # Materialize canonical blobs directly: checkout may execute filters
            # or convert EOLs from .gitattributes (e.g. activate.ps1 -> CRLF).
            if blob_inventory(root, tree, materialize=root) != inventory:
                raise ValueError('Restored object inventory differs')
            for entry in inventory:
                path = root.joinpath(*relative(entry['path']).parts)
                if entry['mode'] == '120000':
                    if not path.is_symlink():
                        raise ValueError('Missing restored symlink')
                    actual = hashlib.sha256(os.readlink(path).encode()).hexdigest()
                else:
                    if path.is_symlink() or not path.is_file():
                        raise ValueError('Invalid restored regular file')
                    actual = sha256(path)
                    if bool(path.stat().st_mode & 0o111) != (entry['mode'] == '100755'):
                        raise ValueError('Executable mode differs')
                if actual != entry['sha256']:
                    raise ValueError('Restored source hash differs: ' + entry['path'])
            if git(root, 'remote').strip() or (root / '.git/objects/info/alternates').exists():
                raise ValueError('Restoration depends on an external Git store')
        stage.rename(destination)
        return {'ok': True, 'destination': str(destination), 'network_required': False,
                'restored': {name: {'commit': dep['commit'], 'files': dep['file_count']}
                             for name, dep in manifest['dependencies'].items()}}
    finally:
        if stage.exists():
            shutil.rmtree(stage)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    command = commands.add_parser('capture')
    command.add_argument('--lock', type=Path, required=True)
    command.add_argument('--source', action='append', required=True, metavar='NAME=CHECKOUT')
    command.add_argument('--destination', type=Path, required=True)
    for name in ('verify', 'restore'):
        command = commands.add_parser(name)
        command.add_argument('--artifact', type=Path, required=True)
        if name == 'restore':
            command.add_argument('--destination', type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == 'capture':
            sources = {}
            for value in args.source:
                name, path = value.split('=', 1)
                if name in sources:
                    raise ValueError('Duplicate source')
                sources[name] = Path(path).expanduser()
            result = capture(args.lock, sources, args.destination)
        elif args.command == 'restore':
            result = restore(args.artifact, args.destination)
        else:
            data = verify(args.artifact)
            result = {'ok': True, 'dependencies': list(data['dependencies']),
                      'manifest_sha256': sha256(args.artifact / 'SOURCES.json')}
        print(json.dumps(result, indent=2))
        return 0
    except (ValueError, OSError, KeyError, subprocess.SubprocessError) as exc:
        print(json.dumps({'ok': False, 'error': str(exc)}))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
