"""Convert the verified OpenLara OLS2 retail PC saves into independent TRX v24 slots.

Requires pymongo for BSON and an isolated copy of the matching TRX release with
the retail levels installed. Generate fresh native templates with TRX_DIR set
to that copy and TRX_SAVES_DIR set to its empty saves subdirectory. For TR1
levels 1 through 5, and TR2 and TR3 level 1, substitute the engine and level
numbers below and run TRX.exe --headless --test-replay <replay-file>::

    startup engine GAME
    startup mod "trGAME"
    startup level-num LEVEL
    @+1: lua assert(trx.savegame.save(LEVEL))
    @+1: quit

This command reads the extracted OLS2 archive and writes only unused files in
the output directory. Copy them to unoccupied slots in the corresponding TRX
saves/trN directory after verifying them. Existing source archives and native
templates remain available for retry.
"""

import argparse
import copy
import hashlib
import json
import struct
import sys
import zlib
from pathlib import Path

from bson import BSON

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from shared.levels.reader import Reader

# Only fixtures for which the original entity and inventory layouts have been verified.
LEVELS = {
    1: {
        3: (1, "level1.phd"),
        4: (2, "level2.phd"),
        5: (3, "level3a.phd"),
        6: (4, "level3b.phd"),
        8: (5, "level4.phd"),
    },
    2: {28: (1, "wall.tr2")},
    3: {52: (1, "jungle.tr2")},
}
INVENTORY = {
    99: "pistols_option",
    100: "shotgun_option",
    104: "shotgun_ammo_option",
    105: "magnums_ammo_option",
    106: "uzis_ammo_option",
    108: "small_medipack_option",
    109: "large_medipack_option",
    150: "scion_option",
}
ENTITY = struct.Struct("<3i3Hh4H")


def read_ols2(data):
    if data[:4] != b"OLS2":
        raise ValueError("unrecognised OpenLara save format")
    if len(data) == 4:
        raise ValueError("empty OpenLara save archive")
    stream = Reader(data, 4)
    while stream.pos < len(data):
        if len(data) - stream.pos < 4:
            raise ValueError("incomplete OpenLara slot length")
        size = stream.u32()
        end = stream.pos + size
        if size < 36 or end > len(data):
            raise ValueError("incomplete OpenLara slot")
        level, *stats = struct.unpack_from("<8I", data, stream.pos)
        stream.skip(32)
        inventory = {}
        n_inventory = stream.u32()
        if n_inventory * 4 > end - stream.pos:
            raise ValueError("inventory extends beyond the end of the slot")
        for _ in range(n_inventory):
            item, count = stream.u16s(2)
            if item not in INVENTORY or item in inventory:
                raise ValueError(f"unmapped or duplicate inventory option {item}")
            inventory[item] = count
        state, entities = None, []
        if level >> 31:
            if end - stream.pos < 296:
                raise ValueError("incomplete checkpoint state")
            state = data[stream.pos : stream.pos + 292]
            stream.skip(292)
            n_entities = stream.u32()
            if n_entities * ENTITY.size > end - stream.pos:
                raise ValueError("entity headers extend beyond the end of the slot")
            for _ in range(n_entities):
                if end - stream.pos < ENTITY.size:
                    raise ValueError("truncated entity header")
                fields = ENTITY.unpack_from(data, stream.pos)
                stream.skip(ENTITY.size)
                if fields[-1] > end - stream.pos:
                    raise ValueError("truncated entity state")
                extra = data[stream.pos : stream.pos + fields[-1]]
                stream.skip(fields[-1])
                entities.append((fields, extra))
        if stream.pos != end:
            raise ValueError("OpenLara slot length disagrees with its contents")
        yield level & 0x7FFFFFFF, stats, inventory, state, entities


def original_items(data, game, count, native):
    # Locate the original PC item table using its length and every object slot.
    # Coordinates in OLS2 are XOR deltas against these original, pre-injection records.
    if not 0 < count <= len(native):
        raise ValueError("original item count exceeds the native item count")
    fmt = struct.Struct("<hhiiihhH" if game == 1 else "<hhiiihhhH")
    signature = struct.pack("<I", count)
    tables = []
    offset = data.find(signature)
    while offset >= 0:
        start = offset + 4
        if start + count * fmt.size <= len(data) and all(
            struct.unpack_from("<h", data, start + i * fmt.size)[0]
            == native[i]["object_id"]
            for i in range(count)
        ):
            tables.append(
                [fmt.unpack_from(data, start + i * fmt.size) for i in range(count)]
            )
        offset = data.find(signature, offset + 1)
    if len(tables) != 1:
        raise ValueError(
            "cannot establish one exact item table match; check source level and TRX version"
        )
    return tables[0]


