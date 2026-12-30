# ColorOS 16 for the Samsung Galaxy S10e (SM-G970F)

An experimental port of ColorOS 16 (Android 16) to the Exynos Galaxy S10e. It is a **beta for experienced users**, not a daily driver.

> [!CAUTION]
> **You may not be able to make calls with this ROM, including emergency calls.**
>
> VoLTE (calls over 4G) and Wi-Fi calling do not work. If your carrier or country has shut down 2G and 3G, expect to have no phone calls at all. Calls over 2G/3G have **not been tested** either.
>
> Do not use this as your only phone. Never call an emergency number to test it.

## Supported phones

| Model | Status |
|---|---|
| SM-G970F (Exynos) | Tested on one phone |
| SM-G970N (Exynos, Korea) | Not tested |
| SM-G970U, U1, W and SM-G9700 (Snapdragon) | **Will not work. Do not flash.** |

## What works

| Feature | Status |
|---|---|
| Clean install and boot | ✅ Works |
| English interface | ✅ Works |
| On-screen keyboard (Sogou) | ⚠️ Unreliable: sometimes does not show up in text fields. Install another one |
| Wi-Fi, fingerprint unlock, brightness | ✅ Works (confirmed on the previous build, not changed since) |
| Calls over 2G/3G, sound during calls | ❓ Not tested |
| SMS, mobile data, dual SIM | ❓ Not tested with a SIM. Without one, the modem does find a network |
| Bluetooth pairing, file transfer and headset calls | ❓ Not tested |
| Music over Bluetooth headphones and speakers | ❌ Not expected to work: the audio module it needs is missing |
| Speaker, microphone, GPS, camera with a third-party app | ❓ Not tested |
| VoLTE, Wi-Fi calling | ❌ Does not work |
| NFC | ❌ Turned off, because it crashed in a loop |
| Face unlock | ❌ Does not work |
| System updates (OTA) | ❌ None |

Can you test something marked "❓"? Please open an issue with your exact model, your carrier and what happened.

## Security: read this first

Do not use this ROM for banking, your main accounts, two-factor codes or anything private.

- **Your data is probably not encrypted.** It was not on the test phone. Anyone holding the phone can then read everything through TWRP, even with a screen lock.
- **SELinux protects nothing.** Android reports "Enforcing", but the policy allows everything. A malicious app can take over the phone far more easily than on a normal phone.
- **The security patch date is misleading.** Android shows February 2026, but that only covers the ColorOS part. The kernel, graphics driver and modem software are from your Samsung firmware (October 2024 on the tested phone).
- **Verified boot is off**, and there are no security updates.
- **The included keyboard is Sogou**, a Chinese cloud keyboard. It has also been unstable and sometimes won't show up in typing fields. Install another keyboard before you type passwords. You can then remove Sogou:

  ```sh
  adb shell pm uninstall -k --user 0 com.sohu.inputmethod.sogouoem
  ```

- **This is based on the China edition of ColorOS**, so some built-in services contact servers in China.

USB debugging is off until you turn it on in Developer options. It asks for approval on the phone before a new PC can connect, and it does not give root.

## Before you install

You need:

