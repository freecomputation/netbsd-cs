set -eu
sh build/prepare-vm.sh
useradd -m reader
cp shelf.tgz disc.iso test.mpg /home/reader/
cat >/tmp/check.sh <<'END'
set -eu
export PATH=/usr/X11R7/bin:$PATH
cd /home/reader
tar xzf shelf.tgz
cd shelf
for book in library/*.pdf library/unix2/UNIX.pdf; do
  echo "$book"
  pdf/mutool draw -q -o /tmp/test.png -r 36 "$book" 1
  test -s /tmp/test.png
  rm /tmp/test.png
done
for src in file dvd; do
  if [ "$src" = dvd ]; then
    set -- -dvd-device "$HOME/disc.iso" dvd://1
  else
    set -- "$HOME/test.mpg"
  fi
  sh start.sh test-player "$@" >play.log 2>&1 || { tail -40 play.log; exit 1; }
  tail -25 play.log
  grep 'VO:' play.log
done
if command -v Xvfb; then
  export DISPLAY=:51
  Xvfb :51 -screen 0 1024x768x24 -nolisten tcp >/tmp/xlog 2>&1 &
  xv=$!
  sleep 3
  sh start.sh 1 &
  viewer=$!
  sleep 5
  kill -0 "$viewer" || { cat /tmp/xlog; exit 1; }
  xwininfo -root -tree
  sh start.sh video "$HOME/test.mpg" >movie.log 2>&1 || { tail -40 movie.log; exit 1; }
  grep 'VO:.*x11' movie.log
  kill "$viewer" "$xv"
fi
END
su - reader -c 'sh /tmp/check.sh'
