def handler(signal_count,force_off,last_signal):
    if signal_count > 0 or force_off:
        return (False, (0,0,0))
    else:
        return (True, (255,255,0))
def get_outputs():
    return [(0,-1),(1,-1)]
def get_inputs():
    return []