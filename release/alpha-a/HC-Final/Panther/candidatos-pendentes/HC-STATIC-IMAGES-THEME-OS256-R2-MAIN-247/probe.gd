extends SceneTree

func _init():
    for name in ["color", "badge", "floor"]:
        var image = Image.new()
        var err = image.load("res://" + name + ".svg")
        var row = {"name": name, "error": err}
        if err == OK and not image.is_empty():
            image.convert(Image.FORMAT_RGBA8)
            row["width"] = image.get_width()
            row["height"] = image.get_height()
            var file = File.new()
            file.open("res://" + name + ".rgba", File.WRITE)
            file.store_buffer(image.get_data())
            file.close()
            image.fix_alpha_edges()
            file.open("res://" + name + ".fixed.rgba", File.WRITE)
            file.store_buffer(image.get_data())
            file.close()
        print("HC_SVG_RESULT " + JSON.print(row))
    quit()
