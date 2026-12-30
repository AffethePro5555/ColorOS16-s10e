# What this port changes

The starting point is MysticTech's ColorOS 16.0.4 GSI (China edition, OnePlus 15T). It expects Linux kernel 5.4 or newer. The Galaxy S10e runs Samsung's 4.14 kernel with Android 12 vendor software, so the original does not boot on it.

Of 11,998 files in the finished image, 50 are changed and 12 are added or renamed. 962 were removed to make it fit. Everything else is untouched.

## Getting it to boot

| Problem | Fix |
|---|---|
| 33 of 35 system modules (APEX) use EROFS, which the Samsung kernel cannot read | Converted to ext4, given a new dm-verity tree and signed with this project's own key |
| The network loader refuses kernels older than 4.19 and 5.4 | Checks bypassed in `netbpfload` and `libnetd_updatable.so` (table below) |
| Android 16 dropped audio HAL 5.0, which Samsung uses | HAL version list changed to 5.0, plus three libraries from a TrebleDroid build |
| `gpuservice` and `system_server` abort because kernel maps are missing | GPU work and GPU memory tracking return early |
| The Samsung kernel forces SELinux enforcing, and no policy connects its Android 12 vendor to Android 16 | A block that allows everything is added to both policy files. **This removes SELinux protection.** |

## Getting it to run properly

| Problem | Fix |
|---|---|
| Framework and apps ran uncompiled, because the shipped code needs a kernel feature that 4.14 lacks | `s10e-odsign.sh` compiles the framework on the phone. `s10e-provision.sh` compiles nine main apps once |
| `system_server` could not use real-time priority | `sched_rt_runtime_us` set to -1 in `zz-s10e-port.rc` |
| Apps crashed on missing Qualcomm performance functions | `libcompiler_rt.so` replaced by a copy of `libqti_performance.so`, which every app process loads |
| The power key took about 5 seconds | Skips the wait for an OPLUS service that is not on this phone |
| The brightness slider did nothing | Uses the Samsung lights HAL with a curve measured on the panel |
| Wi-Fi restarted the phone | Null check added to the Wi-Fi scan code |
| A crash about a minute after start, caused by Samsung's GPS data format | Indoor/outdoor detection returns a neutral result |
| No navigation buttons, because there is no setup wizard | `s10e-provision.sh` marks the phone as set up |
| Touch and app-launch boosts were refused | Two changed Samsung configuration files, mounted over the originals |
| NFC crashed in a loop | `NfcNci.apk` renamed, so Android does not load it |

## Security changes

- ColorOS turns off USB debugging approval on phones with an unlocked bootloader. The patched `adbd` asks again.
- The original allowed root over USB debugging and forced it on. Both are off.
- A dormant remote-access script (`phh-remotectl.sh`), `tcpdump` and the `permissiver` scripts were removed.

## Patches in this repository

`patches/patches.json` lists 30 files. It holds only new bytes, new lines and SHA-256 checksums, **no ColorOS files**. Files written for this project are in `patches/files`.

```sh
python -I tools/apply_patches.py system.img output extra
```

- `system.img` is the original port image. It is only read, never changed.
- `extra` is a folder for inputs that are not directly in the image. The tool lists what is missing.

Each result is checked against the released build. The scripts in `docs/annotated` explain the brightness, Wi-Fi and USB debugging patches instruction by instruction.

### Changes inside `com.android.tethering`

Offsets are file offsets in the ARM64 files of this exact module version.

| File | Offset | New instruction |
|---|---|---|
| `bin/netbpfload` | `0xbdd8` | `nop` (kernel 4.19 check) |
| `bin/netbpfload` | `0xbdfc` | `nop` (kernel 5.4 check) |
| `bin/netbpfload` | `0xb488` | `b 0xb50c` (missing eBPF JIT is not fatal) |
| `bin/netbpfload` | `0xc254` | `b 0xc288` (do not write missing JIT settings) |
| `lib64/libnetd_updatable.so` | `0x4b98` | `nop` (kernel 4.19 check) |
| `lib64/libnetd_updatable.so` | `0x4bc4` | `nop` (kernel 5.4 check) |

## What is missing here

**You cannot build a flashable image from this repository alone.** You would still have to:

1. Remove the packages in `docs/debloat-list.txt`, so the image fits the 5,700 MiB partition.
2. Convert the 33 EROFS modules to ext4 and re-sign them. The scripts used for this are not available.
3. Copy the patched files into the image with the right owners, modes and SELinux labels.

The signing key is private and is not published. A rebuild needs its own key.
