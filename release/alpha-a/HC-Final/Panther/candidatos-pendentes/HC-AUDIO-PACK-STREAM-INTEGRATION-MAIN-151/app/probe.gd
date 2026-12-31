extends Node
signal finished(report)

export(bool) var auto_start = true
export(bool) var quit_on_finish = false
export(String, FILE, "*.json") var contract_asset = "res://contract.json"
export(String, FILE, "*.pck") var pack_asset = "res://fixtures.pck"
var run_dir = ""
var report = {}

func _ready():
    if auto_start:
        call_deferred("run_probe")

func read_bytes(path):
    var f = File.new()
    if f.open(path, File.READ) != OK:
        return PoolByteArray()
    var data = f.get_buffer(f.get_len())
    f.close()
    return data

func digest(data):
    var h = HashingContext.new()
    h.start(HashingContext.HASH_SHA256)
    h.update(data)
    return h.finish().hex_encode()

# Adapted from OS135's verified_pack table checks. Mounted files remain on disk.
func valid_table(path):
    var f = File.new()
    if f.open(path,File.READ) != OK:
        return false
    var size = f.get_len()
    if size < 88 or f.get_32() != 0x43504447 or f.get_32() != 1 or f.get_32() != 3:
        f.close()
        return false
    var minor = f.get_32()
    f.get_32()
    for _i in range(16):
        f.get_32()
    var count = f.get_32()
    if minor > 6 or count != 4:
        f.close()
        return false
    var paths = {}
    var offsets = []
    for _i in range(count):
        if f.get_position()+4 > size:
            f.close()
            return false
        var length = f.get_32()
        if length < 1 or length > 4096 or f.get_position()+length+32 > size:
            f.close()
            return false
        var name = f.get_buffer(length).get_string_from_utf8()
        var offset = f.get_64()
        var length_data = f.get_64()
        f.get_buffer(16)
        if not name.begins_with("res://hc151/") or name.find("..") >= 0 or paths.has(name) or offset < 0 or length_data < 0 or offset+length_data > size:
            f.close()
            return false
        paths[name] = true
        offsets.append(offset)
    var table_end = f.get_position()
    f.close()
    for offset in offsets:
        if offset < table_end:
            return false
    return true

func memory():
    var bytes = null
    if OS.has_method("get_static_memory_usage"):
        bytes = OS.call("get_static_memory_usage")
    return {"static_bytes":bytes, "resources":Performance.get_monitor(Performance.OBJECT_RESOURCE_COUNT),
        "objects":Performance.get_monitor(Performance.OBJECT_COUNT)}

func load_stream(path, fmt):
    var f = File.new()
    if not f.file_exists(path) or f.open(path, File.READ) != OK:
        return null
    if fmt == "ogg":
        var data = f.get_buffer(f.get_len())
        f.close()
        var stream = AudioStreamOGGVorbis.new()
        stream.set_data(data)
        return stream
    if f.get_buffer(4).get_string_from_ascii() != "RIFF":
        f.close()
        return null
    f.get_32()
    if f.get_buffer(4).get_string_from_ascii() != "WAVE":
        f.close()
        return null
    var channels = 0
    var rate = 0
    var bits = 0
    var encoding = 0
    var pcm = PoolByteArray()
    while f.get_position() + 8 <= f.get_len():
        var tag = f.get_buffer(4).get_string_from_ascii()
        var size = f.get_32()
        var end = f.get_position() + size
        if end > f.get_len():
            f.close()
            return null
        if tag == "fmt " and size >= 16:
            encoding = f.get_16()
            channels = f.get_16()
            rate = f.get_32()
            f.get_32()
            f.get_16()
            bits = f.get_16()
        elif tag == "data":
            pcm = f.get_buffer(size)
        f.seek(min(end + (size % 2), f.get_len()))
    f.close()
    if encoding != 1 or bits != 16 or not (channels in [1,2]) or rate <= 0 or pcm.size() == 0:
        return null
    var sample = AudioStreamSample.new()
    sample.format = AudioStreamSample.FORMAT_16_BITS
    sample.mix_rate = rate
    sample.stereo = channels == 2
    sample.data = pcm
    return sample

func sample_player(player, start, phase):
    return {"ms":OS.get_ticks_msec()-start, "phase":phase,
        "playing":player.playing, "position":player.get_playback_position()}

