#!/bin/sh
# Build the itch.io upload: release/masters-of-the-rift-web-v<version>.zip, checked against itch's limits.
set -eu
cd "$(dirname "$0")/.."
[ "${1:-}" = --no-build ] || ./build.sh > /dev/null
version=$(sed -n 's/.*<meta name="version" content="\([0-9]*\.[0-9]*\.[0-9]*\)">.*/\1/p' web/index.html)
[ -n "$version" ] || { echo "no version like 1.2.3 in web/index.html" >&2; exit 1; }
grep -q "^## $version " CHANGELOG.md || { echo "CHANGELOG.md has no entry for $version" >&2; exit 1; }
out=release/masters-of-the-rift-web-v$version.zip
mkdir -p release; rm -f "$out"
stray=$(find web -type f \( -name '.*' -o -name '_*' -o -name '*.map' \))
[ -z "$stray" ] || { echo "stray files in web/: $stray" >&2; exit 1; }
(cd web && zip -qr -X "../$out" . -x '.*')
python3 - "$out" <<'P'
import re, sys, zipfile
z = zipfile.ZipFile(sys.argv[1]); i = [f for f in z.infolist() if not f.is_dir()]; n = {f.filename for f in i}
total = sum(f.file_size for f in i); big = max(i, key=lambda f: f.file_size)
assert z.testzip() is None and "index.html" in n, "index.html must be at the top"
assert len(i) <= 1000 and total <= 500e6 and big.file_size <= 200e6 and max(map(len, n)) <= 240, "over an itch.io limit"
for f in n:
    if f.endswith((".js", ".css", ".html")):
        t = z.read(f).decode()
        assert not re.search(r"""(?:src|href)=["']/|url\(/|from ['"]/""", t), f"absolute path in {f}"
print(f"ok: {len(i)} files, {total/1e6:.1f} MB unpacked, largest {big.filename} {big.file_size/1e6:.1f} MB")
P
ls -lh "$out" | awk '{print $5, $NF}'
