set -eux
sh build/prepare-vm.sh
cd cwork
tar xzf projects.tgz
cd workbench
export PATH=/usr/X11R7/bin:$PATH
sh build.sh
useradd -m pupil
cp -R . /home/pupil/labs
su - pupil -c 'cd labs && sh test.sh'
export DISPLAY=:77
Xvfb :77 -screen 0 800x600x24 -nolisten tcp &
x=$!
sleep 2
./tile &
wm=$!
sleep 1
./dot &
a=$!
./dot &
b=$!
sleep 2
xwininfo -root -tree | tee /tmp/windows
test "$(grep -c '400x600' /tmp/windows)" = 2
kill "$a"
sleep 2
xwininfo -root -tree | grep '800x600'
kill "$b" "$wm" "$x"
cd bell
uname -a
sysctl kern.securelevel
tar xf ../../syssrc.tgz -C /
make S=/usr/src/sys
ls -l
if modload ./bell.kmod; then
  modstat | grep bell
  modunload bell
  dmesg | grep 'bell:'
else
  dmesg | tail -10
  echo 'Module load unavailable'
fi
