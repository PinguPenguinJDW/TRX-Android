#!/system/bin/sh
# Run via adb shell on a device with an OpenLara PC data collection.
# The launcher creates its scoped files directory on first launch.
set -eu

source_dir=/sdcard/Android/data/com.xproger.openlara/files
destination=/sdcard/Android/data/dev.lostartefacts.trx.debug/files

if [ ! -d "$destination" ]; then
    echo "Install and launch TRX once to create $destination." >&2
    exit 1
fi

copy_asset() {
    source_file=$1
    destination_file=$2
    if [ -s "$destination_file" ]; then
        return
    fi
    cp "$source_file" "$destination_file.partial" && mv "$destination_file.partial" "$destination_file"
}

copy_files() {
    directory=$1
    shift
    for asset do
        [ -s "$asset" ] || continue
        mkdir -p "$directory"
        lowercase=$(basename "$asset" | tr 'A-Z' 'a-z')
        copy_asset "$asset" "$directory/$lowercase"
    done
}

found=0
for id in tr1 tr2 tr3; do
    from="$source_dir/games/$id"
    [ "$id" != tr1 ] || from="$source_dir"
    [ -d "$from/DATA" ] || continue
    game="$destination/games/$id"
    case "$id" in
        tr1)
            copy_files "$game/levels" "$from"/DATA/*.PHD
            mkdir -p "$game/music"
            for track in "$from"/audio/track_[0-9][0-9].ogg "$from"/audio/track_[0-9][0-9]_EN.ogg; do
                [ -s "$track" ] || continue
                number=${track##*/track_}
                number=${number%.ogg}
                copy_asset "$track" "$game/music/track${number%_EN}.ogg"
            done
            ;;
        tr2|tr3)
            copy_files "$game/levels" "$from"/DATA/*.TR2
            copy_files "$game" "$from"/DATA/MAIN.SFX
            copy_files "$game/cuts" "$from"/cuts/*.TR2
            copy_files "$game/audio" "$from"/audio/cdaudio.wad
            copy_files "$game/music" "$from"/music/*.mp3 "$from"/music/*.ogg
            ;;
    esac
    copy_files "$game/fmv" "$from"/FMV/*.RPL "$from"/fmv/*.rpl
    echo "Provisioned $id in $game"
    found=1
done
[ "$found" = 1 ] || { echo "No OpenLara PC game data in $source_dir" >&2; exit 1; }
