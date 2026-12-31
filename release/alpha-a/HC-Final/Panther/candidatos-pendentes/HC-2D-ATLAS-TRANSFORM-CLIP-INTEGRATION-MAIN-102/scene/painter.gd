extends Node2D
# All drawing is local to the isolated 128 x 96 viewport.
var atlas
var case_data = {}

func set_case(data):
    case_data = data
    if atlas != null:
        atlas.flags = Texture.FLAG_FILTER if data["filter"] == "linear" else 0
    update()

func _draw():
    if atlas == null or case_data.empty():
        return
    for item in case_data["draws"]:
        var src = item["src"]
        var pos = item["pos"]
        var scale_value = item["scale"]
        var tint = item["color"]
        draw_set_transform(Vector2(pos[0],pos[1]),deg2rad(float(item["angle"])),
            Vector2(scale_value[0],scale_value[1]))
        var dest_size = item.get("dst_size",[src[2],src[3]])
        var size = Vector2(dest_size[0],dest_size[1])
        var dest = Rect2(-size*0.5,size)
        draw_texture_rect_region(atlas,dest,Rect2(src[0],src[1],src[2],src[3]),
            Color(tint[0],tint[1],tint[2],tint[3]),false,null,bool(item["clip"]))
    draw_set_transform(Vector2.ZERO,0.0,Vector2.ONE)
