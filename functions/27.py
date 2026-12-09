def customize():
    return {
        "color": {
            "label": "Signal Color",
            "type": "color",
            "default": (127, 0, 255)
        }
    }


def handler(signal_count, force_off, last_signal, properties):
    if signal_count > 0 and not force_off:
        return True, properties.get("color", (127, 0, 255))
    return False, (0, 0, 0)


def get_outputs():
    return [(0,-1)]


def get_inputs():
    return []
