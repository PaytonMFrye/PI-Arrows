def handler(signal_count, force_off, last_signal):
    if force_off:
        return False, (0, 0, 0)

    if signal_count >= 2:
        return True, (255, 255, 0)

    elif signal_count == 1:
        return False, (0, 0, 0)

    else:
        return last_signal if last_signal else (0, 0, 0)


def get_outputs():
    return [(0, -1)]


def get_inputs():
    return []