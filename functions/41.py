def handler(signal_count, force_off, last_signal):
    if signal_count > 0 and not force_off:
        return True, (127, 0, 255)
    return False, (0, 0, 0)


def get_outputs():
    return []


def get_inputs():
    return []
