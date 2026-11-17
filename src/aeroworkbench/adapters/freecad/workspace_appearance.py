"""Per-view appearance using APIs verified at installed FreeCAD e140bd89c."""


def background_preferences():
    import FreeCAD as App

    p = App.ParamGet("User parameter:BaseApp/Preferences/View")
    return {
        "gradient": p.GetBool("Gradient", True),
        "radial": p.GetBool("RadialGradient", False),
        "middle": p.GetBool("UseBackgroundColorMid", False),
        "colors": tuple(
            p.GetUnsigned(k, d)
            for k, d in (
                ("BackgroundColor", 3940932863),
                ("BackgroundColor2", 859006463),
                ("BackgroundColor3", 2880160255),
                ("BackgroundColor4", 1869583359),
            )
        ),
    }


def _rgb(packed):
    return tuple(((packed >> shift) & 255) / 255 for shift in (24, 16, 8))


def light_view(view):
    if view is not None and hasattr(view, "getViewer"):
        viewer = view.getViewer()
        viewer.setGradientBackground("NONE")
        viewer.setBackgroundColor(0.953, 0.965, 0.980)


def restore_view(view, settings):
    if view is None or not hasattr(view, "getViewer"):
        return
    viewer = view.getViewer()
    simple, top, bottom, middle = map(_rgb, settings["colors"])
    viewer.setBackgroundColor(*simple)
    colors = (top, bottom, middle) if settings["middle"] else (top, bottom)
    viewer.setGradientBackgroundColor(*colors)
    viewer.setGradientBackground(
        "LINEAR" if settings["gradient"] else "RADIAL" if settings["radial"] else "NONE"
    )
