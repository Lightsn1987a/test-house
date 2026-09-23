from PIL import Image, ImageDraw
import sys, os
sys.path.insert(0, "scripts")
import importlib.util
spec = importlib.util.spec_from_file_location("pp", "scripts/proportions.py")
pp = importlib.util.module_from_spec(spec); spec.loader.exec_module(pp)

for label, rid, ref, region in pp.VIEWS:
    p = os.path.join(pp.ROOT, ref)
    rb = pp.ref_building_box(p, region)
    im = Image.open(p).convert("RGB")
    d = ImageDraw.Draw(im)
    W, H = im.size
    d.rectangle([int(W*region[0]), int(H*region[1]), int(W*region[2]), int(H*region[3])],
                outline=(0,255,0), width=4)
    if rb:
        d.rectangle(rb, outline=(255,0,0), width=6)
    im.thumbnail((900,900))
    im.save("/tmp/small/box_%s.jpg" % label, quality=85)
    print(label, rb)

