"""S10e fixes for ColorOS 16 services.jar, patched in place (same-size dex edits).

classes2.dex -- brightness:
1. LocalDisplayAdapter$LocalDisplayDevice.loadDisplayDeviceConfig: OPLUS forces
   BacklightAdapter.setForceSurfaceControl(true) -> brightness goes to SurfaceFlinger/HWC, but
   Samsung's composer is HIDL 2.2 (no setDisplayBrightness) -> value dropped.  const/4 v1,1 -> 0.
2. LightsService$LightImpl.setBrightness(FI): replace the OPLUS branch (value -> OPLUS lights
   HAL ext) with a conversion of ColorOS nits (from its brightness table, 2..486 normal, ..800 HBM)
   to a Samsung panel level 0..255 matched in nits (ColorOS max 486 nits == Samsung max 420):
       level = clamp(trunc(max(28.5*ln(n) - 28.875, min(0.46484*n + 29.5, n))), 0, 255)
   n <= 0 (screen off) -> 0. The existing AOSP code after it builds 0xFFLLLLLL -> setLightLocked.
3. LightsService$LightImpl.setLightLocked: always take the AOSP setLightUnchecked path
   (ILights.setLightState) instead of the OPLUS breath-LED ext (no OPLUS lights HAL here).
4. LocalDisplayAdapter$BacklightAdapter.setBacklight (all 3 overloads): give the light the `nits`
   argument instead of `backlight` (OPLUS's backlight is a panel-DBV value from its brightness model).

classes.dex -- performance:
5. FaceService$FaceServiceWrapper.getProviders: return an empty list. The only face "sensor" on
   this build is the AOSP virtual one, whose HAL is not shipped: system_server's
   BiometricServiceRegistry thread sat in ServiceManager.waitForService() forever, waking
   servicemanager + init (ctl.interface start attempt, fstab re-parse) every second.
   The S10e face sensor is Samsung-proprietary and cannot be used here; fingerprint is unaffected.

Usage: python -I patch_services.py <in services.jar> <out services.jar>
"""
import sys, struct, zlib, hashlib, zipfile

src, dst = sys.argv[1], sys.argv[2]
jar = bytearray(open(src, 'rb').read())
z = zipfile.ZipFile(src)


def load(name):
    info = z.getinfo(name)
    assert info.compress_type == 0, name
    n, m = struct.unpack('<HH', jar[info.header_offset + 26:info.header_offset + 30])
    doff = info.header_offset + 30 + n + m
    dex = bytearray(jar[doff:doff + info.file_size])
    assert dex[:4] == b'dex\n'
    return info, doff, dex


def patch(dex, off, old, new, what):
    old, new = bytes.fromhex(old), bytes.fromhex(new)
    assert len(old) == len(new), what
    cur = bytes(dex[off:off + len(old)])
    assert cur == old, "%s: at 0x%x found %s expected %s" % (what, off, cur.hex(), old.hex())
    dex[off:off + len(new)] = new
    print("patched %-48s @0x%06x  %s -> %s" % (what, off, old.hex(), new.hex()))


def store(name, info, doff, dex):
    # dex header: SHA-1 of [32:], then adler32 of [12:]
    dex[12:32] = hashlib.sha1(bytes(dex[32:])).digest()
    dex[8:12] = struct.pack('<I', zlib.adler32(bytes(dex[12:])) & 0xffffffff)
    jar[doff:doff + len(dex)] = dex
    crc = zlib.crc32(bytes(dex)) & 0xffffffff
    old_crc = info.CRC
    # local header CRC @ +14
    assert struct.unpack('<I', jar[info.header_offset + 14:info.header_offset + 18])[0] == old_crc
    jar[info.header_offset + 14:info.header_offset + 18] = struct.pack('<I', crc)
    # central directory entry: signature PK\1\2, CRC @ +16, name @ +46
    bname, pos, found = name.encode(), 0, 0
    while True:
        pos = jar.find(b'PK\x01\x02', pos)
        if pos < 0:
            break
        nl = struct.unpack('<H', jar[pos + 28:pos + 30])[0]
        if jar[pos + 46:pos + 46 + nl] == bname:
            assert struct.unpack('<I', jar[pos + 16:pos + 20])[0] == old_crc
            jar[pos + 16:pos + 20] = struct.pack('<I', crc)
            found += 1
        pos += 4
    assert found == 1, name
    print("%s: crc %08x -> %08x" % (name, old_crc, crc))


# ---------------------------------------------------------------- classes2.dex: brightness
info, doff, dex = load('classes2.dex')

