#!/system/bin/sh
# Run via adb shell on a device with an OpenLara PC data collection.
# The launcher creates its scoped files directory on first launch.
set -eu

source_dir=/sdcard/Android/data/com.xproger.openlara/files
destination=/sdcard/Android/data/dev.lostartefacts.trx.debug/files

case "$#:${1:-}" in
    0:|1:tr4) ;;
    *) echo "Usage: sh provision-openlara.sh [tr4]" >&2; exit 2 ;;
esac

if [ ! -d "$destination" ]; then
    echo "Install and launch TRX once to create $destination." >&2
    exit 1
fi

copy_asset() {
    source_file=$1
    destination_file=$2
    if [ -e "$destination_file" ]; then
        return
    fi
    partial="$destination_file.partial.$$"
    if cp "$source_file" "$partial" && mv -n "$partial" "$destination_file"; then
        rm -f "$partial"
    else
        rm -f "$partial"
        return 1
    fi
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

provision_tr4() {
    from="$source_dir/games/tr4"
    game="$destination/games/tr4"
    # Retail discs and extracted PC collections use different capitalization.
    for directory in "$from"/[Dd][Aa][Tt][Aa]; do
        copy_files "$game/levels" "$directory"/*.[Tt][Rr]4 \
            "$directory"/[Cc][Uu][Tt][Ss][Ee][Qq].[Pp][Aa][Kk]
    done
    for required in title.tr4 angkor1.tr4 cutseq.pak; do
        if [ ! -s "$game/levels/$required" ]; then
            echo "Missing TR4 retail asset $required in $from" >&2
            exit 1
        fi
    done
    for directory in "$from"/[Aa][Uu][Dd][Ii][Oo]; do
        copy_files "$game/audio" "$directory"/*.[Ww][Aa][Vv]
    done
    for directory in "$from"/[Ff][Mm][Vv]; do
        copy_files "$game/fmv" "$directory"/*.[Bb][Ii][Kk] \
            "$directory"/*.[Aa][Vv][Ii] "$directory"/*.[Mm][Pp]4
    done
    echo "Provisioned tr4 in $game"
}

if [ "${1:-}" = tr4 ]; then
    provision_tr4
    exit 0
fi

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
if [ -d "$source_dir/games/tr4" ]; then
    provision_tr4
    found=1
fi
[ "$found" = 1 ] || { echo "No OpenLara PC game data in $source_dir" >&2; exit 1; }
