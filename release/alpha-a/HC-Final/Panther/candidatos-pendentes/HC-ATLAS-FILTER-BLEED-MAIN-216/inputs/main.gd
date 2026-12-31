extends Node2D

var checks = []
var mismatches = []

func check(label, ok):
    checks.append({"name": label, "passed": bool(ok)})

func alpha_at(x, y):
    return (int(x) % 3 != 0) and (int(y) % 2 == 0)

func inspect_pixels(sprite, origin, dimensions, flipped):
    var bad = 0
    for y in range(dimensions.y):
        for x in range(dimensions.x):
            var source_x = origin.x + (int(dimensions.x) - 1 - x if flipped else x)
            var expected = alpha_at(source_x, origin.y + y)
            var actual = sprite.is_pixel_opaque(Vector2(x + 0.5, y + 0.5))
            if actual != expected:
                bad += 1
                mismatches.append({"at": [x, y], "expected": expected, "actual": actual})
    return bad

func _ready():
    var image = Image.new()
    image.create(8, 4, false, Image.FORMAT_RGBA8)
    image.lock()
    for y in range(4):
        for x in range(8):
            image.set_pixel(x, y, Color(float(x) / 7.0, float(y) / 3.0, 0.5, 1.0 if alpha_at(x, y) else 0.0))
    image.unlock()
    var texture = ImageTexture.new()
    texture.create_from_image(image, 0)
    var sprite = Sprite.new()
    add_child(sprite)
    sprite.centered = false
    sprite.texture = texture
    sprite.region_enabled = true
    sprite.region_rect = Rect2(2, 0, 4, 2)
    check("region_size", sprite.get_rect() == Rect2(0, 0, 4, 2))
    check("region_alpha", inspect_pixels(sprite, Vector2(2, 0), Vector2(4, 2), false) == 0)
    sprite.hframes = 2
    sprite.frame = 0
    check("frame_size", sprite.get_rect() == Rect2(0, 0, 2, 2))
    check("first_frame_alpha", inspect_pixels(sprite, Vector2(2, 0), Vector2(2, 2), false) == 0)
    sprite.frame = 1
    check("second_frame_alpha", inspect_pixels(sprite, Vector2(4, 0), Vector2(2, 2), false) == 0)
    sprite.flip_h = true
    check("flipped_frame_alpha", inspect_pixels(sprite, Vector2(4, 0), Vector2(2, 2), true) == 0)
    check("outside_rect", not sprite.is_pixel_opaque(Vector2(-0.5, 0.5)) and not sprite.is_pixel_opaque(Vector2(2.5, 0.5)))
    sprite.modulate = Color(0.5, 0.25, 0.75, 0.5)
    sprite.self_modulate = Color(0.25, 1, 0.5, 0.75)
    check("modulate_value", sprite.modulate == Color(0.5, 0.25, 0.75, 0.5))
    check("self_modulate_value", sprite.self_modulate == Color(0.25, 1, 0.5, 0.75))
    # The intentionally wrong atlas origin must disagree with the image oracle.
    var wrong = inspect_pixels(sprite, Vector2(0, 0), Vector2(2, 2), true)
    check("negative_wrong_origin_detected", wrong > 0)
    var failures = []
    for item in checks:
        if not item.passed:
            failures.append(item.name)
    print("HC138_RESULT ", JSON.print({"checks": checks, "failures": failures, "oracle_mismatches_including_negative": mismatches, "engine": Engine.get_version_info()}))
    get_tree().quit(0 if failures.empty() else 1)