def original_animations(data, game):
    # The original 32-byte records supply state and frame numbers. TRX places
    # models elsewhere after injection, so its loader uses anim_obj + anim_rel.
    r = Reader(data, 4 if game == 1 else 4 + 768 + 1024)
    r.skip(r.u32() * 256 * 256 * (1 if game == 1 else 3))
    r.skip(4)
    for _ in range(r.u16()):
        r.skip(16)  # Room origin and vertical bounds
        r.skip(r.u32() * 2)  # Packed room geometry in 16-bit words
        r.skip(r.u16() * 32)  # Portals
        depth, width = r.u16s(2)
        r.skip(depth * width * 8)
        r.skip({1: 2, 2: 6, 3: 4}[game])  # Ambient lighting
        r.skip(r.u16() * (18 if game == 1 else 24))
        r.skip(r.u16() * (18 if game == 1 else 20))  # Static meshes
        r.skip(7 if game == 3 else 4)  # Alternate room, flags, TR3 effects
    for width in (2, 2, 4):
        r.skip(r.u32() * width)
    count = r.u32()
    animations = [
        struct.unpack_from("<6xh8xhh", data, r.pos + i * 32) for i in range(count)
    ]
    r.skip(count * 32)
    for width in (6, 8, 2, 4, 2):
        r.skip(r.u32() * width)
    models = {}
    for _ in range(r.u32()):
        model, first = struct.unpack_from("<I12xH", data, r.pos)
        models[model] = first
        r.skip(18)
    return animations, models


def s16(value):
    return (value + 32768) % 65536 - 32768


