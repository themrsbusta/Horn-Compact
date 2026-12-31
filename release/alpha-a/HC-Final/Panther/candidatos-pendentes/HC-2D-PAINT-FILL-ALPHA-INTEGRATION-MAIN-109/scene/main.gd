extends Node
var output = ""
var fixture = {}
var labels = PoolByteArray()
var coverage = PoolByteArray()
var filled = PoolByteArray()
var previous = PoolByteArray()
var texture = ImageTexture.new()
var sprite
var viewport
var records = []
var updates = []
var negative = false
var capture_state
const W = 64
const H = 48
func fail(reason):
    printerr("HC109_FAIL ",reason)
    get_tree().quit(2)
func read_bytes(path):
    var f = File.new()
    if f.open(path,File.READ) != OK:
        return PoolByteArray()
    var b = f.get_buffer(f.get_len())
    f.close()
    return b
func rounded(n,d):
    return int((n+int(d/2))/d)
func fill_region(label):
    var seed_point = fixture.seeds[str(label)]
    var start = int(seed_point[1])*W+int(seed_point[0])
    if labels[start] != label:
        return false
    if filled[start] != 0:
        return true
    var queue = PoolIntArray()
    queue.append(start)
    filled[start] = label
    var head = 0
    while head < queue.size():
        var p = queue[head]
        head += 1
        var x = p % W
        var y = int(p/W)
        var neighbors = []
        if x > 0: neighbors.append(p-1)
        if x+1 < W: neighbors.append(p+1)
        if y > 0: neighbors.append(p-W)
        if y+1 < H: neighbors.append(p+W)
        for q in neighbors:
            if filled[q] == 0 and labels[q] != 0 and (negative or labels[q] == label):
                filled[q] = label
                queue.append(q)
    return true
func compose():
    var data = PoolByteArray()
    data.resize(W*H*4)
    var ink = fixture.ink_rgb
    for p in range(W*H):
        var ia = int(coverage[p])
        var id = int(filled[p])
        var color = fixture.palette.get(str(id),[0,0,0,0])
        var fa = int(color[3])
        var a = ia+rounded(fa*(255-ia),255)
        for c in range(3):
            var v = 0
            if a > 0:
                v = rounded(int(ink[c])*ia*255+int(color[c])*fa*(255-ia),a*255)
            data[p*4+c] = int(clamp(v,0,255))
        data[p*4+3] = a
    return data
func bounds(data):
    var x0 = W
    var y0 = H
    var x1 = -1
    var y1 = -1
    for p in range(W*H):
        var changed = false
        for c in range(4):
            if data[p*4+c] != previous[p*4+c]:
                changed = true
        if changed:
            var x = p % W
            var y = int(p/W)
            x0 = min(x0,x)
            y0 = min(y0,y)
            x1 = max(x1,x)
            y1 = max(y1,y)
    return [x0,y0,max(0,x1-x0+1),max(0,y1-y0+1)]
func write_bytes(name,data):
    var f = File.new()
    if f.open(output.plus_file(name),File.WRITE) != OK:
        return false
    f.store_buffer(data)
    f.close()
    return true
