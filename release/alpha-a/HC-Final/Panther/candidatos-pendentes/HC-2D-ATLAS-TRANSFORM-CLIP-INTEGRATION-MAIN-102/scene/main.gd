extends Node
const Painter = preload("res://painter.gd")
const WIDTH = 128
const HEIGHT = 96
var viewport
var painter
var clip
var cases = []
var output = ""
var preview_index = 0
var capture_state

func read_cases():
    var f = File.new()
    if f.open("res://cases.json",File.READ) != OK:
        return []
    var parsed = JSON.parse(f.get_as_text())
    f.close()
    if parsed.error != OK or typeof(parsed.result) != TYPE_DICTIONARY:
        return []
    if parsed.result.get("format","") != "hc102-cases/1":
        return []
    return parsed.result.get("cases",[])

func fail(reason):
    printerr("HC102_FAIL ",reason)
    set_process(false)
    # Preview remains open when no export was requested.
    if not output.empty():
        get_tree().quit(2)

func _ready():
    output = OS.get_environment("HC102_OUTPUT")
    cases = read_cases()
    if cases.empty():
        fail("invalid cases")
        return
    var texture = ResourceLoader.load("res://assets/atlas.png","Texture")
    if texture == null or not (texture is Texture):
        fail("atlas missing; import project first")
        return
    viewport = Viewport.new()
    viewport.size = Vector2(WIDTH,HEIGHT)
    viewport.disable_3d = true
    viewport.usage = Viewport.USAGE_2D
    viewport.transparent_bg = false
    viewport.world_2d = World2D.new()
    viewport.render_target_update_mode = Viewport.UPDATE_ALWAYS
    add_child(viewport)
    painter = Painter.new()
    painter.atlas = texture
    var background = ColorRect.new()
    background.color = Color(0.08,0.10,0.14,1.0)
    background.rect_size = Vector2(WIDTH,HEIGHT)
    background.mouse_filter = Control.MOUSE_FILTER_IGNORE
    viewport.add_child(background)
    clip = Control.new()
    clip.rect_clip_content = true
    clip.mouse_filter = Control.MOUSE_FILTER_IGNORE
    viewport.add_child(clip)
    clip.add_child(painter)
    if output.empty():
        var preview = Sprite.new()
        preview.centered = false
        preview.texture = viewport.get_texture()
        preview.flip_v = true
        preview.scale = Vector2(4,4)
        add_child(preview)
        set_clip(cases[0])
        painter.set_case(cases[0])
        print("HC102_PREVIEW use left/right; no export requested")
        return
    var dir = Directory.new()
    if dir.dir_exists(output) or dir.file_exists(output) or dir.make_dir_recursive(output) != OK:
        fail("HC102_OUTPUT must be a new directory")
        return
    print("HC102_OUTPUT ",ProjectSettings.globalize_path(output))
    capture_state = capture_all()

func _unhandled_key_input(event):
    if not output.empty() or cases.empty() or painter == null:
        return
    if event is InputEventKey and event.pressed and not event.echo:
        if event.scancode == KEY_RIGHT:
            preview_index = (preview_index+1) % cases.size()
            set_clip(cases[preview_index])
            painter.set_case(cases[preview_index])
        elif event.scancode == KEY_LEFT:
            preview_index = (preview_index+cases.size()-1) % cases.size()
            set_clip(cases[preview_index])
            painter.set_case(cases[preview_index])

func set_clip(item):
    var r = item.get("scissor",[0,0,WIDTH,HEIGHT])
    clip.rect_position = Vector2(r[0],r[1])
    clip.rect_size = Vector2(r[2],r[3])
    painter.position = -clip.rect_position

func capture_all():
    var results = []
    for item in cases:
        var t0 = OS.get_ticks_usec()
        set_clip(item)
        painter.set_case(item)
        # Wait for a queued CanvasItem redraw and a completed viewport draw.
        yield(VisualServer,"frame_post_draw")
        yield(VisualServer,"frame_post_draw")
        var image = viewport.get_texture().get_data()
        if image == null or image.get_width() != WIDTH or image.get_height() != HEIGHT:
            fail("viewport readback")
            return
        image.flip_y()
        image.convert(Image.FORMAT_RGBA8)
        var rgba = image.get_data()
        if rgba.size() != WIDTH*HEIGHT*4:
            fail("RGBA8 byte count")
            return
        var elapsed = OS.get_ticks_usec()-t0
        var f = File.new()
        if f.open(output.plus_file(str(item["id"])+".rgba"),File.WRITE) != OK:
            fail("RGBA write")
            return
        f.store_buffer(rgba)
        var write_error = f.get_error()
        f.close()
        if write_error != OK:
            fail("RGBA write error")
            return
        results.append({"id":item["id"],"width":WIDTH,"height":HEIGHT,
            "roi":item["roi"],"filter":item["filter"],"elapsed_us":elapsed})
    var manifest = {"format":"hc102-capture/1","pixel_format":"RGBA8",
        "orientation":"top-down","cases":results,"engine":Engine.get_version_info(),
        "video_driver":OS.get_current_video_driver()}
    var manifest_file = File.new()
    if manifest_file.open(output.plus_file("manifest.json"),File.WRITE) != OK:
        fail("manifest write")
        return
    manifest_file.store_string(JSON.print(manifest,"  "))
    var manifest_error = manifest_file.get_error()
    manifest_file.close()
    if manifest_error != OK:
        fail("manifest write error")
        return
    print("HC102_DONE cases=",results.size())
    get_tree().quit(0)
