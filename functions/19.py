import random

def handler(signal_count,force_off,last_signal):
    if signal_count > 0 and not force_off and random.random() > 0.5:
        return (True, (255,127,0))
    else:
        return (False, (0,0,0))
def get_outputs():
    return [(0,-1)]
def get_inputs():
    return []