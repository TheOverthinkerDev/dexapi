"""Minimal DEX reader: classes (super, interfaces, methods) and referenced methods.

python -I dexapi.py check LIB.apk APP.apk [APP.apk ...] [--prefix Lcom/xiaomi/continuity/]
    For every method an APP references on a class under PREFIX that the APP does not define
    itself (so it must come from LIB at runtime), report whether LIB defines it (class or
    superclass chain inside LIB). Also lists classes the APP bundles under PREFIX.
python -I dexapi.py diff OLD.apk NEW.apk [--prefix ...]
    Methods/classes present in NEW but missing in OLD (public API added in NEW).
"""
import struct
import sys
import zipfile


def uleb(b, o):
    r = s = 0
    while True:
        x = b[o]; o += 1
        r |= (x & 0x7F) << s
        if x < 0x80:
            return r, o
        s += 7


class Dex:
    def __init__(self, b):
        self.b = b
        h = struct.unpack_from("<8I", b, 0x38)  # string_ids..type_ids..proto..field..method..class
        (self.str_n, self.str_o, self.type_n, self.type_o, self.proto_n, self.proto_o,
         self.field_n, self.field_o) = h
        self.meth_n, self.meth_o, self.cls_n, self.cls_o = struct.unpack_from("<4I", b, 0x58)
        self._s = {}

    def s(self, i):
        if i in self._s:
            return self._s[i]
        off = struct.unpack_from("<I", self.b, self.str_o + 4 * i)[0]
        _, o = uleb(self.b, off)
        e = self.b.index(b"\0", o)
        v = self.b[o:e].decode("utf-8", "replace")
        self._s[i] = v
        return v

    def t(self, i):
        return self.s(struct.unpack_from("<I", self.b, self.type_o + 4 * i)[0])

    def tlist(self, off):
        if off == 0:
            return []
        n = struct.unpack_from("<I", self.b, off)[0]
        return [self.t(struct.unpack_from("<H", self.b, off + 4 + 2 * k)[0]) for k in range(n)]

    def proto(self, i):
        _, ret, params = struct.unpack_from("<III", self.b, self.proto_o + 12 * i)
        return "(" + "".join(self.tlist(params)) + ")" + self.t(ret)

    def method(self, i):
        c, p, n = struct.unpack_from("<HHI", self.b, self.meth_o + 8 * i)
        return self.t(c), self.s(n), self.proto(p)

    def methods(self):
        for i in range(self.meth_n):
            yield self.method(i)

    def classes(self):
        for k in range(self.cls_n):
            (ci, acc, sup, ifo, _src, _ann, data, _sv) = struct.unpack_from("<8I", self.b, self.cls_o + 32 * k)
            name = self.t(ci)
            supn = self.t(sup) if sup != 0xFFFFFFFF else None
            ifs = self.tlist(ifo)
            ms = set()
            if data:
                o = data
                sf, o = uleb(self.b, o); inf, o = uleb(self.b, o)
                dm, o = uleb(self.b, o); vm, o = uleb(self.b, o)
                for _ in range(sf + inf):
                    _, o = uleb(self.b, o); _, o = uleb(self.b, o)
                for cnt in (dm, vm):
                    idx = 0
                    for _ in range(cnt):
                        d, o = uleb(self.b, o); _, o = uleb(self.b, o); _, o = uleb(self.b, o)
                        idx += d
                        _, mn, mp = self.method(idx)
                        ms.add((mn, mp))
            yield name, supn, ifs, ms


def load(apk):
    z = zipfile.ZipFile(apk)
    return [Dex(z.read(n)) for n in z.namelist() if n.startswith("classes") and n.endswith(".dex")]


def class_table(dexes):
    tab = {}
    for d in dexes:
        for name, sup, ifs, ms in d.classes():
            tab.setdefault(name, (sup, ifs, ms))
    return tab


def has_method(tab, cls, name, proto, seen=None):
    seen = seen or set()
    while cls and cls in tab and cls not in seen:
        seen.add(cls)
        sup, ifs, ms = tab[cls]
        if (name, proto) in ms:
            return True
        for i in ifs:
            if has_method(tab, i, name, proto, seen):
                return True
        cls = sup
    return False


def check(lib, apps, prefix):
    libtab = class_table(load(lib))
    for app in apps:
        dexes = load(app)
        apptab = class_table(dexes)
        bundled = sorted(c for c in apptab if c.startswith(prefix))
        refs = set()
        for d in dexes:
            for c, n, p in d.methods():
                if c.startswith(prefix) and c not in apptab:
                    refs.add((c, n, p))
        miss_cls = sorted({c for c, _, _ in refs if c not in libtab})
        miss = sorted((c, n, p) for c, n, p in refs if c in libtab and not has_method(libtab, c, n, p))
        print(f"== {app.split('/')[-1]}: bundles {len(bundled)} {prefix} classes, {len(refs)} refs to library")
        for c in miss_cls:
            print("   MISSING CLASS ", c)
        for c, n, p in miss:
            print("   MISSING METHOD", f"{c}->{n}{p}")


def diff(old, new, prefix):
    o, n = class_table(load(old)), class_table(load(new))
    for c in sorted(n):
        if not c.startswith(prefix):
            continue
        if c not in o:
            print("NEW CLASS ", c)
            continue
        for m in sorted(n[c][2] - o[c][2]):
            if not m[0].startswith("lambda$") and "$" not in m[0]:
                print("NEW METHOD", f"{c}->{m[0]}{m[1]}")
    gone = sorted(c for c in o if c.startswith(prefix) and c not in n)
    for c in gone:
        print("GONE CLASS", c)


if __name__ == "__main__":
    args = sys.argv[1:]
    prefix = "Lcom/xiaomi/continuity/"
    if "--prefix" in args:
        i = args.index("--prefix"); prefix = args[i + 1]; del args[i:i + 2]
    if args[0] == "check":
        check(args[1], args[2:], prefix)
    elif args[0] == "diff":
        diff(args[1], args[2], prefix)
