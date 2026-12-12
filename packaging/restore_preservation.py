"""Verify and rebuild a macOS arm64 base-Python preservation pilot offline.

Run under an OS network/read guard for an isolation claim. This does not start
Hermes, a model, a gateway, a connector or a scheduler. Requires Python 3.14
and system Git; the retained Python/uv are used for the dependency build.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import socket
import subprocess
import sys
import tarfile
import time


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def source_helper(artifact):
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location('preserved_sources', artifact / 'sources/preserve_sources.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def verify(artifact):
    # Verify retained helper code as bytes before importing it. Artifact hashes
    # are identity checks against an externally retained digest, not signatures.
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('Duplicate JSON key')
            result[key] = value
        return result
    manifest = json.loads((artifact / 'PRESERVATION.json').read_text(), object_pairs_hook=unique)
    if manifest.get('schema_version') != 1:
        raise ValueError('Unsupported preservation artifact')
    for name, info in manifest['files'].items():
        from pathlib import PurePosixPath
        relative = PurePosixPath(name)
        if (not name or relative.is_absolute() or '..' in relative.parts
                or '\\' in name or ':' in name or str(relative) != name):
            raise ValueError('Invalid preservation path')
        path = artifact
        for part in relative.parts:
            path /= part
            if path.is_symlink():
                raise ValueError('Symlinked preservation path')
        if not path.is_file():
            raise ValueError('Missing preservation file: ' + name)
        if path.stat().st_size != info['size'] or digest(path) != info['sha256']:
            raise ValueError('Preservation hash mismatch: ' + name)
    if 'sources/preserve_sources.py' not in manifest['files']:
        raise ValueError('Missing source helper hash')
    helper = source_helper(artifact)
    helper.verify(artifact / 'sources')
    return helper, manifest


def restore(artifact, destination, denied_reads):
    helper, manifest = verify(artifact)
    if platform.system() != 'Darwin' or platform.machine() != 'arm64':
        raise ValueError('This pilot artifact targets Darwin arm64 only')
    destination = helper.new_destination(destination)
    destination.mkdir(mode=0o700)
    receipt = {'started_at': datetime.now(timezone.utc).isoformat(),
               'artifact_sha256': digest(artifact / 'PRESERVATION.json'),
               'scope': manifest['scope'], 'steps': [], 'status': 'INCOMPLETE'}
    logs = destination / 'logs'
    logs.mkdir()
    env = {'PATH': '/usr/bin:/bin', 'HOME': str(destination / 'home'),
           'TMPDIR': str(destination / 'tmp'), 'UV_CACHE_DIR': str(destination / 'cache'),
           'UV_PYTHON_DOWNLOADS': 'never', 'UV_OFFLINE': '1', 'UV_NO_PROGRESS': '1',
           'PYTHONDONTWRITEBYTECODE': '1', 'PIP_NO_INDEX': '1',
           'PIP_CONFIG_FILE': os.devnull, 'GIT_CONFIG_NOSYSTEM': '1',
           'GIT_CONFIG_GLOBAL': os.devnull, 'LC_ALL': 'C'}
    for name in ('home', 'tmp', 'cache'):
        (destination / name).mkdir()

    def run(label, command, *, expected=0):
        start = time.monotonic()
        completed = subprocess.run([str(value) for value in command], cwd=destination,
                                   env=env, capture_output=True, text=True)
        output = completed.stdout + completed.stderr
        (logs / (label + '.log')).write_text(output)
        receipt['steps'].append({'label': label, 'command': [str(x) for x in command],
                                 'exit_code': completed.returncode,
                                 'seconds': round(time.monotonic() - start, 3),
                                 'output_sha256': hashlib.sha256(output.encode()).hexdigest()})
        if expected is not None and completed.returncode != expected:
            raise RuntimeError(label + ' failed: ' + output[-2500:])
        return completed

    try:
        receipt['guard_canaries'] = {'denied_reads': []}
        if denied_reads:
            # Use a real IP, so DNS failure cannot masquerade as network isolation.
            try:
                with socket.create_connection(('1.1.1.1', 443), timeout=2):
                    pass
            except PermissionError:
                receipt['guard_canaries']['network'] = 'PASS: OS denied socket'
            else:
                raise RuntimeError('OS network denial not demonstrated')
            for value in denied_reads:
                try:
                    with Path(value).open('rb') as stream:
                        stream.read(1)
                except PermissionError:
                    receipt['guard_canaries']['denied_reads'].append(str(value))
                else:
                    raise RuntimeError('Original source/cache read was not denied')
        else:
            receipt['guard_canaries']['network'] = 'NOT_TESTED: use an OS guard for isolation proof'
        # Source restore uses system Git, but no original refs/config/objects.
        receipt['sources'] = helper.restore(artifact / 'sources', destination / 'sources')
        toolchain = destination / 'toolchain'
        toolchain.mkdir()
        for name in ('python', 'uv'):
            folder = toolchain / name
            folder.mkdir()
            with tarfile.open(helper.safe_file(artifact, manifest['toolchain'][name]['file'])) as archive:
                archive.extractall(folder, filter='data')
        python = toolchain / 'python/python/bin/python3'
        uv = toolchain / 'uv/uv-aarch64-apple-darwin/uv'
        run('python-version', [python, '--version'])
        run('uv-version', [uv, '--version'])
        source = destination / 'sources/hermes-agent'
        # uv sync follows uv.lock's remote wheel URLs even with --find-links.
        # Export the frozen graph, verify it, then install its exact hashed
        # wheels without re-resolution. This preserves upstream override choices.
        exported = destination / 'requirements-from-lock.txt'
        run('frozen-export', [uv, 'export', '--frozen', '--no-default-groups',
                             '--no-emit-project', '--no-header', '--offline',
                             '--python', python, '--project', source, '--output-file', exported])
        if digest(exported) != digest(artifact / 'requirements-hermes-base.txt'):
            raise ValueError('Frozen dependency export differs')
        run('create-venv', [uv, 'venv', '--python', python, '--no-python-downloads', source / '.venv'])
        venv_python = source / '.venv/bin/python'
        wheel_options = ['--offline', '--no-index', '--find-links', artifact / 'wheels',
                         '--python', venv_python, '--no-deps']
        run('install-locked-wheels', [uv, 'pip', 'install', *wheel_options,
                                     '--require-hashes', '--requirements', exported])
        run('install-build-requirements', [uv, 'pip', 'install', *wheel_options,
                                          '--requirements', artifact / 'build-requirements.txt'])
        run('build-editable', [uv, 'pip', 'install', *wheel_options,
                               '--no-build-isolation', '--editable', source])
        check = run('dependency-check', [uv, 'pip', 'check', '--python', venv_python], expected=None)
        if check.returncode:
            # Upstream explicitly overrides browser-harness's Pillow pin. All
            # other metadata conflicts still fail; use its retained classifier.
            spec = importlib.util.spec_from_file_location('preserved_pip_check', source / 'pm/pip_check.py')
            policy = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(policy)
            unexpected = policy.unexpected_incompatibilities(check.stdout + check.stderr, source / 'uv.lock')
            if unexpected is None or unexpected:
                raise RuntimeError('Unexpected dependency conflicts')
            receipt['upstream_override_conflicts'] = check.stdout + check.stderr
        # Do not launch host entrypoints; validate native/Python imports and the
        # exact installed package versions against retained wheel metadata.
        smoke = '''import importlib, importlib.metadata as m, json, pathlib, sys
for name in ['openai','pydantic','cryptography','PIL.Image','pillow_heif','resvg_py','nemo_relay','ruamel.yaml','httptools','watchfiles']:
    importlib.import_module(name)
records=json.loads(pathlib.Path(sys.argv[1]).read_text())
for row in records:
    if row.get('build_requirement'): continue
    assert m.version(row['name']) == row['version'], row['name']
print(json.dumps({'native_and_python_imports':'PASS','installed_distributions':len(list(m.distributions())),'locked_runtime_wheels':sum(not row.get('build_requirement',False) for row in records)}))
'''
        smoke_result = run('imports-and-versions', [venv_python, '-I', '-B', '-c', smoke, artifact / 'WHEELS.json'])
        receipt['smoke'] = json.loads(smoke_result.stdout)
        receipt['status'] = 'PASS'
        return receipt
    finally:
        receipt['finished_at'] = datetime.now(timezone.utc).isoformat()
        helper.write_json(destination / 'RESTORE_RECEIPT.json', receipt)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('verify', 'restore'))
    parser.add_argument('--artifact', type=Path, required=True)
    parser.add_argument('--destination', type=Path)
    parser.add_argument('--assert-denied-read', action='append', default=[])
    args = parser.parse_args()
    try:
        if args.command == 'verify':
            _, manifest = verify(args.artifact)
            result = {'ok': True, 'files': len(manifest['files']),
                      'manifest_sha256': digest(args.artifact / 'PRESERVATION.json')}
        else:
            if args.destination is None:
                raise ValueError('--destination required')
            receipt = restore(args.artifact, args.destination, args.assert_denied_read)
            result = {'ok': receipt['status'] == 'PASS', 'receipt': str(args.destination / 'RESTORE_RECEIPT.json'),
                      'smoke': receipt.get('smoke')}
        print(json.dumps(result, indent=2))
        return 0
    except (OSError, ValueError, RuntimeError, KeyError, subprocess.SubprocessError) as exc:
        print(json.dumps({'ok': False, 'error': str(exc)}))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
