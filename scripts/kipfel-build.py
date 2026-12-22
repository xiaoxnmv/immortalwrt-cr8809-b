#!/usr/bin/env python3
"""Metadata and dependency checks shared by full and ImageBuilder builds."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

BASE = '61c3505670f6e0c48ca8fd1a00026744617f6aa6'
REQUIRED = '''ucode-mod-math ucode-mod-digest kmod-dsa kmod-dsa-yt921x
ipq-wifi-xiaomi_cr881x ath11k-firmware-ipq5018-qcn6122 kmod-ath11k-ahb
kmod-qca-nss-dp kmod-qca-nss-drv nss-firmware-ipq50xx hostapd-common
wpad-mesh-mbedtls kmod-mac80211 sing-box-tiny luci-app-homeproxy
luci-i18n-homeproxy-zh-cn luci-i18n-base-zh-cn kmod-nft-tproxy
kmod-nft-socket kmod-tun dnsmasq-full'''.split()
FORBIDDEN = {'sing-box', 'libcronet', 'dnsmasq'}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fingerprint(root):
    # These inputs require new compiled packages, kernel or ImageBuilder tools.
    files = ['configs/kipfel_cr8809_b.config', 'feeds.conf',
             'scripts/kipfel-homeproxy.py', 'target/linux/qualcommax/image/ipq50xx.mk',
             '.github/workflows/kipfel-cr8809-b.yml', 'scripts/kipfel-build.py']
    h = hashlib.sha256(BASE.encode())
    for name in files:
        h.update(name.encode())
        h.update((root / name).read_bytes())
    return h.hexdigest()


def packages(path):
    return {line.split(' - ', 1)[0]: line.split(' - ', 1)[1]
            for line in path.read_text().splitlines() if ' - ' in line}


def check_manifest(folder):
    manifests = list(folder.glob('*cr881x*.manifest'))
    require(len(manifests) == 1, 'Expected one CR881x manifest')
    pkgs = packages(manifests[0])
    require(set(REQUIRED) <= pkgs.keys(), f'Missing packages {set(REQUIRED)-pkgs.keys()}')
    require(not FORBIDDEN & pkgs.keys(), f'Unexpected packages {FORBIDDEN & pkgs.keys()}')
    require(pkgs['sing-box-tiny'].startswith('1.14.10-'), 'Unexpected proxy version')
    require(pkgs['kernel'].startswith('6.18.60~'), 'Unexpected kernel')
    return pkgs


def main():
    p = argparse.ArgumentParser()
    p.add_argument('mode', choices=['config', 'bundle', 'compatible', 'record'])
    p.add_argument('--root', type=Path, default=Path('.'))
    p.add_argument('--output', type=Path)
    p.add_argument('--bundle', type=Path)
    p.add_argument('--commit')
    args = p.parse_args()
    if args.mode == 'config':
        text = (args.root / '.config').read_text()
        for name in REQUIRED:
            require(f'CONFIG_PACKAGE_{name}=y' in text.splitlines(), f'Missing {name}')
        for symbol in ['SING_BOX_TINY_BUILD_QUIC', 'SING_BOX_TINY_BUILD_UTLS',
                       'DSA_YT921X_EXPERIMENTAL_QINQ', 'ATH11K_NSS_MEM_PROFILE_256M',
                       'IB', 'IB_STANDALONE', 'CCACHE']:
            require(f'CONFIG_{symbol}=y' in text.splitlines(), f'Missing {symbol}')
        for name in FORBIDDEN:
            require(f'CONFIG_PACKAGE_{name}=y' not in text.splitlines(), f'Unexpected {name}')
    elif args.mode == 'bundle':
        pkgs = check_manifest(args.output)
        builders = list(args.output.glob('*imagebuilder*.tar.zst'))
        require(len(builders) == 1, 'Expected one standalone ImageBuilder')
        meta = {'schema': 1, 'base': BASE, 'source': args.commit,
                'fingerprint': fingerprint(args.root), 'profile': 'xiaomi_cr881x_nss',
                'packages': pkgs, 'builder': builders[0].name,
                'builder_sha256': hashlib.sha256(builders[0].read_bytes()).hexdigest()}
        (args.output / 'kipfel-builder.json').write_text(json.dumps(meta, indent=2)+'\n')
    elif args.mode == 'compatible':
        meta = json.loads((args.bundle / 'kipfel-builder.json').read_text())
        require(meta['base'] == BASE, 'Rebuild the base after changing kernel sources')
        require(meta['fingerprint'] == fingerprint(args.root),
                'Compiled inputs changed. Run the full build to create a matching ImageBuilder.')
        archive = args.bundle / meta['builder']
        require(archive.name == meta['builder'], 'Invalid builder filename')
        require(hashlib.sha256(archive.read_bytes()).hexdigest() == meta['builder_sha256'],
                'ImageBuilder checksum mismatch')
        print('ImageBuilder and compiled inputs match')
    else:
        pkgs = check_manifest(args.output)
        if args.bundle:
            meta = json.loads((args.bundle/'kipfel-builder.json').read_text())
            require(pkgs == meta['packages'], 'Fast build must retain the base package versions')
        (args.output/'kipfel-source-commit.txt').write_text(args.commit+'\n')
        (args.output/'r6-source-commit.txt').write_text(BASE+'\n')
        for name in ['factory.ubi', 'sysupgrade.bin']:
            require(any(args.output.glob('*cr881x*'+name)), f'Missing {name}')
        print('Firmware manifest verified')


if __name__ == '__main__':
    main()