def transfer_checkpoint(root, pc_level, game, entities, state, stats):
    if any(entry[0][4] != 0 or len(entry[1]) not in (0, 8, 48) for entry in entities):
        raise ValueError(
            "this checkpoint includes unverified spawned or extended entity records"
        )
    base = original_items(pc_level, game, len(entities), root["items"])
    animations, models = original_animations(pc_level, game)
    summary = {}
    for i, ((x, y, z, rot, _, delta, timer, anim, frame, room, _), extra) in enumerate(
        entities
    ):
        obj = root["items"][i]
        original = base[i]
        key = obj["object_key"]
        is_lara = key == "lara"
        flags = delta ^ original[-1]
        if x or y or z or room or is_lara:
            obj["pos"] = dict(
                zip("xyz", [x ^ original[2], y ^ original[3], z ^ original[4]])
            )
            obj["room_num"] = room ^ original[1]
            obj.pop("floor", None)  # TRX recomputes its own sector height on load.
        if rot or is_lara:
            obj["rot"]["y"] = s16(rot ^ original[5])
        if is_lara:
            if len(extra) != 48:
                raise ValueError("missing Lara state")
            (
                vx,
                vy,
                vz,
                pitch,
                hp,
                oxygen,
                _,
                _,
                _,
                _,
                weapon,
                hands,
                back,
                holster,
                spec,
            ) = struct.unpack("<9f6H", extra)
            if any((vx, vy, vz, pitch, spec)) or anim != 103 or weapon != 84:
                raise ValueError("unverified Lara pose, movement or equipment")
            obj["hitpoints"] = round(hp)
            obj.update(speed=0, fall_speed=0, gravity=False)
            root["lara"].update(
                air=round(oxygen * 30),
                calc_fall_speed=0,
                move_angle=obj["rot"]["y"],
                last_pos=obj["pos"].copy(),
            )
            if hands not in (0, 84) or holster not in (0, 84) or back not in (0, 85):
                raise ValueError("unverified checkpoint equipment")
            # TRX equipment mesh indexes are L/R thighs, torso, and R/L hands.
            # The checked archives only contain pistols and a back-mounted shotgun.
            gear = root["lara"]["skin"]["equipment"]
            for mesh, gun in (
                (1, holster),
                (4, holster),
                (7, back),
                (10, hands),
                (13, hands),
            ):
                gun_id = {0: -1, 84: 1, 85: 4}[gun]
                gear[mesh] = {"type": int(bool(gun)), "data": gun_id}
            root["lara"]["gun_status"] = 4 if hands else 0
            root["resume_info"][root["level_num"]]["lara_hitpoints"] = round(hp)
            summary = {
                "position": list(obj["pos"].values()),
                "room": obj["room_num"],
                "health": obj["hitpoints"],
                "air": root["lara"]["air"],
                "yaw": obj["rot"]["y"],
            }
        elif len(extra) == 8:
            hp, _, _ = struct.unpack("<fHH", extra)
            if hp <= 0:
                obj.update(
                    hitpoints=0, active=False, finished=True, status=2, collidable=False
                )
            else:
                obj["hitpoints"] = min(round(hp), obj["max_hitpoints"])
        if not is_lara:
            # Trigger bits/one-shot/reverse have the same positions in both engines.
            if delta & 0x7F00:
                obj["flags"] = (obj["flags"] & ~0x7F00) | (flags & 0x7F00)
            if timer:
                obj["timer"] = timer
            if flags & 0x80 and (key.endswith(("_item", "_option"))):
                obj.update(
                    room_num=-1, active=False, finished=True, status=3, collidable=False
                )
                obj["flags"] |= 0x8000
            elif (delta & 3) and not obj["finished"]:
                obj["active"] = (flags & 3) == 1
                obj["status"] = 1 if obj["active"] else 0
        if not (is_lara or x or y or z or delta & 0x7F00):
            continue
        if models.get(original[0], 65535) != 65535:
            state_id, base_frame, end_frame = animations[models[original[0]] + anim]
            if end_frame < base_frame or frame > end_frame - base_frame + 1:
                raise ValueError(f"animation outside bounds on {key} #{i}")
            obj.update(
                anim_obj=original[0],
                anim_rel=anim,
                current_anim=state_id,
                goal_anim=state_id,
                frame_num=min(base_frame + frame, end_frame),
                prev_frame_num=min(base_frame + frame, end_frame),
            )
    if not summary:
        raise ValueError("no Lara checkpoint found")
    flip_state = struct.unpack_from("<I", state, 288)[0]
    root["flipmap"]["status"] = root["flipmap"]["groups"][0] = bool(flip_state & 0x100)
    root["flipmap"]["table"] = list(state[: len(root["flipmap"]["table"])])
    root["misc"]["are_monks_angry"] = bool(flip_state & 0x200)
    track_flags = [b << 8 for b in state[32:288]]
    root["music"]["flags"] = track_flags
    root["music"].pop("track_flags", None)
    seconds, distance, secrets, pickups, med, ammo, kills = stats
    root["resume_info"][root["level_num"]].update(
        timer=seconds * 30,
        distance_travelled=distance * 445,
        secrets=secrets,
        pickups=pickups,
        medipacks_used=med / 2,
        ammo_used=ammo,
        kills=kills,
    )
    return summary


def transfer_inventory(root, counts, catalogue):
    resume = root["resume_info"][root["level_num"]]
    kept = [
        x
        for x in root["inventory"]["items"]
        if x["object_key"]
        in ("binoculars_option", "compass_option", "stopwatch_option")
    ]
    for item, count in counts.items():
        key = INVENTORY[item]
        kept.append(
            {
                "object_id": catalogue[key],
                "object_key": key,
                "qty": 1 if item in (99, 100) else count,
            }
        )
    root["inventory"]["items"] = kept
    resume.update(
        has_shotgun=100 in counts,
        num_medis=counts.get(108, 0),
        num_big_medis=counts.get(109, 0),
        num_flares=0,
        num_scions=counts.get(150, 0),
        flare_ammo=0,
        shotgun_ammo=counts.get(100, 0) * 6,
    )
    # OLS2 stores shells for an owned shotgun and whole pickup boxes for weapons
    # not yet owned. Preserve those quantities using the retail TR1 TRX gun
    # definitions: 2 shells per shotgun box, 50 magnum and 100 Uzi rounds per box.
    rounds = {
        "shotgun": counts.get(100, 0) * 6 + counts.get(104, 0) * 12,
        "magnums": counts.get(105, 0) * 50,
        "uzis": counts.get(106, 0) * 100,
    }
    for gun, legacy in (
        ("shotgun", "shotgun_ammo"),
        ("magnums", "magnum_ammo"),
        ("uzis", "uzi_ammo"),
    ):
        resume[legacy] = rounds[gun]
        root["lara"][gun]["ammo"] = rounds[gun]
    for block in (resume, root["lara"]):
        for kind in block["ammo"]:
            if kind["gun_key"] != "pistols":
                kind["rounds"] = rounds.get(kind["gun_key"], 0)
    return resume


