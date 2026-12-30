"""ColorOS adbd (com.android.adbd APEX) disables USB-debugging authorisation whenever the
bootloader is unlocked (ro.boot.verifiedbootstate=orange; log "adbd_main device is unlocked, diable
auth."), ignoring ro.adb.secure. AOSP instead reads ro.adb.secure on unlocked/debuggable devices.
Patch: main+0x234 (0xa7524) `cset w19, eq` (w19 = state=="orange") -> `mov w19, wzr`, so adbd takes
the AOSP path: debuggable build -> auth_required = ro.adb.secure.
Usage: python -I patch_adbd.py <adbd in> <adbd out>
"""
import sys, hashlib
src, dst = sys.argv[1:3]
b = bytearray(open(src, 'rb').read())
off, old, new = 0xa7524, bytes.fromhex('f3179f1a'), bytes.fromhex('f3031f2a')
assert b[off:off + 4] == old, b[off:off + 4].hex()
b[off:off + 4] = new
open(dst, 'wb').write(b)
print("patched 0x%x %s -> %s; sha256 %s" % (off, old.hex(), new.hex(), hashlib.sha256(b).hexdigest()))
