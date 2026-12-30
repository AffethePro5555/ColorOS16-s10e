"""Wi-Fi crash fix for ColorOS 16 on the Galaxy S10e: patch service-wifi.jar (com.android.wifi APEX).

Turning Wi-Fi on killed system_server after the first scan:
  NullPointerException: Attempt to get length of null array
  at WifiChannelUtilization.refreshChannelStatsAndChannelUtilization(WifiChannelUtilization.java:239)
Oplus added a loop over WifiLinkLayerStats.radioStats without a null check; Samsung's Android 12
Wi-Fi HAL reports no per-radio stats, so radioStats is null. (Every AOSP reader checks for null.)

Units 0x00..0x0f of the method (an Oplus resource check that returns early when a config bool is
true - it is false here, or the method would never have crashed) are replaced with:
  00 if-eqz v11, 006a            stats == null -> return (as before)
  02 iget-object v0, v11, radioStats
  04 if-nez v0, 0013             radioStats present -> original Oplus loop
  06 const/4 v3, 0 ; const/4 v5, -1 ; const/4 v6, 0   (the values the loop leaves behind)
  09 goto 0066                   -> AOSP channelStatsMap part
  0a nop x6
Usage: python -I patch_wifi.py <in service-wifi.jar> <out service-wifi.jar>
"""
import sys, struct, zlib, hashlib, zipfile

src, dst = sys.argv[1:3]
jar = bytearray(open(src, 'rb').read())
info = zipfile.ZipFile(src).getinfo('classes.dex')
assert info.compress_type == 0
n, m = struct.unpack('<HH', jar[info.header_offset + 26:info.header_offset + 30])
doff = info.header_offset + 30 + n + m
dex = bytearray(jar[doff:doff + info.file_size])
assert dex[:4] == b'dex\n'

off = 0x144ab4  # insns of refreshChannelStatsAndChannelUtilization
old = bytes.fromhex('54a0840a' '6e1079000000' '0c00' '14011700027f' '6e20be001000' '0a00' '38000300' '285b')
new = bytes.fromhex('380b6a00' '54b0a80d' '39000f00' '1203' '12f5' '1206' '285d' + '0000' * 6)
assert len(old) == len(new) == 32
assert dex[off:off + 32] == old, dex[off:off + 32].hex()
# the code it jumps to must be what we expect
assert dex[off + 0x13 * 2:off + 0x13 * 2 + 4] == bytes.fromhex('2200e801')   # 0013 new-instance SparseArray
assert dex[off + 0x66 * 2:off + 0x66 * 2 + 4] == bytes.fromhex('54bb890d')   # 0066 iget-object channelStatsMap
assert dex[off + 0x6a * 2:off + 0x6a * 2 + 2] == bytes.fromhex('0e00')       # 006a return-void
dex[off:off + 32] = new
print("patched refreshChannelStatsAndChannelUtilization @0x%x" % off)

dex[12:32] = hashlib.sha1(bytes(dex[32:])).digest()
dex[8:12] = struct.pack('<I', zlib.adler32(bytes(dex[12:])) & 0xffffffff)
jar[doff:doff + len(dex)] = dex
crc, old_crc = zlib.crc32(bytes(dex)) & 0xffffffff, info.CRC
assert struct.unpack('<I', jar[info.header_offset + 14:info.header_offset + 18])[0] == old_crc
jar[info.header_offset + 14:info.header_offset + 18] = struct.pack('<I', crc)
pos, found = 0, 0
while (pos := jar.find(b'PK\x01\x02', pos)) >= 0:
    nl = struct.unpack('<H', jar[pos + 28:pos + 30])[0]
    if jar[pos + 46:pos + 46 + nl] == b'classes.dex':
        assert struct.unpack('<I', jar[pos + 16:pos + 20])[0] == old_crc
        jar[pos + 16:pos + 20] = struct.pack('<I', crc); found += 1
    pos += 4
assert found == 1
open(dst, 'wb').write(jar)
zipfile.ZipFile(dst).testzip()
print("crc %08x -> %08x; sha256 %s" % (old_crc, crc, hashlib.sha256(jar).hexdigest()))