def convert(game, source, host, output, first_slot):
    archive = source.read_bytes()
    folder = host / f"games/tr{game}"
    catalogue = {}
    for line in (folder / "catalog_objects.csv").read_text().splitlines():
        if "," in line:
            number, name = line.split(",", 1)
            if number.strip().isdigit():
                catalogue[name.strip()] = int(number)
    slots, history = [], {}
    for index, (code, stats, inventory, state, entities) in enumerate(
        read_ols2(archive)
    ):
        if code not in LEVELS[game]:
            raise ValueError(f"unverified level {code} for TR{game}")
        level, filename = LEVELS[game][code]
        template = host / f"saves/tr{game}/save_tr{game}_{level - 1:02}.dat"
        raw = template.read_bytes()
        if len(raw) < 16:
            raise ValueError("truncated TRX template header")
        magic, initial, version, size, unpacked_size = struct.unpack_from(
            "<4shHii", raw
        )
        if magic != b"TRXS" or version != 24:
            raise ValueError("expected TRX v24 native template")
        if size <= 0 or size > len(raw) - 16:
            raise ValueError("invalid TRX template payload size")
        unpacked = zlib.decompress(raw[16 : 16 + size])
        if len(unpacked) != unpacked_size:
            raise ValueError("invalid unpacked TRX template size")
        root = BSON(unpacked).decode()
        if root["level_num"] != level:
            raise ValueError("wrong level template")
        for prev, data in history.items():
            if prev < level:
                root["resume_info"][prev] = copy.deepcopy(data)
                root["resume_info"][prev]["level_completed"] = True
        resume = transfer_inventory(root, inventory, catalogue)
        if state is None:
            history[level] = copy.deepcopy(resume)
        details = (
            transfer_checkpoint(
                root,
                (folder / "levels" / filename).read_bytes(),
                game,
                entities,
                state,
                stats,
            )
            if state
            else {}
        )
        slot = first_slot + index
        if not 1 <= slot <= (25 if game == 1 else 24):
            raise ValueError("slot is outside the default passport range")
        root["save_counter"] = slot
        title = root["level_title"]
        packed = BSON.encode(root)
        compressed = zlib.compress(packed)
        header = struct.pack(
            "<4shHii", magic, initial, version, len(compressed), len(packed)
        )
        caption = title.encode("utf-8")
        # OLS2 has no per-slot wall-clock timestamp. Zero optional flags omit
        # the timestamp in the v24 passport footer.
        extra = struct.pack("<Iiii", 0, slot, level, len(caption)) + caption
        blob = header + compressed + extra
        name = f"tr{game}/save_tr{game}_{slot - 1:02}.dat"
        slots.append(
            (
                name,
                blob,
                dict(
                    game=game,
                    slot=slot,
                    path=name,
                    level=title,
                    checkpoint=bool(state),
                    sha256=hashlib.sha256(blob).hexdigest(),
                    source_level=code,
                    inventory=inventory,
                    **details,
                ),
            )
        )
    for name, blob, _ in slots:
        path = output / name
        if path.exists() and path.read_bytes() != blob:
            raise FileExistsError(path)
    for name, blob, _ in slots:
        path = output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            with path.open("xb") as f:
                f.write(blob)
    return [meta for _, _, meta in slots]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=int, choices=(1, 2, 3), required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--engine-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--first-slot", type=int, default=10)
    args = parser.parse_args()
    if args.first_slot < 1:
        parser.error("first slot must be positive")
    print(
        json.dumps(
            convert(
                args.game, args.source, args.engine_dir, args.output, args.first_slot
            ),
            indent=2,
        )
    )