# 1. loadDisplayDeviceConfig: insns @0x20d284, unit 0x2b: const/4 v1,#1 -> #0
patch(dex, 0x20d2da, '1211', '1201', 'loadDisplayDeviceConfig forceSC true->false')

# 2. LightImpl.setBrightness(FI): insns @0x313b14, units 0x50..0x73 (36 units = 72 bytes)
base = 0x313b14 + 0x50 * 2
old_block = (
    '5490a52e' '7110df710000' '0c00' '7110ca710000' '0a00' '39001600'          # 0x50..0x5b
    '5490a52e' '7110df710000' '0c00' '7110cb710000' '0c00' '54919c2e'          # 0x5c..0x67
    '5211a201' '87a2' '7240877110b2' '1e09' '0e00'                             # 0x68..0x6f
    '71100f1a0a00' '0a00'                                                      # 0x70..0x73
)
new_block = (
    '89a0'          # 50 float-to-double v0, v10            (v10 = nits)
    '712050ef1000'  # 51 invoke-static {v0, v1}, Math.log(D)D
    '0b00'          # 54 move-result-wide v0
    '8c00'          # 55 double-to-float v0, v0
    '1501e441'      # 56 const/high16 v1, 28.5f
    'c810'          # 58 mul-float/2addr v0, v1
    '1501e7c1'      # 59 const/high16 v1, -28.875f
    'c610'          # 5b add-float/2addr v0, v1        -> lower = 28.5*ln(n) - 28.875
    '1501ee3e'      # 5c const/high16 v1, 0.46484375f
    'c8a1'          # 5e mul-float/2addr v1, v10
    '1502ec41'      # 5f const/high16 v2, 29.5f
    'c621'          # 61 add-float/2addr v1, v2        -> line = 0.4648*n + 29.5
    '712058efa100'  # 62 invoke-static {v1, v10}, Math.min(FF)F  -> min(line, n)  (0 nits -> 0)
    '0a01'          # 65 move-result v1
    '712054ef1000'  # 66 invoke-static {v0, v1}, Math.max(FF)F  (n<0: ln NaN -> NaN -> 0)
    '0a00'          # 69 move-result v0
    '8700'          # 6a float-to-int v0, v0
    '1301ff00'      # 6b const/16 v1, 255
    '37100300'      # 6d if-le v0, v1, +3 (-> 0x70)
    '0110'          # 6f move v0, v1
    '3b000300'      # 70 if-gez v0, +3 (-> 0x73)
    '1200'          # 72 const/4 v0, 0
    '0000'          # 73 nop
)
assert len(bytes.fromhex(new_block)) == 72 and len(bytes.fromhex(old_block)) == 72
patch(dex, base, old_block, new_block, 'LightImpl.setBrightness raw->samsung level')
# the code that follows must be the AOSP colour build: and-int/lit16 v1, v0, #255
assert dex[base + 72:base + 76] == bytes.fromhex('d501ff00')

# 3. LightImpl.setLightLocked: insns @0x313dd8, unit 0x96: if-nez v13,+0x22 -> goto/16 +0x22
patch(dex, 0x313f04, '390d2200', '29002200', 'LightImpl.setLightLocked -> setLightUnchecked')

# 4. BacklightAdapter.setBacklight -> mBacklight.setBrightness(nits) instead of (backlight)
patch(dex, 0x20a21e, '6e20f571b000', '6e20f571c000', 'setBacklight(FFFF): v11 backlight -> v12 nits')
patch(dex, 0x20a2aa, '02051000', '02051100', 'setBacklight(FFFFFFFFIZ): v16 -> v17 nits')
patch(dex, 0x20a352, '6e20f571e000', '6e20f571f000', 'setBacklight(FFFFFFFIZ): v14 -> v15 nits')
store('classes2.dex', info, doff, dex)

# ---------------------------------------------------------------- classes.dex: performance
info, doff, dex = load('classes.dex')

# 5. FaceService$FaceServiceWrapper.getProviders: insns @0x565774. Unit 0x05 was
#    invoke-direct {v4, v5}, filterAvailableHalInstances -> return-object v0 (the new empty
#    ArrayList), nop, nop. The rest of the method becomes unreachable.
patch(dex, 0x56577e, '7020 75d5 5400'.replace(' ', ''), '110000000000',
      'FaceService.getProviders -> empty list')
store('classes.dex', info, doff, dex)

open(dst, 'wb').write(jar)
zipfile.ZipFile(dst).testzip()
print("written %s (%d bytes)" % (dst, len(jar)))
