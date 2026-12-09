def handler(signal_count, force_off, last_signal):
    if not force_off:
        return True, (0, 127, 255), [("advance", 0, -1)]
    return False, (0, 0, 0)


def get_outputs():
    return []


def get_inputs():
    return []
