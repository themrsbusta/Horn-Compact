extends Node

const COUNT = 144
const FORMATS = ["wav", "ogg"]
const MODES = ["active", "negative"]
const END_FRAME = 200
const ACTIONS = {30:"pause", 50:"resume", 75:"pause", 95:"resume", 120:"pause", 140:"resume", 165:"stop", 180:"release"}
var players = []
var assets = {}
var asset_weak = []
var player_weak = []
var frames = []
var events = []
var system_events = []
var run_dir = ""
var bus = ""
var tick = 0
var case_index = 0
var mode_index = 0
var simulated_pause = false
var app_paused = false
var stopped = false
var released = false
var ready_for_events = false
var done = false
var failed = false
var start_us = 0
var actual_cycles = 0
var gate_announced = false
var saw_pause = false

func snapshot():
    var playing = 0
    var paused = 0
    for p in players:
        if is_instance_valid(p):
            if p.playing:
                playing += 1
            if p.stream_paused:
                paused += 1
    return {"playing_nodes":playing,"paused_nodes":paused,"bus_left_db":peak("get_bus_peak_volume_left_db")}

func _notification(what):
    if what == MainLoop.NOTIFICATION_APP_PAUSED or what == MainLoop.NOTIFICATION_APP_RESUMED:
        app_paused = what == MainLoop.NOTIFICATION_APP_PAUSED
        if ready_for_events:
            if gate_announced and app_paused:
                saw_pause = true
            elif gate_announced and saw_pause and not app_paused:
                actual_cycles += 1
                saw_pause = false
            apply_pause()
            var row = {"kind":"app_paused" if app_paused else "app_resumed", "time_us":OS.get_ticks_usec(), "frame":tick, "cycles":actual_cycles, "snapshot":snapshot()}
            system_events.append(row)
            print("HC144_SYSTEM|",JSON.print(row))
    elif what == MainLoop.NOTIFICATION_WM_FOCUS_IN or what == MainLoop.NOTIFICATION_WM_FOCUS_OUT:
        if ready_for_events:
            system_events.append({"kind":"window_focus_in" if what == MainLoop.NOTIFICATION_WM_FOCUS_IN else "window_focus_out", "time_us":OS.get_ticks_usec(), "frame":tick})

func fail(reason):
    failed = true
    printerr("HC144_FAIL|", reason)
    set_process(false)

func _ready():
    Engine.target_fps = 60
    var d = Directory.new()
    run_dir = ("/sdcard/Android/data/com.panthera.hc.sdkconsumer/files/hc144-" if OS.get_name() == "Android" else "user://hc144-") + str(OS.get_ticks_usec())
    if d.dir_exists(run_dir) or d.make_dir(run_dir) != OK:
        fail("Cannot create new output directory")
        return
    var f = File.new()
    if f.open("res://audio-contract.json", File.READ) != OK:
        fail("Missing contract")
        return
    var parsed = JSON.parse(f.get_as_text())
    f.close()
    if parsed.error != OK or not parsed.result is Dictionary:
        fail("Invalid contract")
        return
    for fmt in FORMATS:
        assets[fmt] = []
        for path in parsed.result[fmt]:
            var stream = ResourceLoader.load(path, "AudioStream")
            if stream is AudioStreamSample:
                stream.loop_mode = AudioStreamSample.LOOP_FORWARD
                stream.loop_begin = 0
                stream.loop_end = int(stream.get_length() * stream.mix_rate)
            elif stream is AudioStreamOGGVorbis:
                stream.loop = true
            else:
                fail("Unsupported stream " + str(path))
                return
            assets[fmt].append(stream)
            asset_weak.append(weakref(stream))
        if assets[fmt].empty():
            fail("Empty format")
            return
    bus = "HC144"
    if AudioServer.get_bus_index(bus) >= 0:
        fail("Bus already exists")
        return
    AudioServer.add_bus()
    AudioServer.set_bus_name(AudioServer.bus_count - 1, bus)
    get_tree().set_auto_accept_quit(false)
    ready_for_events = true
    start_case()

func start_case():
    tick = 0
    frames = []
    events = []
    player_weak = []
    players = []
    simulated_pause = false
    stopped = false
    released = false
    var fmt = FORMATS[case_index]
    for i in range(COUNT):
        var p = AudioStreamPlayer.new()
        p.bus = bus
        p.volume_db = -48
        p.stream = assets[fmt][i % assets[fmt].size()]
        add_child(p)
        players.append(p)
        player_weak.append(weakref(p))
    start_us = OS.get_ticks_usec()
    if MODES[mode_index] == "active":
        for p in players:
            p.play()
    apply_pause()
    record_event("start")

func apply_pause():
    if stopped or released or MODES[mode_index] != "active":
        return
    for p in players:
        p.stream_paused = simulated_pause or app_paused