func _ready():
    output = OS.get_environment("HC109_OUTPUT")
    if output.empty():
        output = "user://hc109-%d-%d" % [OS.get_unix_time(),OS.get_ticks_msec()]
    negative = OS.get_environment("HC109_NEGATIVE") == "1"
    var d = Directory.new()
    if d.dir_exists(output) or d.file_exists(output) or d.make_dir_recursive(output) != OK:
        fail("output")
        return
    var f = File.new()
    if f.open("res://fixture/fixture.json",File.READ) != OK:
        fail("fixture")
        return
    var parsed = JSON.parse(f.get_as_text())
    f.close()
    if parsed.error != OK:
        fail("fixture JSON")
        return
    fixture = parsed.result
    labels = read_bytes("res://fixture/labels.bin")
    coverage = read_bytes("res://fixture/coverage.bin")
    if labels.size() != W*H or coverage.size() != W*H:
        fail("fixture dimensions")
        return
    filled.resize(W*H)
    for p in range(W*H):
        filled[p] = 0
    viewport = Viewport.new()
    viewport.size = Vector2(128,96)
    viewport.usage = Viewport.USAGE_2D
    viewport.disable_3d = true
    viewport.world_2d = World2D.new()
    viewport.transparent_bg = false
    viewport.render_target_update_mode = Viewport.UPDATE_ALWAYS
    add_child(viewport)
    var bg = ColorRect.new()
    var rgb = fixture.bg_rgb
    bg.color = Color(float(rgb[0])/255.0,float(rgb[1])/255.0,float(rgb[2])/255.0,1)
    bg.rect_size = Vector2(128,96)
    bg.mouse_filter = Control.MOUSE_FILTER_IGNORE
    viewport.add_child(bg)
    sprite = Sprite.new()
    sprite.centered = false
    sprite.texture = texture
    viewport.add_child(sprite)
    print("HC109_OUTPUT ",ProjectSettings.globalize_path(output))
    capture_state = run_cases()
func run_cases():
    var f = File.new()
    if f.open("res://fixture/manifest.json",File.READ) != OK:
        fail("manifest")
        return
    var parsed = JSON.parse(f.get_as_text())
    f.close()
    if parsed.error != OK:
        fail("manifest JSON")
        return
    var cases = parsed.result.cases
    for step in range(4):
        var t = OS.get_ticks_usec()
        if step > 0 and not fill_region(step):
            fail("seed")
            return
        var data = compose()
        var cpu_us = OS.get_ticks_usec()-t
        var img = Image.new()
        img.create_from_data(W,H,false,Image.FORMAT_RGBA8,data)
        var box = [0,0,W,H] if step == 0 else bounds(data)
        t = OS.get_ticks_usec()
        var method = "create"
        var upload_bytes = W*H*4
        if step == 0:
            texture.create_from_image(img,0)
        elif box[2] > 0 and box[3] > 0:
            if OS.get_current_video_driver() == OS.VIDEO_DRIVER_GLES3:
                method = "partial"
                upload_bytes = box[2]*box[3]*4
                VisualServer.texture_set_data_partial(texture.get_rid(),img,box[0],box[1],box[2],box[3],box[0],box[1],0)
            else:
                method = "full_fallback"
                texture.set_data(img)
        else:
            method = "none"
            upload_bytes = 0
        var upload_us = OS.get_ticks_usec()-t
        updates.append({"step":step,"bbox":box,"cpu_us":cpu_us,"upload_call_us":upload_us,
            "method":method,"upload_bytes":upload_bytes,"static_bytes":OS.get_static_memory_usage()})
        if not write_bytes("paint-%d.rgba" % step,data):
            fail("paint write")
            return
        previous = data
        for entry in cases:
            if int(entry.step) != step:
                continue
            sprite.scale = Vector2(float(entry.scale),float(entry.scale))
            t = OS.get_ticks_usec()
            yield(VisualServer,"frame_post_draw")
            yield(VisualServer,"frame_post_draw")
            var image = viewport.get_texture().get_data()
            if image == null or image.get_width() != 128 or image.get_height() != 96:
                fail("readback")
                return
            image.flip_y()
            image.convert(Image.FORMAT_RGBA8)
            var rgba = image.get_data()
            if rgba.size() != 128*96*4 or not write_bytes(str(entry.id)+".rgba",rgba):
                fail("capture write")
                return
            records.append({"id":entry.id,"width":128,"height":96,"roi":[0,0,128,96],
                "filter":"nearest","elapsed_us":OS.get_ticks_usec()-t,"step":step,"scale":entry.scale})
    if f.open(output.plus_file("manifest.json"),File.WRITE) != OK:
        fail("output manifest")
        return
    f.store_string(JSON.print({"format":"hc109-capture/1","cases":records,"updates":updates,
        "negative":negative,"engine":Engine.get_version_info()}, "  "))
    f.close()
    print("HC109_DONE ",records.size())
    if not OS.get_environment("HC109_OUTPUT").empty():
        get_tree().quit()
