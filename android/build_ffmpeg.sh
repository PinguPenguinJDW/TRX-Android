#!/usr/bin/env bash
# Cross-compile the collection's FFmpeg libraries from the official source tarball.
# Run on Linux (including WSL) with an x86_64 Linux Android NDK and GNU Make.
set -euo pipefail

repo=$(cd "$(dirname "$0")/.." && pwd)
out=${1:-"$repo/build/android/public-native/ffmpeg"}
mkdir -p "$out"
out=$(cd "$out" && pwd)
ndk=${ANDROID_NDK_HOME:?Set ANDROID_NDK_HOME to the Linux Android NDK 27.0.12077973}
grep -Eq '^Pkg.Revision[[:space:]]*=[[:space:]]*27\.0\.12077973$' "$ndk/source.properties"
export PATH="$ndk/toolchains/llvm/prebuilt/linux-x86_64/bin:$PATH"

version=8.1.2
sha=464beb5e7bf0c311e68b45ae2f04e9cc2af88851abb4082231742a74d97b524c
archive="$out/ffmpeg-$version.tar.xz"
if [[ ! -f "$archive" ]]; then
    curl --fail --location --retry 3 "https://ffmpeg.org/releases/ffmpeg-$version.tar.xz" -o "$archive.part"
    echo "$sha  $archive.part" | sha256sum -c
    mv "$archive.part" "$archive"
fi
echo "$sha  $archive" | sha256sum -c
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
tar -xJf "$archive" -C "$work"
cd "$work/ffmpeg-$version"

# Local files only. The media formats cover the original PC releases, the
# collection artwork and screenshots, and common replacement music and movies.
demuxers=avi,bink,rpl,str,mov,matroska,mpegps,mpegts,ogg,wav,mp3,flac,aac,image2,image2pipe
demuxers+=,image_bmp_pipe,image_png_pipe,image_jpeg_pipe,image_pcx_pipe,image_webp_pipe
decoders=bink,binkaudio_dct,binkaudio_rdft,escape124,escape130,adpcm_ima_escape,adpcm_ima_acorn,mdec,adpcm_xa
decoders+=,aac,aac_latm,ac3,alac,flac,mp1,mp2,mp3,vorbis,opus,adpcm_ms,adpcm_ima_wav
decoders+=,pcm_s8,pcm_u8,pcm_s16le,pcm_s16be,pcm_s24le,pcm_s32le,pcm_f32le,pcm_vidc
decoders+=,bmp,png,mjpeg,pcx,webp,h264,hevc,mpeg1video,mpeg2video,mpeg4,msmpeg4v2,msmpeg4v3,theora,vp8,vp9,rawvideo
./configure --prefix=/usr/local --target-os=android --arch=aarch64 --enable-cross-compile \
    --cc=aarch64-linux-android24-clang --cxx=aarch64-linux-android24-clang++ \
    --ar=llvm-ar --ranlib=llvm-ranlib --nm=llvm-nm --strip=llvm-strip \
    --enable-shared --disable-static --enable-pic --extra-ldflags=-Wl,-z,max-page-size=16384 \
    --disable-autodetect --enable-gpl --disable-nonfree --enable-version3 \
    --disable-network --disable-programs --disable-doc --disable-debug --disable-avdevice \
    --disable-everything --enable-zlib --enable-protocol=file \
    --enable-demuxer="$demuxers" --enable-decoder="$decoders" \
    --enable-parser=aac,aac_latm,ac3,flac,h264,hevc,mjpeg,mpegaudio,mpegvideo,mpeg4video,png,vorbis,vp8,vp9,webp \
    --enable-encoder=mjpeg,png --enable-filter=atempo,aresample,aformat,abuffer,abuffersink

# FFmpeg gates the IMA Escape decoder for TR3 movies behind --enable-gpl.
# A requested component can otherwise be silently disabled at configure time.
for component in ADPCM_IMA_ESCAPE_DECODER ESCAPE124_DECODER ESCAPE130_DECODER BINK_DECODER WEBP_DECODER PNG_ENCODER ATEMPO_FILTER; do
    grep -qx "#define CONFIG_$component 1" config_components.h
done
make -j "${JOBS:-$(nproc)}"
make DESTDIR="$work/stage" install
mkdir -p "$out/lib"
for name in avutil swresample avcodec avformat swscale avfilter; do
    llvm-strip --strip-unneeded "$work/stage/usr/local/lib/lib$name.so" -o "$out/lib/lib$name.so"
done
cp ffbuild/config.mak "$out/config.mak"
sed -n 's/^#define FFMPEG_CONFIGURATION "\(.*\)"$/\1/p' config.h > "$out/configuration.txt"
test -s "$out/configuration.txt"
cp config_components.h "$out/config_components.h"
printf '%s\n' "Created the six FFmpeg libraries in $out/lib"
