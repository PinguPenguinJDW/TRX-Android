#!/system/bin/sh
# Run via adb shell on a device with the existing OpenLara TR1 installation.
# The launcher creates its scoped files directory on first launch.
set -eu

source_dir=/sdcard/Android/data/com.xproger.openlara/files
destination=/sdcard/Android/data/dev.lostartefacts.trx.debug/files

if [ ! -d "$destination" ]; then
    echo "Install and launch TRX once to create $destination." >&2
    exit 1
fi

game="$destination/games/tr1"
copy_asset() {
    source_file=$1
    destination_file=$2
    if [ -s "$destination_file" ]; then
        return
    fi
    cp "$source_file" "$destination_file.partial" && mv "$destination_file.partial" "$destination_file"
}

for name in TITLE LEVEL1; do
    if [ ! -s "$source_dir/DATA/$name.PHD" ]; then
        echo "Missing $source_dir/DATA/$name.PHD" >&2
        exit 1
    fi
done

mkdir -p "$game/levels" "$game/music"
# The stock TR1 gameflow checks every level and cutscene at startup.
for level in "$source_dir"/DATA/*.PHD; do
    name=$(basename "$level" | tr 'A-Z' 'a-z')
    copy_asset "$level" "$game/levels/$name"
done
for track in "$source_dir"/audio/track_[0-9][0-9].ogg; do
    [ -s "$track" ] || continue
    number=${track##*/track_}
    copy_asset "$track" "$game/music/track$number"
done
echo "Caves data ready in $game"
