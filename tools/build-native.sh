#!/bin/sh
set -eu
: "${SHARP_NDK:?Set SHARP_NDK to official Android NDK r29}"
cd "$(dirname "$0")/.."
case "$(uname -s)" in Darwin) host=darwin-x86_64;; Linux) host=linux-x86_64;; *) exit 2;; esac
compiler="$SHARP_NDK/toolchains/llvm/prebuilt/$host/bin/armv7a-linux-androideabi29-clang++"
"$compiler" -shared -fPIC -O2 -mfpu=neon -fno-exceptions -fno-rtti -nostdlib++ -Wno-return-type-c-linkage native/native_loop.cpp -ldl -lmediandk -o assets/libsharp_loop.so
"$compiler" -O2 -nostdlib++ native/audio_record.cpp -laaudio -o assets/sharp_audio
python3 -c 'import base64,pathlib; [(pathlib.Path("assets")/(n+".b64")).write_text(base64.b64encode((pathlib.Path("assets")/n).read_bytes()).decode()+"\n") for n in ["libsharp_loop.so","sharp_audio"]]'