func record_event(kind):
    events.append({"kind":kind, "frame":tick, "time_us":OS.get_ticks_usec(), "simulated":true})

func action(kind):
    if kind == "pause":
        simulated_pause = true
        apply_pause()
    elif kind == "resume":
        simulated_pause = false
        apply_pause()
    elif kind == "stop":
        stopped = true
        for p in players:
            p.stop()
    elif kind == "release":
        released = true
        for p in players:
            p.stop()
            p.stream = null
            p.queue_free()
        players = []
    record_event(kind)

func peak(method):
    var index = AudioServer.get_bus_index(bus)
    if index < 0 or AudioServer.get_bus_channels(index) < 1 or not AudioServer.has_method(method):
        return null
    var v = AudioServer.call(method, index, 0)
    if is_inf(v) or is_nan(v):
        return null
    return v

func _process(delta):
    if failed or done or not ready_for_events:
        return
    if case_index == 0 and mode_index == 0 and tick == 20 and actual_cycles < 3:
        if not gate_announced:
            gate_announced = true
            print("HC144_READY|",JSON.print(snapshot()))
        return
    if tick == END_FRAME:
        finish_case()
        return
    if ACTIONS.has(tick):
        action(ACTIONS[tick])
    var playing = 0
    var paused = 0
    var assigned = 0
    for p in players:
        if p.playing:
            playing += 1
        if p.stream_paused:
            paused += 1
        if p.stream != null:
            assigned += 1
    frames.append({"frame":tick, "elapsed_us":OS.get_ticks_usec()-start_us,
        "delta_us":delta*1000000.0, "playing_nodes":playing,
        "paused_nodes":paused, "assigned_streams":assigned,
        "simulated_pause":simulated_pause, "app_paused":app_paused,
        "stopped":stopped, "released":released,
        "static_bytes":OS.get_static_memory_usage(),
        "bus_left_db":peak("get_bus_peak_volume_left_db"),
        "bus_right_db":peak("get_bus_peak_volume_right_db")})
    tick += 1

func finish_case():
    record_event("case_end")
    var live_nodes = 0
    for ref in player_weak:
        if ref.get_ref() != null:
            live_nodes += 1
    var fmt = FORMATS[case_index]
    var mode = MODES[mode_index]
    var payload = {"format":"hc144/1", "codec":fmt, "mode":mode, "players":COUNT,
        "events":events, "frames":frames, "live_nodes_after_release":live_nodes,
        "system_events_to_date":system_events, "assets_retained":true}
    var path = run_dir.plus_file(fmt + "-" + mode + ".json")
    var f = File.new()
    if f.file_exists(path) or f.open(path, File.WRITE) != OK:
        fail("Cannot write " + path)
        return
    f.store_string(JSON.print(payload))
    f.close()
    print("HC144_CASE|", fmt, "|", mode, "|", path)
    mode_index += 1
    if mode_index == MODES.size():
        mode_index = 0
        case_index += 1
    if case_index == FORMATS.size():
        finish_run()
    else:
        start_case()

func finish_run():
    done = true
    assets.clear()
    var live_assets = 0
    for ref in asset_weak:
        if ref.get_ref() != null:
            live_assets += 1
    var f = File.new()
    var path = run_dir.plus_file("summary.json")
    if f.file_exists(path) or f.open(path, File.WRITE) != OK:
        fail("Cannot write summary")
        return
    var summary = {"format":"hc144-summary/1","completed":true,"actual_cycles":actual_cycles,
        "live_assets_immediately_after_clear":live_assets,"system_events":system_events}
    f.store_string(JSON.print(summary))
    f.close()
    print("HC144_SUMMARY_SAVED|",path)
    var index = AudioServer.get_bus_index(bus)
    if index > 0:
        AudioServer.remove_bus(index)
    print("HC144_DONE|", run_dir)
    set_process(false)
    if OS.get_cmdline_args().has("--hc144-quit"):
        get_tree().quit()

func close_requested():
    if not done:
        system_events.append({"kind":"quit_request", "time_us":OS.get_ticks_usec(), "frame":tick})
        var f = File.new()
        var path = run_dir.plus_file("aborted.json")
        if not f.file_exists(path) and f.open(path, File.WRITE) == OK:
            f.store_string(JSON.print({"format":"hc144-abort/1", "completed":false,
                "case_index":case_index, "mode_index":mode_index, "frames":frames,
                "events":events, "system_events":system_events}))
            f.close()
        for p in players:
            if is_instance_valid(p):
                p.stop()
                p.stream = null
        print("HC144_ABORT|", run_dir)
    get_tree().quit()

func _exit_tree():
    ready_for_events = false
    for p in players:
        if is_instance_valid(p):
            p.stop()
            p.stream = null
