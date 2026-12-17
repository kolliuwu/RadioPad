#!/usr/bin/env python3
"""Turn a RingPad checkout into the Jet Set Radio (PAL V1.002) experiment.
Run once from the repository root. Stops if any expected text is missing."""
import json
import re
from pathlib import Path

RELEASE = 'Jet Set Radio PAL V1.002'
PRODUCT = 'MK-5105850'
GDI_SHA = '24385e23260eb03a9f191450c361ebb75c7ed46be56999c73f739ade0d09d258'
TRACKS = [
    (1, 0, 4, 16075920, '3481a421b5a722ecf86f505cbf84d7a96e06724b1b0a99ee067cca1bf708abb3'),
    (2, 6835, 0, 14347200, '481815811decf999f119a991c8d5d64cffaa3c8a81f41e3aedc8dad80444bf40'),
    (3, 45000, 4, 1185760800, 'd5563dbd127bea7957b3f90a0412fd314de9e246b801d2b6a41e5627062c5724'),
]


def sub(path, old, new, count=1):
    file = Path(path)
    text = file.read_text()
    found = len(re.findall(old, text, re.S))
    if found != count if count else found == 0:
        raise SystemExit(f'{path}: expected {count or "some"} of {old!r}, found {found}')
    file.write_text(re.sub(old, lambda m: new, text, flags=re.S))


# 1. Which disc is accepted (build script and app).
identity = Path('config/game-identity.json')
data = json.loads(identity.read_text())
data['supported'] = {
    'release': RELEASE, 'product': PRODUCT, 'format': 'GDI with three referenced tracks',
    'gdi_sha256': GDI_SHA,
    'tracks': [dict(n=n, lba=l, type=t, sector_size=2352, bytes=b, sha256=s) for n, l, t, b, s in TRACKS],
}
data.pop('verified', None)
identity.write_text(json.dumps(data, indent=2) + '\n')

cpp = '\n'.join(f'            {{{n}, {l}, {t}, 2352, {b}ull, "{s}"}},' for n, l, t, b, s in TRACKS)
sub('port/game/GameImport.cpp', r'static const GameIdentity identity\{.*?\n    \};',
    f'static const GameIdentity identity{{\n        "{RELEASE}",\n        "{PRODUCT}",\n'
    f'        "{GDI_SHA}",\n        {{{{\n{cpp}\n        }}}},\n    }};')

# 2. Where the code is.
sub('scripts/recomp/discover_blocks.py', r"RESIDENT = \(\(.*?\)\)\n",
    "RESIDENT = (('1ST_READ.BIN', 0x8C010000), ('JET_PAL.BIN', 0x8C010000), ('JET.BIN', 0x8C010000))\n")
sub('scripts/recomp/discover_blocks.py', r"blocks = discover\(modules, seeds, Decoder\(\)\)",
    "blocks = discover(modules, seeds + [(m.base, m) for m in modules if m.resident], Decoder())")
Path('config/code-modules.txt').write_text('# Jet Set Radio: no compressed code modules listed.\n')

# 3. Fix: with no recorded blocks, the last static table would be dropped.
sub('scripts/recomp/generate_blocks.py', r"or \['\\t\{nullptr, 0\},'\]\n",
    "or ([] if static_chunks else ['\\t{nullptr, 0},'])\n")

# 4. Build from a static scan only (no Sonic recording).
sub('scripts/build-personal.py', r"    header = \(ROOT / 'config/recomp-blocks.txt'\).*?'--static', static\)\n",
    """    manifest.write_text('# ringpad-trace v1: pc nops cycles ops...\\n')
    run(sys.executable, ROOT / 'scripts/recomp/discover_blocks.py', 'run', gdi, '--out', static)
    run(sys.executable, ROOT / 'scripts/recomp/generate_blocks.py', manifest, '--manifest', manifest,
        '--out', recomp, '--static', static)
""")
sub('scripts/build-personal.py', r"    expected = f'\{expected\}\+\{expected_static\}'\n",
    """    index = (recomp / 'sp_aot_index.cpp').read_text()
    expected = index.split('sp_aot_manifest_id[] = "')[1].split('"')[0]
""")

# 5. Names, so it installs beside the real RingPad.
sub('CMakeLists.txt', r'com\.chrissotraidis\.ringpad', 'com.radiopad.app', 0)
sub('port/apple/ios/Info.plist.in', r'<key>CFBundleDisplayName</key>\s*<string>RingPad</string>',
    '<key>CFBundleDisplayName</key>\n\t<string>RadioPad</string>')
for app_file in ('port/apple/ios/RingPadApp.mm', 'port/apple/ios/SPPortMenu.mm'):
    sub(app_file, 'Sonic Adventure PAL v1\\.003|Sonic Adventure(?=[ ])', 'Jet Set Radio', 0)

# 6. Speed: let idle wait loops be skipped in statically found code too.
sub('scripts/recomp/generate_blocks.py', r"\{len\(ops\)\}, 0, 0, k_\{i\}, z_\{i\}",
    "{len(ops)}, 0, {1 if emitter.pure_self_loop(uses[ops][0], ops) else 0}, k_{i}, z_{i}")

print('Patched for', RELEASE)
