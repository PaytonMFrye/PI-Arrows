import pygame


def customize():
    return {
        "key": {
            "label": "Key",
            "type": "str",
            "default": "h"
        }
    }


def handler(signal_count, force_off, last_signal, properties):
    key_name = str(properties.get("key", "h")).strip().lower()

    try:
        key_code = pygame.key.key_code(key_name)
        keys = pygame.key.get_pressed()
        is_pressed = 0 <= key_code < len(keys) and keys[key_code]
    except (ValueError, TypeError):
        is_pressed = False

    if is_pressed:
        return True, (255, 127, 0)
    return False, (0, 0, 0)


def get_outputs():
    return [(0, -1)]


def get_inputs():
    return []
