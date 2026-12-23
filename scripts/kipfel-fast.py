#!/usr/bin/env python3
"""Repack an already compiled, matching CR8809 base using ImageBuilder."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tarfile
import time


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--bundle', type=Path, required=True)
    p.add_argument('--work', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    repo = Path.cwd()
    subprocess.run(['python3', 'scripts/kipfel-build.py', 'compatible',
                    '--bundle', str(args.bundle)], check=True)
    meta = json.loads((args.bundle/'kipfel-builder.json').read_text())
    args.work.mkdir(parents=True, exist_ok=False)
    # Python 3.12's data filter rejects unsafe archive paths and escaping links.
    process = subprocess.Popen(['zstd', '-dc', str(args.bundle/meta['builder'])], stdout=subprocess.PIPE)
    with tarfile.open(fileobj=process.stdout, mode='r|') as archive:
        def filter_member(member, destination):
            # The original builder records two source-tree helper paths.
            helpers = {'xxd': 'xxdi.pl', 'ldconfig': 'noop.sh'}
            name = Path(member.name).name
            if member.issym() and name in helpers and member.linkname.endswith('/scripts/'+helpers[name]):
                member = member.replace(linkname='../../../scripts/'+helpers[name])
            # Bundled host tools may refer to standard runner executables.
            if member.issym() and member.linkname.startswith(('/usr/bin/', '/bin/')):
                tool = Path(member.linkname)
                if '/staging_dir/host/bin/' not in member.name or not tool.is_file():
                    raise ValueError('Unexpected host tool link '+member.name)
                # Create this reviewed link after normal archive extraction.
                links.append((member.name, member.linkname))
                return None
            return tarfile.data_filter(member, destination)
        links = []
        archive.extractall(args.work, filter=filter_member)
        for name, target in links:
            link = args.work/name
            if not link.resolve().is_relative_to(args.work.resolve()):
                raise ValueError('Host tool path escaped archive')
            link.symlink_to(target)
    process.stdout.close()
    if process.wait() != 0:
        raise ValueError('ImageBuilder decompression failed')
    builders = list(args.work.glob('*imagebuilder*'))
    if len(builders) != 1:
        raise ValueError('Expected one ImageBuilder directory')
    builder = builders[0].resolve()
    if not (builder/'Makefile').is_file():
        raise ValueError('Missing ImageBuilder Makefile')
    overlay = builder/'kipfel-files'
    shutil.copytree(repo/'files', overlay)
    # Upgrade script is a base-files source file, so include it in the overlay.
    target = overlay/'lib/upgrade/mi_dualboot.sh'
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(repo/'target/linux/qualcommax/ipq50xx/base-files/lib/upgrade/mi_dualboot.sh', target)
    for f in (overlay/'etc/uci-defaults').glob('*'):
        f.chmod(0o755)
    keys = builder/'keys'
    keys.mkdir(exist_ok=True)
    private = keys/'local-private-key.pem'
    # Only the temporary index signing key is generated. Package verification
    # continues using the original base's bundled public keys.
    subprocess.run(['openssl', 'ecparam', '-name', 'prime256v1', '-genkey',
                    '-noout', '-out', str(private)], check=True)
    private.chmod(0o600)
    subprocess.run(['openssl', 'ec', '-in', str(private), '-pubout', '-out',
                    str(keys/'local-public-key.pem')], check=True)
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    names = ' '.join(meta['packages'])
    # The ImageBuilder recursively invokes make without all command overrides.
    # Remove its fallback defaults using the supported PACKAGES interface.
    defaults = subprocess.check_output(['make', 'info'], cwd=builder, text=True)
    import re
    listed = re.findall(r'(?:Default Packages:|Packages:) ([^\n]+)', defaults)
    extras = {p for line in listed for p in line.split() if not p.startswith('-')}
    names += ' ' + ' '.join('-'+p for p in sorted(extras-set(meta['packages'])))
    started = time.monotonic()
    subprocess.run(['make', 'image', 'PROFILE='+meta['profile'], 'PACKAGES='+names, 'BUILD_PACKAGES='+names,
                    'FILES='+str(overlay), 'BIN_DIR='+str(output)], cwd=builder, check=True)
    print(f'ImageBuilder image generation took {time.monotonic()-started:.1f} seconds')
    subprocess.run(['python3', 'scripts/kipfel-build.py', 'record', '--output',
                    str(output), '--bundle', str(args.bundle), '--commit',
                    subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()], check=True)


if __name__ == '__main__':
    main()
