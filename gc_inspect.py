#!/usr/bin/env python3
"""Read-only report on a GameCube disc image (.iso/.gcm).
   python3 gc_inspect.py disc.iso gc-report.txt
The report has names, sizes and offsets only, no game data."""
import hashlib
import struct
import sys

path, out = sys.argv[1], sys.argv[2]
f = open(path, 'rb')


def at(offset, size):
    f.seek(offset)
    return f.read(size)


def u32(offset):
    return struct.unpack('>I', at(offset, 4))[0]


def text(raw):
    return raw.split(b'\0')[0].decode('latin1')


lines = []
lines.append('game_id=%s disc=%d version=%d' % (text(at(0, 6)), at(6, 1)[0], at(7, 1)[0]))
lines.append('title=%s' % text(at(0x20, 0x40)))
lines.append('gc_magic=%08X wii_magic=%08X' % (u32(0x1C), u32(0x18)))
size = f.seek(0, 2)
lines.append('image_bytes=%d' % size)
h = hashlib.sha256()
f.seek(0)
for chunk in iter(lambda: f.read(1 << 22), b''):
    h.update(chunk)
lines.append('image_sha256=%s' % h.hexdigest())

dol_offset, fst_offset, fst_size = u32(0x420), u32(0x424), u32(0x428)
lines.append('dol_offset=%d fst_offset=%d fst_size=%d' % (dol_offset, fst_offset, fst_size))

header = at(dol_offset, 0x100)
t_off = struct.unpack('>7I', header[0x00:0x1C])
d_off = struct.unpack('>11I', header[0x1C:0x48])
t_addr = struct.unpack('>7I', header[0x48:0x64])
d_addr = struct.unpack('>11I', header[0x64:0x90])
t_len = struct.unpack('>7I', header[0x90:0xAC])
d_len = struct.unpack('>11I', header[0xAC:0xD8])
bss_addr, bss_len, entry = struct.unpack('>3I', header[0xD8:0xE4])
lines.append('main.dol entry=%08X bss=%08X+%X' % (entry, bss_addr, bss_len))
dol_total = 0x100
for kind, offs, addrs, lens in (('text', t_off, t_addr, t_len), ('data', d_off, d_addr, d_len)):
    for i, (o, a, n) in enumerate(zip(offs, addrs, lens)):
        if n:
            lines.append('  %s%d addr=%08X size=%d' % (kind, i, a, n))
            dol_total = max(dol_total, o + n)
lines.append('main.dol bytes=%d' % dol_total)

fst = at(fst_offset, fst_size)
count = struct.unpack('>I', fst[8:12])[0]
names = fst[count * 12:]


def entry_at(i):
    a, b, c = struct.unpack('>III', fst[i * 12:i * 12 + 12])
    return a >> 24, a & 0xFFFFFF, b, c


files = []


def walk(index, end, prefix):
    while index < end:
        is_dir, name_off, off, length = entry_at(index)
        name = text(names[name_off:name_off + 256])
        if is_dir:
            walk(index + 1, length, prefix + name + '/')
            index = length
        else:
            files.append((prefix + name, off, length))
            index += 1


walk(1, count, '')
lines.append('')
lines.append('files=%d' % len(files))
for ext in ('.rel', '.dol', '.bin', '.arc', '.sam', '.pak'):
    lines.append('%s files: %d' % (ext, sum(1 for n, _, _ in files if n.lower().endswith(ext))))
lines.append('')
lines.append('FILES (path offset bytes):')
lines += ['%s %d %d' % item for item in sorted(files)]
open(out, 'w').write('\n'.join(lines) + '\n')
print('\n'.join(lines[:16]))
