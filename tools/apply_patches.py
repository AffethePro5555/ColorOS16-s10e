"""Apply the S10e patches to files from the original port image.

    python -I tools/apply_patches.py <original system.img> <output folder> [folder with extra files]

Reads the original image (read-only) and writes only the patched and added files to the output folder,
using the same paths as on the phone. It does not build a flashable image; see docs/CHANGES.md.
Every input and every result is checked against a SHA-256 in patches/patches.json.

Some inputs are not directly in the image: files inside APEX modules, files from the phone's own vendor
partition and libraries from the TrebleDroid GSI. Put them in the extra folder under the file name shown
in the list; missing ones are skipped and reported.
"""
import hashlib, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from ext4ro import Ext4

PATCHES = os.path.join(os.path.dirname(HERE), 'patches')


def sha(b): return hashlib.sha256(b).hexdigest()


def own(name):
    with open(os.path.join(PATCHES, *name.split('/')), 'rb') as f: return f.read()


def apply(p, data):
    kind = p['type']
    if kind == 'bytes':
        b = bytearray(data)
        for off, new in p['edits']: new = bytes.fromhex(new); b[off:off + len(new)] = new
        return bytes(b)
    if kind == 'lines':
        a = data.replace(b'\r\n', b'\n').decode('utf-8').split('\n')
        for start, end, new in reversed(p['hunks']): a[start:end] = new
        return '\n'.join(a).encode('utf-8')
    if kind == 'json':
        doc = json.loads(data)
        for *keys, last, value in p['set']:
            node = doc
            for k in keys: node = node[k]
            if last == '+': node.append(value)
            else: node[last] = value
        return json.dumps(doc, indent=2).encode('utf-8')
    if kind == 'append': return data + own(p['file'])
    if kind == 'file': return own(p['file'])
    if kind in ('copy', 'external'): return data
    raise ValueError(kind)


def main(img, out, extra=None):
    with open(os.path.join(PATCHES, 'patches.json'), encoding='utf-8') as f: patches = json.load(f)['patches']
    e = Ext4(img); done = skipped = 0
    for p in patches:
        src = p.get('source', p['path']); data = b''
        if p['type'] != 'file':
            if p.get('from') == 'extra':
                f = os.path.join(extra, src) if extra else ''
                if not os.path.isfile(f): print('skipped ', p['path'], '- needs', src, '-', p['where']); skipped += 1; continue
                with open(f, 'rb') as g: data = g.read()
            else: data = e.cat(src)
            if data is None or sha(data) != p['sha256_before']: sys.exit('stopped: %s is not the expected original file' % src)
        new = apply(p, data)
        if sha(new) != p['sha256_after']: sys.exit('stopped: wrong result for ' + p['path'])
        dst = os.path.join(out, *p['path'].strip('/').split('/')); os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, 'wb') as g: g.write(new)
        print('patched ' if p['type'] != 'file' else 'added   ', p['path']); done += 1
    print('%d files written and verified, %d skipped' % (done, skipped))


if __name__ == '__main__':
    if len(sys.argv) not in (3, 4): sys.exit(__doc__)
    main(*sys.argv[1:])
