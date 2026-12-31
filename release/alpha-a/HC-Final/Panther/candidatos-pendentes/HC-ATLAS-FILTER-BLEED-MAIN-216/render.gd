extends Node

const SIZE = 20
const REGION = Vector2(4, 2)
var viewport
var sprite
var output = ""
var records = []

func alpha_at(x, y):
    # The alpha rule from the pinned OS138 fixture.
    return (int(x) % 3 != 0) and (int(y) % 2 == 0)

func region_image(pattern):
    var im = Image.new()
    im.create(4, 2, false, Image.FORMAT_RGBA8)
    var generated = Image.new()
    if pattern == "os102":
        var f = File.new()
        if f.open(OS.get_environment("HC216_ATLAS"), File.READ) != OK:
            push_error("Missing pinned OS102 atlas")
            return im
        var data = f.get_buffer(4096)
        f.close()
        generated.create_from_data(32, 32, false, Image.FORMAT_RGBA8, data)
        generated.lock()
    im.lock()
    for y in range(2):
        for x in range(4):
            var c = Color(1, 0, 0, 1)
            if pattern == "os138":
                var sx = x + 2
                c = Color(float(sx)/7.0, float(y)/3.0, 0.5, 1.0 if alpha_at(sx,y) else 0.0)
            elif pattern == "os102":
                c = generated.get_pixel(x+1,y+1)
            im.set_pixel(x,y,c)
    im.unlock()
    if pattern == "os102":
        generated.unlock()
    return im

func texture_for(pattern, layout, filtered):
    var region = region_image(pattern)
    if layout == "reference":
        var single = ImageTexture.new()
        single.create_from_image(region, Texture.FLAG_FILTER if filtered else 0)
        return single
    var atlas = Image.new()
    atlas.create(10, 4, false, Image.FORMAT_RGBA8)
    atlas.lock()
    region.lock()
    for y in range(4):
        for x in range(10):
            var c = Color(0, 1, 0, 1)
            var inside = x >= 1 and x < 5 and y >= 1 and y < 3
            var padded = layout == "extruded" and x <= 5
            if inside or padded:
                c = region.get_pixel(int(clamp(x-1, 0, 3)), int(clamp(y-1, 0, 1)))
            atlas.set_pixel(x,y,c)
    region.unlock()
    atlas.unlock()
    var texture = ImageTexture.new()
    texture.create_from_image(atlas, Texture.FLAG_FILTER if filtered else 0)
    return texture

func finish(message):
    var f = File.new()
    if f.open(output.plus_file("capture.json"), File.WRITE) == OK:
        f.store_string(JSON.print({"format":"hc216-capture/1","error":message,
            "engine":Engine.get_version_info(),"adapter":VisualServer.get_video_adapter_name(),
            "vendor":VisualServer.get_video_adapter_vendor(),"records":records}, "  "))
        f.close()
    print("HC216_CAPTURE ", records.size(), " ", message)
    get_tree().quit(0 if message == "" else 2)

func _ready():
    call_deferred("capture")

func capture():
    output = OS.get_environment("HC216_OUTPUT")
    var dir = Directory.new()
    if output == "" or dir.dir_exists(output) or dir.make_dir_recursive(output) != OK:
        get_tree().quit(2)
        return
    viewport = Viewport.new()
    viewport.size = Vector2(SIZE, SIZE)
    viewport.disable_3d = true
    viewport.usage = Viewport.USAGE_2D
    viewport.hdr = false
    viewport.transparent_bg = true
    viewport.world_2d = World2D.new()
    viewport.render_target_update_mode = Viewport.UPDATE_ALWAYS
    add_child(viewport)
    sprite = Sprite.new()
    sprite.centered = false
    viewport.add_child(sprite)
    for pattern in ["solid", "os138", "os102"]:
        for scale_value in [1.0, 1.5, 2.0, 2.5, 3.0]:
            for phase in [0.0, 0.25, 0.5, 0.75]:
                for config in ["reference-nearest", "reference-linear", "nearest", "linear", "extruded", "clipped"]:
                    var filtered = config != "nearest" and config != "reference-nearest"
                    var layout = "reference" if config.begins_with("reference") else ("extruded" if config == "extruded" else "plain")
                    sprite.texture = texture_for(pattern, layout, filtered)
                    sprite.region_enabled = layout != "reference"
                    sprite.region_rect = Rect2(1, 1, REGION.x, REGION.y)
                    sprite.region_filter_clip = config == "clipped"
                    sprite.position = Vector2(3+phase, 3+phase)
                    sprite.scale = Vector2(scale_value, scale_value)
                    yield(VisualServer, "frame_post_draw")
                    yield(VisualServer, "frame_post_draw")
                    var im = viewport.get_texture().get_data()
                    if im == null or im.get_width() != SIZE or im.get_height() != SIZE:
                        finish("readback dimensions")
                        return
                    im.flip_y()
                    im.convert(Image.FORMAT_RGBA8)
                    var stem = "%03d" % records.size()
                    var f = File.new()
                    if f.open(output.plus_file(stem+".rgba"), File.WRITE) != OK:
                        finish("write failed")
                        return
                    f.store_buffer(im.get_data())
                    f.close()
                    records.append({"file":stem+".rgba","pattern":pattern,"scale":scale_value,
                        "phase":phase,"config":config,"region_filter_clip":sprite.region_filter_clip})
    finish("")
