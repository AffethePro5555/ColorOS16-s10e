"""Minimal read-only ext4 reader (extents, inline data, xattrs)."""
import struct, stat, sys, json

class Ext4:
    def __init__(self, path):
        self.f = open(path, 'rb')
        sb = self._rd(1024, 1024)
        self.sb = sb
        self.inodes, self.blocks_lo = struct.unpack_from('<II', sb, 0)
        self.free_blocks = struct.unpack_from('<I', sb, 12)[0]
        self.first_data = struct.unpack_from('<I', sb, 20)[0]
        self.bs = 1024 << struct.unpack_from('<I', sb, 24)[0]
        self.bpg = struct.unpack_from('<I', sb, 32)[0]
        self.ipg = struct.unpack_from('<I', sb, 40)[0]
        self.isize = struct.unpack_from('<H', sb, 88)[0]
        self.compat, self.incompat, self.rocompat = struct.unpack_from('<III', sb, 92)
        self.label = sb[120:136].rstrip(b'\0').decode('latin1')
        self.lastmnt = sb[136:200].rstrip(b'\0').decode('latin1')
        self.desc = struct.unpack_from('<H', sb, 254)[0] if self.incompat & 0x80 else 32
        if self.desc == 0: self.desc = 32
        self.icache = {}

    def _rd(self, off, n):
        self.f.seek(off); return self.f.read(n)

    def block(self, b, n=1): return self._rd(b * self.bs, n * self.bs)

    def inode(self, ino):
        if ino in self.icache: return self.icache[ino]
        g, i = divmod(ino - 1, self.ipg)
        gd = self._rd((self.first_data + 1) * self.bs + g * self.desc, self.desc)
        tbl = struct.unpack_from('<I', gd, 8)[0]
        if self.desc >= 64: tbl |= struct.unpack_from('<I', gd, 40)[0] << 32
        raw = self._rd(tbl * self.bs + i * self.isize, self.isize)
        d = {}
        d['mode'], uid, slo, _at, _ct, mt, _dt, gid, d['links'], _bl, d['flags'] = struct.unpack_from('<HHIIIIIHHII', raw, 0)
        d['uid'] = uid | struct.unpack_from('<H', raw, 120)[0] << 16
        d['gid'] = gid | struct.unpack_from('<H', raw, 122)[0] << 16
        d['size'] = slo | struct.unpack_from('<I', raw, 108)[0] << 32
        d['mtime'] = mt
        d['iblock'] = raw[40:100]
        d['raw'] = raw
        d['acl'] = struct.unpack_from('<I', raw, 104)[0] | struct.unpack_from('<H', raw, 118)[0] << 32
        self.icache[ino] = d
        return d

    def _extents(self, node):
        magic, n, _m, depth, _g = struct.unpack_from('<HHHHI', node, 0)
        assert magic == 0xF30A, hex(magic)
        for k in range(n):
            o = 12 + 12 * k
            if depth == 0:
                lb, ln, hi, lo = struct.unpack_from('<IHHI', node, o)
                uninit = ln > 32768
                yield lb, (ln - 32768 if uninit else ln), (hi << 32 | lo), uninit
            else:
                _lb, lo, hi, _u = struct.unpack_from('<IIHH', node, o)
                yield from self._extents(self.block(hi << 32 | lo))

    def chunks(self, d):
        """yield (logical_offset, bytes)"""
        if d['flags'] & 0x10000000:
            data = d['iblock'] + self.xattrs(d).get('system.data', b'')
            yield 0, data[:d['size']]; return
        if d['flags'] & 0x80000:
            ex = sorted(self._extents(d['iblock']))
        else:
            ex = self._legacy(d)
        for lb, ln, pb, un in ex:
            off = lb * self.bs
            done = 0
            while done < ln:
                c = min(2048, ln - done)
                o = off + done * self.bs
                if o >= d['size']: break
                b = b'\0' * (c * self.bs) if un else self.block(pb + done, c)
                yield o, b[:d['size'] - o]
                done += c

    def _legacy(self, d):
        p = struct.unpack('<15I', d['iblock']); out = []
        nb = (d['size'] + self.bs - 1) // self.bs
        def add(lb, b):
            if b: out.append((lb, 1, b, False))
        for i in range(min(12, nb)): add(i, p[i])
        per = self.bs // 4
        def ind(b, lvl, base):
            if not b or base >= nb: return
            for i, x in enumerate(struct.unpack('<%dI' % per, self.block(b))):
                if lvl == 0: add(base + i, x)
                else: ind(x, lvl - 1, base + i * per ** lvl)
        ind(p[12], 0, 12); ind(p[13], 1, 12 + per); ind(p[14], 2, 12 + per + per * per)
        return out

    def read(self, d, limit=None):
        n = d['size'] if limit is None else min(limit, d['size'])
        buf = bytearray(n)
        for o, b in self.chunks(d):
            if o >= n: break
            e = min(n, o + len(b)); buf[o:e] = b[:e - o]
        return bytes(buf)

    def xattrs(self, d):
        pre = {1: 'user.', 2: 'system.posix_acl_access', 3: 'system.posix_acl_default', 4: 'trusted.', 6: 'security.', 7: 'system.'}
        out = {}
        def parse(buf, start, base):
            o = start
            while o + 16 <= len(buf):
                nl, idx, vo, vi, vs, _h = struct.unpack_from('<BBHIII', buf, o)
                if nl == 0 and idx == 0: break
                name = pre.get(idx, '?%d.' % idx) + buf[o + 16:o + 16 + nl].decode('latin1')
                out[name] = buf[base + vo:base + vo + vs]
                o += (16 + nl + 3) & ~3
        raw = d['raw']
        if self.isize > 128:
            ex = struct.unpack_from('<H', raw, 128)[0]
            s = 128 + ex
            if s + 4 <= self.isize and struct.unpack_from('<I', raw, s)[0] == 0xEA020000:
                parse(raw, s + 4, s + 4)
        if d['acl']:
            b = self.block(d['acl'])
            if struct.unpack_from('<I', b, 0)[0] == 0xEA020000: parse(b, 32, 0)
        return out

    def ls(self, d):
        data = self.read(d); o = 0; res = []
        if d['flags'] & 0x10000000: o = 4
        while o + 8 <= len(data):
            ino, rl, nl, _t = struct.unpack_from('<IHBB', data, o)
            if rl < 8: break
            if ino and nl:
                n = data[o + 8:o + 8 + nl].decode('utf-8', 'replace')
                if n not in ('.', '..'): res.append((n, ino))
            o += rl
        return res

    def link(self, d):
        if d['size'] < 60 and not d['flags'] & 0x80000: return d['iblock'][:d['size']].decode('utf-8', 'replace')
        return self.read(d).decode('utf-8', 'replace')

    def walk(self, ino=2, path=''):
        d = self.inode(ino)
        for n, i in sorted(self.ls(d)):
            c = self.inode(i); p = path + '/' + n
            yield p, i, c
            if stat.S_ISDIR(c['mode']): yield from self.walk(i, p)

    def lookup(self, path, follow=True, depth=0):
        ino = 2; cur = ''
        parts = [x for x in path.split('/') if x]
        for k, part in enumerate(parts):
            m = dict(self.ls(self.inode(ino)))
            if part not in m: return None
            ino = m[part]; d = self.inode(ino)
            if stat.S_ISLNK(d['mode']) and (follow or k < len(parts) - 1):
                if depth > 12: return None
                t = self.link(d)
                np = t if t.startswith('/') else cur + '/' + t
                return self.lookup(np + '/' + '/'.join(parts[k + 1:]), follow, depth + 1)
            cur += '/' + part
        return ino

    def cat(self, path):
        i = self.lookup(path)
        return None if i is None else self.read(self.inode(i))