func run_case(c, iteration):
    var row = {"id":c.id, "iteration":iteration, "before":memory(), "samples":[]}
    var t = OS.get_ticks_msec()
    var stream = load_stream(c.path, c.format)
    row.load_ms = OS.get_ticks_msec()-t
    row.loaded = stream != null
    if stream == null:
        return row
    row.duration = stream.get_length()
    var weak = weakref(stream)
    if stream is AudioStreamSample:
        stream.loop_mode = AudioStreamSample.LOOP_FORWARD
        stream.loop_begin = 0
        stream.loop_end = int(c.frames)
    elif stream is AudioStreamOGGVorbis:
        stream.loop = true
    var player = AudioStreamPlayer.new()
    add_child(player)
    player.volume_db = -12
    player.stream = stream
    t = OS.get_ticks_msec()
    player.play()
    while OS.get_ticks_msec()-t < 90:
        yield(get_tree(), "idle_frame")
    row.samples.append(sample_player(player,t,"before_seek"))
    var target = min(0.2, row.duration * 0.5)
    row.seek_target = target
    row.seek_ms = OS.get_ticks_msec()-t
    player.seek(target)
    row.samples.append(sample_player(player,t,"seek_immediate"))
    while OS.get_ticks_msec()-t < int(row.seek_ms)+int(row.duration*2200.0)+150:
        yield(get_tree(), "idle_frame")
        row.samples.append(sample_player(player,t,"loop"))
    player.stop()
    row.samples.append(sample_player(player,t,"stopped"))
    player.stream = null
    stream = null
    player.queue_free()
    player = null
    var release_start = OS.get_ticks_msec()
    while weak.get_ref() != null and OS.get_ticks_msec()-release_start < 1500:
        yield(get_tree(), "idle_frame")
    row.release_ms = OS.get_ticks_msec()-release_start
    row.released = weak.get_ref() == null
    row.after = memory()
    return row

func run_probe():
    var f = File.new()
    var d = Directory.new()
    var raw = read_bytes(contract_asset)
    var parsed = JSON.parse(raw.get_string_from_utf8())
    if parsed.error != OK:
        emit_signal("finished", {"error":"contract"})
        return
    var contract = parsed.result
    run_dir = ("/sdcard/Android/data/com.panthera.hc.sdkconsumer/files/hc151-%d-%d" if OS.get_name() == "Android" else "user://hc151-%d-%d") % [OS.get_unix_time(),OS.get_ticks_usec()]
    if d.make_dir(run_dir) != OK:
        emit_signal("finished", {"error":"output directory"})
        return
    var pack = read_bytes(pack_asset)
    report = {"format":"hc151-report/1", "platform":OS.get_name(), "engine":Engine.get_version_info(),
        "pack_sha256":digest(pack), "cases":[], "output":run_dir}
    var pack_path = run_dir.plus_file("fixtures.pck")
    if digest(pack) != contract.pack_sha256 or f.open(pack_path, File.WRITE) != OK:
        finish_report("pack hash or write")
        return
    f.store_buffer(pack)
    f.close()
    if digest(read_bytes(pack_path)) != contract.pack_sha256 or not valid_table(pack_path):
        finish_report("staged pack verification")
        return
    report.mounted = ProjectSettings.load_resource_pack(pack_path, false)
    if not report.mounted:
        finish_report("mount")
        return
    report.missing_detected = load_stream("res://hc151/missing.wav","wav") == null
    for iteration in range(2):
        for c in contract.cases:
            var data = read_bytes(c.path)
            if digest(data) != c.sha256:
                finish_report("resource hash: "+str(c.id))
                return
            var state = run_case(c,iteration)
            var row = state
            if state is GDScriptFunctionState:
                row = yield(state,"completed")
            report.cases.append(row)
    finish_report("")

func finish_report(error):
    report.error = error
    report.complete = error == "" and report.cases.size() == 8
    var f = File.new()
    if f.open(run_dir.plus_file("report.json"),File.WRITE) == OK:
        f.store_string(JSON.print(report,"  "))
        f.close()
    print("HC151_DONE|",run_dir,"|",report.complete)
    emit_signal("finished",report)
    if quit_on_finish:
        get_tree().quit()
