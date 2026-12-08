def handler(signal_count,force_off,last_signal):
    if signal_count % 2 == 1 and not force_off:
        return (True, (255,255,0))
    else:
        return (False, (0,0,0))
def get_outputs():
    return [(0,-1)]
def get_inputs():
    return []