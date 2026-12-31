# Diagnóstico da tentativa interrompida. Não usar como entrada.
extends SceneTree

func _init():
    var names = ["tile", "raio", "fogo", "vento"]
    var scales = ["100", "075", "050"]
    var rows = []
    for asset in names:
        for scale in scales:
            var key = asset + "-" + scale
            var texture = load("res://" + key + ".svg")
            if texture == null:
                printerr("HC_IMPORT_ERROR texture " + key)
                quit(1)
                return
            var image = texture.get_data()
            if image == null or image.empty():
                printerr("HC_IMPORT_ERROR image " + key)
                quit(1)
                return
            image.convert(Image.FORMAT_RGBA8)
            var err = image.save_png("res://out/" + key + ".png")
            if err != OK:
                printerr("HC_IMPORT_ERROR save " + key)
                quit(1)
                return
            rows.append({"key": key, "width": image.get_width(), "height": image.get_height(), "format": image.get_format()})
    print("HC_IMPORT|" + JSON.print({"engine": Engine.get_version_info(), "rows": rows}))
    quit()
