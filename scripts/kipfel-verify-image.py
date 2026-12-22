#!/usr/bin/env python3
"""Check the shipped UBI, sysupgrade rootfs and hardware files, then run ARM tools."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile

from dissect.squashfs import SquashFS
from importlib.machinery import SourceFileLoader

checks = SourceFileLoader('kipfel_build', str(Path(__file__).with_name('kipfel-build.py'))).load_module()


def one(folder, glob):
    found = list(folder.glob(glob))
    checks.require(len(found) == 1, f'Expected one file for {glob}')
    return found[0]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    p = argparse.ArgumentParser()
    p.add_argument('folder', type=Path)
    p.add_argument('--emulate', action='store_true')
    args = p.parse_args()
    folder = args.folder
    checks.check_manifest(folder)
    factory = one(folder, '*cr881x*factory.ubi')
    upgrade = one(folder, '*cr881x*sysupgrade.bin')
    sums = {x.split()[-1].lstrip('*./'): x.split()[0] for x in (folder/'sha256sums').read_text().splitlines()}
    for f in (factory, upgrade):
        checks.require(sha(f.read_bytes()) == sums[f.name], f'Checksum mismatch {f.name}')
    data = factory.read_bytes()
    checks.require(len(data) < 116*1024*1024 and len(data) % 131072 == 0, 'Invalid UBI size')
    with tarfile.open(upgrade) as archive:
        raw = archive.extractfile('sysupgrade-xiaomi_cr881x/root').read()
        kernel = archive.extractfile('sysupgrade-xiaomi_cr881x/kernel').read()
    volumes = {}
    for offset in range(0, len(data), 131072):
        block = data[offset:offset+131072]
        checks.require(block[:4] == b'UBI#', 'Missing UBI EC header')
        vid = int.from_bytes(block[16:20], 'big')
        start = int.from_bytes(block[20:24], 'big')
        checks.require(block[vid:vid+4] == b'UBI!', 'Missing VID header')
        vol = int.from_bytes(block[vid+8:vid+12], 'big')
        logical = int.from_bytes(block[vid+12:vid+16], 'big')
        volumes.setdefault(vol, {})[logical] = block[start:]
    used = int.from_bytes(raw[40:48], 'little')
    checks.require(0 < used <= len(raw), 'Invalid squashfs length')
    for content in (kernel, raw[:used]):
        checks.require(any(b''.join(v[k] for k in sorted(v)).startswith(content) for v in volumes.values()),
                       'Factory and sysupgrade contents differ')
    baseline = json.loads(Path(__file__).with_name('kipfel-hardware.json').read_text())
    pos = kernel.index(bytes.fromhex('d00dfeed'), 16)
    size = int.from_bytes(kernel[pos+4:pos+8], 'big')
    checks.require(sha(kernel[pos:pos+size]) == baseline['dtb_sha256'], 'Device tree differs from tested R6')
    fs = SquashFS(io.BytesIO(raw))
    for path in baseline['paths']:
        fs.get(path)
    for path, expected in baseline['firmware_sha256'].items():
        checks.require(sha(fs.get(path).open().read()) == expected, f'Radio firmware changed {path}')
    required = {
        '/etc/cr881x-merged-layout': b'cr8809-b-rootfs-116m-v1',
        '/lib/upgrade/mi_dualboot.sh': b'CI_SKIP_KERNEL_MTD=1',
        '/etc/init.d/homeproxy': b'GOMEMLIMIT=24MiB',
        '/etc/config/homeproxy': b"routing_mode 'global'",
        '/usr/lib/ucode/math.so': b'\x7fELF',
        '/usr/lib/lua/luci/i18n/homeproxy.zh-cn.lmo': None,
        '/usr/lib/lua/luci/i18n/kipfel-custom.zh-cn.lmo': None,
        '/etc/uci-defaults/99-kipfel-local': '简体中文'.encode(),
        '/etc/nftables.d/91-kipfel.nft': b'counter reject',
        '/usr/bin/sing-box': b'with_quic',
    }
    for path, marker in required.items():
        body = fs.get(path).open().read()
        checks.require(body and (marker is None or marker in body), f'Missing image content {path}')
    script = fs.get('/etc/init.d/homeproxy').open().read()
    checks.require(b'if pidof sing-box' not in script, 'Old process guard in image')
    checks.require(b'with_utls' in fs.get('/usr/bin/sing-box').open().read(), 'Missing uTLS')
    results = {'hardware_files': len(baseline['paths']), 'device_tree': 'R6 exact match',
               'source': (folder/'kipfel-source-commit.txt').read_text().strip(),
               'sha256': {f.name: sha(f.read_bytes()) for f in (factory, upgrade)}}
    if args.emulate:
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            (target/'root.sqfs').write_bytes(raw)
            subprocess.run(['sudo', 'unsquashfs', '-quiet', '-no-progress', '-d', str(target/'root'),
                            str(target/'root.sqfs')], check=True)
            root = target/'root'
            import os
            subprocess.run(['sudo', 'chown', '-R', f'{os.getuid()}:{os.getgid()}', str(root)], check=True)
            (root/'tmp').mkdir(exist_ok=True)
            shutil.copy2('/usr/bin/qemu-aarch64-static', root/'tmp/qemu')
            subprocess.run(['sudo', 'chroot', str(root), '/tmp/qemu', '/usr/bin/ucode', '-e',
                            "import { isnan } from 'math'; if (!isnan(0/0)) die('math test'); print('ucode math OK\\n');"], check=True)
            subprocess.run(['sudo', 'chroot', str(root), '/tmp/qemu', '/usr/bin/sing-box', 'version'], check=True)
            results['ARM_execution'] = 'ucode math import and sing-box version passed'
    (folder/'kipfel-verification.json').write_text(json.dumps(results, indent=2)+'\n')
    print(json.dumps(results, indent=2))


if __name__ == '__main__':
    main()
