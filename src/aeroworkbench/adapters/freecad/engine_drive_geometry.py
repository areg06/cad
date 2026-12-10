"""Original display stand and external reference-drive mount solids."""

from .engine_print_geometry import cone_x, cylinder_x
from .print_geometry import valid_solid


def cradle(spec, module, fraction):
    import Part

    import FreeCAD as App

    x = (module.start + (module.end - module.start) * fraction) * spec.length_mm
    r = module.inner_radius(x / spec.length_mm) + module.wall_mm

    # Lower90degree saddle with two feet and M4 board mounting holes.
    def radius(at):
        return module.inner_radius(at / spec.length_mm) + module.wall_mm

    clear = cone_x(radius(x - 6) + 0.25, radius(x + 6) + 0.25, 12, x - 6)
    ring = cone_x(radius(x - 5) + 4, radius(x + 5) + 4, 10, x - 5, 90).cut(clear)
    ring.rotate(App.Vector(), App.Vector(1, 0, 0), 225)
    for sign in (-1, 1):
        y = sign * (r * 0.55)
        top = -r * 0.70
        post = Part.makeBox(10, 8, top + 141, App.Vector(x - 5, y - 4, -141))
        post = post.cut(clear)
        foot = Part.makeBox(26, 20, 4, App.Vector(x - 13, y - 10, -145))
        for dx in (-8, 8):
            hole = Part.makeCylinder(
                2.2, 6, App.Vector(x + dx, y, -146), App.Vector(0, 0, 1)
            )
            foot = foot.cut(hole)
        ring = ring.fuse(post).fuse(foot)
    return valid_solid(ring.removeSplitter())


def motor_clamp(spec, *, upper=False):
    import Part

    import FreeCAD as App

    x = spec.length_mm + 35
    y, z = -60.0, -80.0
    outer = cylinder_x(17, 12, x)
    outer.translate(App.Vector(0, y, z))
    bore = cylinder_x(12.75, 14, x - 1)
    bore.translate(App.Vector(0, y, z))
    clamp = outer.cut(bore)
    cutting = Part.makeBox(
        14, 40, 25, App.Vector(x - 1, y - 20, z - 25 if upper else z - 0.1)
    )
    if upper:
        cutting.translate(App.Vector(0, 0, 0.1))
    clamp = clamp.cut(cutting)
    for sign in (-1, 1):
        ear = Part.makeBox(
            12, 10, 3, App.Vector(x, y + sign * 18 - 5, z + 0.1 if upper else z - 3.1)
        )
        hole = Part.makeCylinder(
            1.7,
            5,
            App.Vector(x + 6, y + sign * 19, z - 4 if not upper else z - 1),
            App.Vector(0, 0, 1),
        )
        clamp = clamp.fuse(ear.cut(hole))
    if not upper:
        post = Part.makeBox(12, 8, 47, App.Vector(x, y - 4, -141))
        base = Part.makeBox(28, 52, 4, App.Vector(x - 8, y - 26, -145))
        for dx in (-4, 16):
            for dy in (-20, 20):
                base = base.cut(
                    Part.makeCylinder(
                        2.2, 6, App.Vector(x + dx, y + dy, -146), App.Vector(0, 0, 1)
                    )
                )
        clamp = clamp.fuse(post).fuse(base)
    return valid_solid(clamp.removeSplitter())
