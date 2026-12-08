def handler(signal_count,force_off,last_signal):
    if not force_off and (last_signal == (True,(255,0,0)) or last_signal == (False,(0,127,255))):
        return (False, (0,127,255))
    if not force_off:
        return (True, (255,0,0))
    return (False, (0,0,0))
def get_outputs():
    return [(0,-1),(0,1),(1,0),(-1,0)]
def get_inputs():
    return []