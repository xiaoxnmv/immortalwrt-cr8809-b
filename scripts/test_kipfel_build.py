import importlib.util
from pathlib import Path
import shutil
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('kipfel_build', Path(__file__).with_name('kipfel-build.py'))
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class BuildChecks(unittest.TestCase):
    def test_missing_board_driver_and_math_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/'test-cr881x.manifest'
            pkgs = {x: '1-r1' for x in module.REQUIRED}
            pkgs.update(kernel='6.18.60~test-r1', **{'sing-box-tiny': '1.14.10-r1'})
            def save():
                p.write_text(''.join(f'{k} - {v}\n' for k, v in pkgs.items()))
            save()
            module.check_manifest(Path(d))
            for name in ('kmod-dsa-yt921x', 'ucode-mod-math'):
                value = pkgs.pop(name)
                save()
                with self.assertRaises(ValueError):
                    module.check_manifest(Path(d))
                pkgs[name] = value
            pkgs['sing-box'] = '1-r1'
            save()
            with self.assertRaises(ValueError):
                module.check_manifest(Path(d))

    def test_overlay_changes_can_repack_but_compiler_inputs_cannot(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            for name in ('configs/kipfel_cr8809_b.config', 'feeds.conf', 'scripts/kipfel-homeproxy.py',
                         'target/linux/qualcommax/image/ipq50xx.mk',
                         '.github/workflows/kipfel-cr8809-b.yml', 'scripts/kipfel-build.py'):
                path = root/name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text('pinned')
            first = module.fingerprint(root)
            (root/'files').mkdir()
            (root/'files/chinese.txt').write_text('中文', encoding='utf8')
            self.assertEqual(first, module.fingerprint(root))
            (root/'feeds.conf').write_text('new revision')
            self.assertNotEqual(first, module.fingerprint(root))


if __name__ == '__main__':
    unittest.main()
