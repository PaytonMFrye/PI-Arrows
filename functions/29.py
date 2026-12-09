def handler(signal_count, force_off, last_signal):
    if signal_count > 0 and not force_off:
        return True, (0,127,255), [("place", 0, -1, 30)]
    return False, (0, 0, 0)


def get_outputs():
    return [(0,-1)]


def get_inputs():
    return []
