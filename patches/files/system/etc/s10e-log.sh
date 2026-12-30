#!/system/bin/sh
# S10e port: optional boot logging (persist.s10e.debuglog=1), previous boot kept in prev/.
# "off" (or logging not switched on): delete the logs and exit.
D=/data/s10e-logs
if [ "$(getprop persist.s10e.debuglog)" != 1 ]; then
    rm -rf $D
    exit 0
fi
[ "$1" = off ] && exit 0
mkdir -p $D
rm -rf $D/prev
mkdir $D/prev
mv $D/*.txt* $D/prev/ 2>/dev/null
chmod 0770 $D
# kernel log for this boot, capped at 32 MB (it grew ~17 MB/hour)
( /system/bin/dmesg -w 2>&1 | head -c 33554432 > $D/kmsg.txt ) &
( while true; do
    getprop > $D/props.txt
    ps -A -o PID,PPID,STAT,TIME,NAME > $D/ps.txt
    sleep 20
  done ) &
exec /system/bin/logcat -b all -v threadtime -f $D/logcat.txt -r 16384 -n 6