- An SM-G970F with an **unlocked bootloader** and **TWRP**. Unlocking erases the phone and permanently disables Samsung Knox features.
- **Samsung's Android 12 firmware.** This ROM replaces only the system partition and uses the Samsung kernel and vendor software already on the phone. Tested with `G970FXXUHHXJ1`.
- **vbmeta with verification disabled.** With the original vbmeta, the phone is not expected to boot.
- **[multidisabler](https://github.com/ianmacd/multidisabler-samsung) applied to the vendor partition.** The test phone has the change it makes, which turns off data encryption. An unmodified vendor partition has not been tested.
- A PC with `adb`, a USB cable and at least 6 GB free on the phone.

If your data was encrypted until now, use **Wipe > Format Data** in TWRP after applying multidisabler, or TWRP cannot use the phone's storage. This erases everything on the phone, including photos and files, so back up first.

TWRP alone is not enough. If you are not sure whether your phone meets every point, do not flash.

## Install

> [!WARNING]
> This erases your apps, accounts and settings. Type the commands exactly: writing to the wrong partition can stop the phone from starting.

**1. Back up.** Copy your photos and files to a PC. In TWRP, also back up **Boot, System, Vendor and EFS**, and copy that backup to the PC. EFS holds your phone's IMEI and cannot be downloaded again.

**2. Download and unpack.** Download both parts from the Releases page into the same folder. You need about 11 GB of free space on the PC.

- `system-patched12-public.img.tar.xz.001`
- `system-patched12-public.img.tar.xz.002`

Open a terminal in that folder. On **Windows 11**, join the parts, unpack the image and show its SHA-256:

```bat
cmd /c copy /b system-patched12-public.img.tar.xz.001+system-patched12-public.img.tar.xz.002 system-patched12-public.img.tar.xz
tar -xf system-patched12-public.img.tar.xz
certutil -hashfile system-patched12-public.img SHA256
```

On **Linux or macOS**:

```sh
cat system-patched12-public.img.tar.xz.00* | tar -xJf -
shasum -a 256 system-patched12-public.img
```

Unpacking takes a few minutes and shows no progress. If `tar` gives an error on an older version of Windows, open the joined `.tar.xz` file with [7-Zip](https://www.7-zip.org/) instead.

The SHA-256 must be:

```
866066dfb2d1f16be809f03fa9712159a2c7953265163c8679daac7d0b11f051
```

If it is different, do not flash the file. Download both parts again. Their own checksums are in `SHA256SUMS.txt`.

**3. Check the partition size.** Start TWRP, connect the phone and run:

```sh
adb shell blockdev --getsize64 /dev/block/by-name/system
```

It must print `5976883200`. If it prints anything else, stop: the image does not fit your phone's layout.

**4. Copy the image to the phone and check it:**

```sh
adb push system-patched12-public.img /data/media/0/system-flash.img
adb shell sha256sum /data/media/0/system-flash.img
```

The result must match the SHA-256 above.

**5. Write it to the system partition.** An error from `umount` only means the partition was not mounted.

```sh
adb shell umount /system_root
adb shell umount /system
adb shell dd if=/data/media/0/system-flash.img of=/dev/block/by-name/system bs=4194304
adb shell sync
adb shell sha256sum /dev/block/by-name/system
```

The last command must print the same SHA-256 again. If it does not, do not restart the phone. Repeat this step.

**6. Clean up and wipe:**

```sh
adb shell rm /data/media/0/system-flash.img
adb shell twrp wipe data
adb shell twrp wipe cache
adb shell twrp wipe dalvik
```

**7. Restart** into the system. The first start takes longer than usual.

## After the first start

1. Leave the phone on for about 10 minutes while it prepares the main apps, then restart it once. It feels slow until then.
2. Set your time zone. The default is Shanghai.
3. Install a keyboard you trust, plus a browser and a camera app. None of these are included, apart from Sogou.
4. The included Play Store is an old version. During testing, a newer one was installed by hand.

## Known issues

- The phone identifies itself as a OnePlus 15T (PLZ110).
- Banking apps, Google Wallet and some streaming apps will probably refuse to run, because the bootloader is unlocked.
- A "charging voltage too high" warning appeared during testing. It is probably a wrong reading, but this is not confirmed. If you see it, unplug the charger and check that the phone is not getting hot.
- The IMS service crashes a few times during every start. It is made for Qualcomm modems and does nothing useful on this phone.
- Maximum brightness is about 420 nits. There is no extra boost in sunlight.
- **TalkBack and Switch Access are not included.** If you rely on a screen reader or switch control, this ROM is not suitable: neither is available when the phone first starts.
- Many ColorOS apps were removed to make the image fit, including Calendar, Music, the app store and the updater.

## Going back

- **The phone does not start:** start TWRP and restore the backup from step 1. If you changed ROMs, wipe data as well.
- **Return to Samsung's software:** flash the official firmware for your exact model with Odin. This erases the phone.

## Reporting a problem

Include your model, Samsung firmware version, how you installed the ROM and what you did before the problem. For a detailed log, turn on USB debugging and run:

```sh
adb shell setprop persist.s10e.debuglog 1
```

Restart, repeat the problem and copy `/data/s10e-logs` from TWRP. Set the value back to `0` afterwards, which also deletes the logs.

**Logs can contain account names, notification text and web addresses.** Check them before you post them publicly.

## What was changed

Compared with the original port:

- 33 system modules converted from EROFS to ext4 and re-signed with this project's own key, because the Samsung kernel cannot read EROFS
- Android's kernel version checks for networking bypassed, so it runs on the 4.14 kernel
- Fixes for audio, Wi-Fi, brightness, the power button, GPS data and app compiling
- Touch and app-launch performance settings
- SELinux policy opened up completely (see Security)
- Root over USB debugging, a dormant remote-access script and other debugging leftovers removed
- NFC turned off, English set as the default language, main apps compiled on first start

The full list, with the reason for each change, is in [docs/CHANGES.md](docs/CHANGES.md).

## Patches

The [patches](patches) folder holds the changes to individual files, without any ColorOS files. [tools/apply_patches.py](tools/apply_patches.py) applies them to the original port image and checks every result.

This is for people who want to study or continue the work. It does not build a flashable image; [docs/CHANGES.md](docs/CHANGES.md) explains what is missing.

## Credits

- **[AffethePro5555](https://github.com/AffethePro5555)** (me 🤯👌): the S10e port, its fixes and the patches in this repository
- **MysticTech**: the ColorOS 16 GSI port this is based on
- **[phhusson](https://github.com/phhusson/treble_experimentations)** and **[TrebleDroid](https://github.com/TrebleDroid)**: the groundwork for running generic system images
- **[ponces](https://github.com/ponces/treble_aosp)**: Android 16 build that the audio HAL 5.0 libraries come from
- **[ianmacd](https://github.com/ianmacd/multidisabler-samsung)**: multidisabler

## Legal

This is an unofficial project. It is not affiliated with or approved by OPPO, OnePlus, Samsung, Google or Sogou. ColorOS and the included apps belong to their owners. 

The patches, scripts and documentation in this repository are released under the [MIT licence](LICENSE). You may reuse them if you keep the copyright notice. **The licence does not cover the ROM image**, or any ColorOS, Google, Samsung or other third-party software.

There is no warranty. You flash this at your own risk, and you are responsible for any damage or lost data.
