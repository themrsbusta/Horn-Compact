extends SceneTree

func _init():
    var image = Image.new()
    var samples = []
    var start = 0
    var err = OK
    for _i in range(5):
        image = Image.new()
        start = OS.get_ticks_usec()
        err = image.load("res://input.svg")
        samples.append(OS.get_ticks_usec() - start)
        if err != OK or image.is_empty():
            print("HC277_RESULT " + JSON.print({"error": err, "empty": true}))
            quit(1)
            return
    start = OS.get_ticks_usec()
    image.convert(Image.FORMAT_RGBA8)
    var conversion = OS.get_ticks_usec() - start
    var f = File.new()
    err = f.open("res://render.rgba", File.WRITE)
    if err != OK:
        print("HC277_RESULT " + JSON.print({"error": err}))
        quit(1)
        return
    f.store_buffer(image.get_data())
    f.close()
    print("HC277_RESULT " + JSON.print({"error": 0, "width": image.get_width(),
          "height": image.get_height(), "load_samples_us": samples, "convert_us": conversion}))
    quit()
