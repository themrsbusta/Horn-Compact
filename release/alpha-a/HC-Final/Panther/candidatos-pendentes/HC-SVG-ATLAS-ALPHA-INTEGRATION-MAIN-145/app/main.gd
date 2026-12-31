extends Node
var viewport
var background
var sprites = []
var config = {}
var tiles = []
var textures = {}
var run_dir = ""
func _ready():
    run_dir = ("/sdcard/Android/data/com.panthera.hc.sdkconsumer/files/hc145-" if OS.get_name() == "Android" else "user://hc145-") + str(OS.get_ticks_usec())
    var dir = Directory.new()
    if dir.dir_exists(run_dir) or dir.make_dir(run_dir) != OK:
        printerr("HC145_ERROR|directory")
        return
    var f = File.new()
    if f.open("res://atlas.json",File.READ) != OK:
        printerr("HC145_ERROR|contract")
        return
    var parsed = JSON.parse(f.get_as_text())
    f.close()
    if parsed.error != OK:
        printerr("HC145_ERROR|json")
        return
    config = parsed.result
    tiles = config.tiles
    for name in ["atlas-normalized","atlas-alpha-normalized"]:
        var tex = load("res://" + name + ".svg")
        if tex == null:
            printerr("HC145_ERROR|texture")
            return
        tex.flags = 0
        textures[name] = tex
    viewport = Viewport.new()
    viewport.size = Vector2(64,48)
    viewport.disable_3d = true
    viewport.usage = Viewport.USAGE_2D
    viewport.world_2d = World2D.new()
    viewport.render_target_update_mode = Viewport.UPDATE_ALWAYS
    viewport.transparent_bg = true
    add_child(viewport)
    background = ColorRect.new()
    background.rect_size = Vector2(64,48)
    viewport.add_child(background)
    run_cases()

func clear_sprites():
    for s in sprites:
        viewport.remove_child(s)
        s.queue_free()
    sprites = []

func add_tile(index, destination, texture_name, scale_factor = 1.0):
    var a = AtlasTexture.new()
    a.atlas = textures[texture_name]
    var r = tiles[index].rect
    a.region = Rect2(r[0],r[1],r[2],r[3])
    a.filter_clip = true
    var s = Sprite.new()
    s.centered = false
    s.texture = a
    s.position = destination
    s.scale = Vector2(scale_factor,scale_factor)
    viewport.add_child(s)
    sprites.append(s)

func set_case(name):
    clear_sprites()
    var bg = "dark"
    if name == "atlas-light" or name == "alpha-change":
        bg = "light"
    var transparent = name == "atlas" or name.begins_with("tile-") or name == "scale-tile"
    background.visible = not transparent
    var rgb = config.backgrounds[bg]
    background.color = Color(rgb[0]/255.0,rgb[1]/255.0,rgb[2]/255.0,1)
    var texname = "atlas-alpha-normalized" if name == "alpha-change" else "atlas-normalized"
    if name.begins_with("tile-"):
        var index = int(name.substr(5,2))
        add_tile(index,Vector2.ZERO,texname)
    elif name == "scale-tile":
        add_tile(0,Vector2(4,4),texname,2.0)
    else:
        for i in range(tiles.size()):
            var index = i
            if name == "region-swap" and i < 2:
                index = 1-i
            var r = tiles[i].rect
            add_tile(index,Vector2(r[0],r[1]),texname)

func run_cases():
    var names = ["atlas","atlas-dark","atlas-light","region-swap","alpha-change","scale-tile"]
    for i in range(8):
        names.append("tile-%02d" % i)
    print("HC145_BEGIN")
    for name in names:
        set_case(name)
        yield(VisualServer,"frame_post_draw")
        yield(VisualServer,"frame_post_draw")
        var frame = viewport.get_texture().get_data()
        if frame == null or frame.get_width()!=64 or frame.get_height()!=48:
            printerr("HC145_ERROR|readback|",name)
            return
        frame.flip_y()
        frame.convert(Image.FORMAT_RGBA8)
        var f = File.new()
        var path = run_dir.plus_file(name + ".rgba")
        if f.file_exists(path) or f.open(path,File.WRITE) != OK:
            printerr("HC145_ERROR|write|",name)
            return
        f.store_buffer(frame.get_data())
        f.close()
        print("HC145_SAVED|",name)
    print("HC145_DONE|",run_dir)
