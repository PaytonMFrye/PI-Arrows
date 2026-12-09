
import pygame
import sys
import math
import os
import json
import importlib.util
import traceback

pygame.init()

# ==============================
# CONFIGURATION
# ==============================

WIDTH, HEIGHT = 1100, 700
FPS = 60

TICK_SPEEDS = [3, 12, 30, 60, 300, None]
TICK_SPEED_INDEX = 0
simulation_paused = False

BLOCKER_ARROW_IDS = {2}
DEFAULT_ARROW_COLOR = (0, 0, 0)

TILE_SIZE = 40
PALETTE_WIDTH = 310

BG = (0, 0, 0)
GRID = (38, 38, 38)
PANEL = (25, 25, 25)
PANEL_DARK = (17, 17, 17)
WHITE = (230, 230, 230)
BLUE = (55, 110, 210)

screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.RESIZABLE)
pygame.display.set_caption("Logic Arrows Editor")

clock = pygame.time.Clock()
font = pygame.font.SysFont("Arial", 16)
small_font = pygame.font.SysFont("Arial", 12)

# ==============================
# SPRITESHEET
# ==============================

SPRITE_SIZE = 256
SPRITE_COUNT = 43

DISABLED_ARROWS = {}

SCRIPT_DIRECTORY = os.path.dirname(os.path.abspath(__file__))
sheet = pygame.image.load(os.path.join(SCRIPT_DIRECTORY, "arrows.png")).convert_alpha()

SHEET_COLUMNS = sheet.get_width() // SPRITE_SIZE

if SHEET_COLUMNS == 0:
    raise ValueError("Invalid arrows.png spritesheet width")

sprites = []

for i in range(SPRITE_COUNT):
    x = (i % SHEET_COLUMNS) * SPRITE_SIZE
    y = (i // SHEET_COLUMNS) * SPRITE_SIZE

    if y + SPRITE_SIZE > sheet.get_height():
        raise ValueError(f"Sprite {i} is outside arrows.png")

    sprites.append(
        sheet.subsurface(
            (x, y, SPRITE_SIZE, SPRITE_SIZE)
        ).copy()
    )

# ==============================
# CUSTOM ARROW FUNCTIONS
# ==============================

FUNCTIONS_FOLDER = os.path.join(SCRIPT_DIRECTORY, "functions")


class ArrowFunctions:
    def __init__(
        self,
        arrow_id,
        handler,
        get_outputs,
        get_inputs,
        customize=None
    ):
        self.arrow_id = arrow_id
        self.handler = handler
        self.get_outputs = get_outputs
        self.get_inputs = get_inputs
        self.customize = customize


def _empty_outputs():
    return []


def _empty_inputs():
    return []


def _default_handler(signal_count, force_off, last_signal):
    return False, DEFAULT_ARROW_COLOR


def load_arrow_functions():
    os.makedirs(FUNCTIONS_FOLDER, exist_ok=True)
    loaded = {}

    for arrow_id in range(SPRITE_COUNT):
        file_path = os.path.join(
            FUNCTIONS_FOLDER,
            f"{arrow_id}.py"
        )

        if not os.path.isfile(file_path):
            loaded[arrow_id] = ArrowFunctions(
                arrow_id,
                _default_handler,
                _empty_outputs,
                _empty_inputs
            )
            continue

        try:
            spec = importlib.util.spec_from_file_location(
                f"logic_arrow_{arrow_id}",
                file_path
            )

            if spec is None or spec.loader is None:
                raise ImportError("Could not create module loader")

            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)

            handler = getattr(module, "handler")
            get_outputs = getattr(module, "get_outputs")
            get_inputs = getattr(module, "get_inputs")

            customize = getattr(module, "customize", None)

            if not all(
                callable(fn)
                for fn in (handler, get_outputs, get_inputs)
            ):
                raise TypeError(
                    "handler, get_outputs, and get_inputs "
                    "must all be functions"
                )

            if customize is not None and not callable(customize):
                raise TypeError("customize must be a function")

            loaded[arrow_id] = ArrowFunctions(
                arrow_id,
                handler,
                get_outputs,
                get_inputs,
                customize
            )

            print(f"Loaded arrow {arrow_id}: {file_path}")

        except Exception as error:
            print(
                f"Error loading arrow {arrow_id} "
                f"from {file_path}: {error}"
            )
            traceback.print_exc()

            loaded[arrow_id] = ArrowFunctions(
                arrow_id,
                _default_handler,
                _empty_outputs,
                _empty_inputs
            )

    return loaded


arrow_functions = load_arrow_functions()

# ==============================
# ROTATION
# ==============================

def rotate_offset(offset, angle, is_flipped):
    x, y = offset

    if is_flipped:
        x = -x

    angle %= 360

    if angle == 90:
        x, y = -y, x
    elif angle == 180:
        x, y = -x, -y
    elif angle == 270:
        x, y = y, -x

    return x, y


def get_tile_function_offsets(tile, function_name):
    sprite_id, angle, is_flipped = tile
    arrow = arrow_functions[sprite_id]

    if function_name == "getOutputs":
        offsets = arrow.get_outputs()
    else:
        offsets = arrow.get_inputs()

    return [
        rotate_offset(offset, angle, is_flipped)
        for offset in validate_offsets(
            offsets,
            function_name,
            sprite_id
        )
    ]


# ==============================
# VALIDATION
# ==============================

def validate_offsets(offsets, function_name, arrow_id):
    if not isinstance(offsets, (list, tuple)):
        raise TypeError(
            f"Arrow {arrow_id}: {function_name}() "
            "must return a list or tuple"
        )

    result = []

    for offset in offsets:
        if (
            not isinstance(offset, (list, tuple))
            or len(offset) != 2
            or not all(
                isinstance(value, (int, float))
                for value in offset
            )
        ):
            raise TypeError(
                f"Arrow {arrow_id}: invalid coordinate "
                f"{offset!r} from {function_name}()"
            )

        result.append((
            int(offset[0]),
            int(offset[1])
        ))

    return result


def normalize_handler_result(result, arrow_id):
    if (
        not isinstance(result, (list, tuple))
        or len(result) not in (2, 3)
    ):
        raise TypeError(
            f"Arrow {arrow_id}: handler() must return "
            "(state, color) or (state, color, actions)"
        )

    is_on, color = result[:2]
    actions = result[2] if len(result) == 3 else []

    if not isinstance(is_on, bool):
        raise TypeError(
            f"Arrow {arrow_id}: handler state must be True or False"
        )

    if (
        not isinstance(color, (list, tuple))
        or len(color) != 3
        or not all(
            isinstance(channel, (int, float))
            for channel in color
        )
    ):
        raise TypeError(
            f"Arrow {arrow_id}: color must be an (R, G, B) tuple"
        )

    if not isinstance(actions, (list, tuple)):
        raise TypeError(
            f"Arrow {arrow_id}: actions must be a list or tuple"
        )

    validated_actions = []

    for action in actions:
        if not isinstance(action, (list, tuple)) or not action:
            raise TypeError(
                f"Arrow {arrow_id}: invalid action {action!r}"
            )

        action_type = action[0]

        if action_type == "delete":
            if len(action) != 3:
                raise TypeError(
                    "Delete action must be ('delete', dx, dy)"
                )

        elif action_type == "place":
            if len(action) not in (4, 6):
                raise TypeError(
                    "Place action must be "
                    "('place', dx, dy, id) or "
                    "('place', dx, dy, id, rotation, flipped)"
                )

            sprite_id = action[3]

            if (
                not isinstance(sprite_id, int)
                or not 0 <= sprite_id < SPRITE_COUNT
            ):
                raise ValueError(
                    f"Invalid sprite ID: {sprite_id}"
                )

            if len(action) == 6:
                if (
                    not isinstance(action[4], int)
                    or action[4] % 90 != 0
                ):
                    raise ValueError(
                        "Rotation must be a multiple of 90"
                    )

                if not isinstance(action[5], bool):
                    raise TypeError(
                        "Flipped must be True or False"
                    )

        elif action_type == "rotate":
            if len(action) != 4:
                raise TypeError(
                    "Rotate action must be "
                    "('rotate', dx, dy, degrees)"
                )

            if (
                not isinstance(action[3], (int, float))
                or action[3] % 90 != 0
            ):
                raise ValueError(
                    "Rotation must be a multiple of 90"
                )

        elif action_type == "flip":
            if len(action) != 3:
                raise TypeError(
                    "Flip action must be ('flip', dx, dy)"
                )

        elif action_type == "advance":
            if len(action) != 3:
                raise TypeError(
                    "Advance action must be ('advance', dx, dy)"
                )
        else:
            raise ValueError(
                f"Arrow {arrow_id}: unknown action {action_type!r}"
            )

        if not all(
            isinstance(value, (int, float))
            for value in action[1:3]
        ):
            raise TypeError(
                f"Arrow {arrow_id}: invalid action coordinates"
            )

        dx = int(action[1])
        dy = int(action[2])

        if action_type == "delete":
            validated_actions.append(
                ("delete", dx, dy)
            )

        elif action_type == "place":
            if len(action) == 4:
                validated_actions.append(
                    ("place", dx, dy, action[3])
                )
            else:
                validated_actions.append(
                    (
                        "place",
                        dx,
                        dy,
                        action[3],
                        action[4] % 360,
                        action[5]
                    )
                )

        elif action_type == "rotate":
            validated_actions.append(
                ("rotate", dx, dy, int(action[3]))
            )

        elif action_type == "flip":
            validated_actions.append(
                ("flip", dx, dy)
            )
        elif action_type == "advance":
            validated_actions.append(
                ("advance", dx, dy)
            )

    color = tuple(
        max(0, min(255, int(channel)))
        for channel in color
    )

    return is_on, color, validated_actions


# ==============================
# CUSTOM ARROW ROWS
# ==============================

ARROW_ROWS = [
    [0, 1, 2, 3, 4],
    [5, 6, 7, 8],
    [9, 10, 11, 12, 13],
    [14, 15, 16, 17, 18],
    [19, 20, 23, 24],
    [26, 27],
    [33, 41, 42, 29]
]

if not ARROW_ROWS:
    raise ValueError("You must define at least one arrow row.")

if len(ARROW_ROWS) > 12:
    raise ValueError(
        "Only 12 rows can be selected using F1-F12."
    )

for row_index, row in enumerate(ARROW_ROWS):
    if not row:
        raise ValueError(f"Row {row_index + 1} is empty.")

    if len(row) > 5:
        raise ValueError(
            f"Row {row_index + 1} has more than 5 arrows."
        )

    for arrow_id in row:
        if not isinstance(arrow_id, int):
            raise ValueError(f"Invalid arrow ID: {arrow_id}")

        if arrow_id < 0 or arrow_id >= SPRITE_COUNT:
            raise ValueError(f"Invalid arrow ID: {arrow_id}")

        if arrow_id in DISABLED_ARROWS:
            raise ValueError(f"Arrow ID {arrow_id} is disabled.")

# ==============================
# ARROW SELECTION
# ==============================

selected_row = 0
selected_slot = 0
selected_sprite = ARROW_ROWS[0][0]

# ==============================
# EDITOR DATA
# ==============================

tiles = {}
selected_tiles = set()
clipboard = {}
clipboard_properties = {}

rotation = 0
flipped = False

arrow_states = {}
arrow42_last_signal_time = {}
arrow42_signal_active = {}
arrow42_last_interval = {}
arrow41_signal_counts = {}
pending_arrow_clicks = set()
pending_action_signals = {}
simulation_timer = 0.0

# ==============================
# CUSTOMIZATION DATA
# ==============================

tile_properties = {}

customize_target = None
customize_schema = {}
customize_values = {}

customize_active_field = None
customize_replace_value = False
customize_fields = []
customize_buttons = {}

customize_popup = pygame.Rect(0, 0, 460, 200)

PROJECT_SAVE_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "project.json"
)


def save_project_data():
    project_data = {
        "tiles": [
            [x, y, sprite_id, angle, is_flipped]
            for (x, y), (sprite_id, angle, is_flipped) in sorted(tiles.items())
        ],
        "tile_properties": [
            [x, y, properties]
            for (x, y), properties in sorted(tile_properties.items())
            if (x, y) in tiles
        ]
    }

    temp_path = PROJECT_SAVE_PATH + ".tmp"
    with open(temp_path, "w", encoding="utf-8") as save_file:
        json.dump(project_data, save_file, indent=2)
    os.replace(temp_path, PROJECT_SAVE_PATH)


def load_project_data():
    global arrow_states

    if not os.path.isfile(PROJECT_SAVE_PATH):
        return

    try:
        with open(PROJECT_SAVE_PATH, "r", encoding="utf-8") as save_file:
            project_data = json.load(save_file)

        for x, y, sprite_id, angle, is_flipped in project_data.get("tiles", []):
            if 0 <= int(sprite_id) < SPRITE_COUNT:
                pos = (int(x), int(y))
                tiles[pos] = (int(sprite_id), int(angle) % 360, bool(is_flipped))

        for x, y, properties in project_data.get("tile_properties", []):
            pos = (int(x), int(y))
            if pos in tiles and isinstance(properties, dict):
                tile_properties[pos] = properties

        arrow_states = {
            pos: (False, DEFAULT_ARROW_COLOR)
            for pos in tiles
        }

    except (OSError, ValueError, TypeError) as error:
        print(f"Could not load project data from {PROJECT_SAVE_PATH}: {error}")


load_project_data()
# ==============================
# CAMERA
# ==============================

camera_x = 0.0
camera_y = 0.0
zoom = 1.0

MIN_ZOOM = 0.25
MAX_ZOOM = 3.0

MOVE_SPEED = 500

# ==============================
# INPUT
# ==============================

placing = False
deleting = False
selecting = False
panning = False

selection_start = None
selection_end = None

# ==============================
# PALETTE
# ==============================

PALETTE_COLUMNS = 5
PALETTE_CELL = 58
PALETTE_PADDING = 10

palette_scroll = 0

# ==============================
# COORDINATES
# ==============================

def get_grid_position(pos):
    mx, my = pos

    world_x = (
        (mx - PALETTE_WIDTH) / zoom + camera_x
    ) / TILE_SIZE

    world_y = (
        my / zoom + camera_y
    ) / TILE_SIZE

    return math.floor(world_x), math.floor(world_y)


def world_to_screen(x, y):
    return (
        round(
            PALETTE_WIDTH + (x - camera_x) * zoom
        ),
        round(
            (y - camera_y) * zoom
        )
    )


# ==============================
# CUSTOMIZATION FUNCTIONS
# ==============================

def get_default_properties(sprite_id):
    arrow = arrow_functions[sprite_id]

    if arrow.customize is None:
        return {}

    schema = arrow.customize()

    if not isinstance(schema, dict):
        raise TypeError(
            f"Arrow {sprite_id}: customize() must return a dictionary"
        )

    properties = {}

    for name, definition in schema.items():
        if not isinstance(definition, dict):
            raise TypeError(
                f"Arrow {sprite_id}: invalid property {name}"
            )

        if "default" not in definition:
            raise ValueError(
                f"Arrow {sprite_id}: property {name} has no default"
            )

        properties[name] = definition["default"]

    return properties


def open_customize(pos):
    global customize_target
    global customize_schema
    global customize_values
    global customize_active_field
    global customize_popup
    global customize_fields
    global customize_buttons

    if pos not in tiles:
        return

    sprite_id = tiles[pos][0]
    arrow = arrow_functions[sprite_id]

    if arrow.customize is None:
        return

    try:
        schema = arrow.customize()

        if not isinstance(schema, dict):
            raise TypeError("customize() must return a dictionary")

        defaults = get_default_properties(sprite_id)

        existing = tile_properties.get(pos, {})

        customize_target = pos
        customize_schema = schema

        customize_values = defaults.copy()
        customize_values.update(existing)

        customize_active_field = None
        customize_fields = []
        customize_buttons = {}

        popup_height = max(
            125,
            105 + len(schema) * 48
        )

        customize_popup = pygame.Rect(
            WIDTH // 2 - 230,
            HEIGHT // 2 - popup_height // 2,
            460,
            popup_height
        )

    except Exception as error:
        print(f"Customization error: {error}")
        traceback.print_exc()


def parse_customize_value(name, value, definition):
    property_type = definition.get("type", "str")

    if property_type == "bool":
        return bool(value)

    if property_type == "int":
        result = int(value)

        if "min" in definition:
            result = max(definition["min"], result)

        if "max" in definition:
            result = min(definition["max"], result)

        return result

    if property_type == "float":
        result = float(value)

        if "min" in definition:
            result = max(definition["min"], result)

        if "max" in definition:
            result = min(definition["max"], result)

        return result

    if property_type == "color":
        if isinstance(value, (tuple, list)):
            result = tuple(int(v) for v in value)
        else:
            result = tuple(
                int(channel.strip())
                for channel in value.split(",")
            )

        if len(result) != 3:
            raise ValueError(
                "Color must contain exactly three channels"
            )

        return tuple(
            max(0, min(255, channel))
            for channel in result
        )

    return str(value)


def commit_active_customize_field():
    global customize_active_field

    if customize_active_field is None:
        return True

    name = customize_active_field
    definition = customize_schema[name]

    try:
        customize_values[name] = parse_customize_value(
            name,
            customize_values[name],
            definition
        )

        customize_active_field = None
        return True

    except (ValueError, TypeError):
        return False


def close_customize(save=False):
    global customize_target
    global customize_active_field

    if customize_target is not None and save:
        if not commit_active_customize_field():
            return

        tile_properties[customize_target] = (
            customize_values.copy()
        )
        save_project_data()

    customize_target = None
    customize_active_field = None


def handle_customize_click(pos):
    global customize_active_field
    global customize_replace_value

    if customize_target is None:
        return False

    if customize_buttons.get("save") and customize_buttons["save"].collidepoint(pos):
        close_customize(True)
        return True

    if customize_buttons.get("cancel") and customize_buttons["cancel"].collidepoint(pos):
        close_customize(False)
        return True

    for name, rect in customize_fields:
        if rect.collidepoint(pos):
            if customize_active_field is not None:
                if not commit_active_customize_field():
                    return True

            definition = customize_schema[name]
            property_type = definition.get("type", "str")

            if property_type == "bool":
                customize_values[name] = not customize_values[name]
                customize_active_field = None
                customize_replace_value = False
            else:
                customize_active_field = name
                customize_replace_value = True

            return True

    # Clicking outside the popup does not place or delete arrows.
    return True

def handle_customize_key(event):
    global customize_active_field
    global customize_replace_value

    if customize_target is None:
        return False

    if event.key == pygame.K_ESCAPE:
        close_customize(False)
        return True

    if event.key == pygame.K_RETURN:
        if customize_active_field is not None:
            commit_active_customize_field()
        else:
            close_customize(True)

        return True

    if customize_active_field is None:
        return True

    name = customize_active_field
    definition = customize_schema[name]
    property_type = definition.get("type", "str")

    current_value = customize_values[name]

    if property_type == "color":
        if isinstance(current_value, (tuple, list)):
            current = ", ".join(map(str, current_value))
        else:
            current = str(current_value)
    else:
        current = str(current_value)

    if customize_replace_value:
        current = ""
        customize_replace_value = False

    if event.mod & pygame.KMOD_CTRL and event.key == pygame.K_a:
        current = ""
    elif event.key == pygame.K_BACKSPACE:
        current = current[:-1]
    elif event.unicode and event.unicode.isprintable():
        current += event.unicode

    customize_values[name] = current

    return True

def draw_customize_popup():
    global customize_buttons
    if customize_target is None:
        return

    overlay = pygame.Surface(
        (WIDTH, HEIGHT),
        pygame.SRCALPHA
    )

    overlay.fill((0, 0, 0, 160))
    screen.blit(overlay, (0, 0))

    pygame.draw.rect(
        screen,
        PANEL,
        customize_popup,
        border_radius=10
    )

    pygame.draw.rect(
        screen,
        (80, 80, 80),
        customize_popup,
        2,
        border_radius=10
    )

    sprite_id = tiles[customize_target][0]

    title = font.render(
        f"Customize Arrow {sprite_id}",
        True,
        WHITE
    )

    screen.blit(
        title,
        (customize_popup.x + 18, customize_popup.y + 15)
    )

    customize_fields.clear()

    y = customize_popup.y + 55

    for name, definition in customize_schema.items():
        label = definition.get("label", name)
        property_type = definition.get("type", "str")

        screen.blit(
            small_font.render(label, True, WHITE),
            (customize_popup.x + 18, y + 10)
        )

        field_rect = pygame.Rect(
            customize_popup.x + 210,
            y,
            225,
            34
        )

        value = customize_values.get(name)

        if property_type == "bool":
            text = "ON" if value else "OFF"

        elif property_type == "color":
            if isinstance(value, (tuple, list)):
                text = ", ".join(map(str, value))
            else:
                text = str(value)

        else:
            text = str(value)

        pygame.draw.rect(
            screen,
            PANEL_DARK,
            field_rect,
            border_radius=5
        )

        border_color = (
            BLUE
            if customize_active_field == name
            else (75, 75, 75)
        )

        pygame.draw.rect(
            screen,
            border_color,
            field_rect,
            2,
            border_radius=5
        )

        rendered = small_font.render(
            text,
            True,
            WHITE
        )

        screen.blit(
            rendered,
            (field_rect.x + 8, field_rect.y + 9)
        )

        customize_fields.append(
            (name, field_rect)
        )

        y += 48

    button_y = customize_popup.bottom - 42

    save_rect = pygame.Rect(
        customize_popup.right - 205,
        button_y,
        90,
        30
    )

    cancel_rect = pygame.Rect(
        customize_popup.right - 105,
        button_y,
        90,
        30
    )

    pygame.draw.rect(
        screen,
        (45, 130, 75),
        save_rect,
        border_radius=5
    )

    pygame.draw.rect(
        screen,
        (130, 55, 55),
        cancel_rect,
        border_radius=5
    )

    screen.blit(
        small_font.render("Save", True, WHITE),
        (save_rect.x + 29, save_rect.y + 8)
    )

    screen.blit(
        small_font.render("Cancel", True, WHITE),
        (cancel_rect.x + 23, cancel_rect.y + 8)
    )

    customize_buttons = {
        "save": save_rect,
        "cancel": cancel_rect
    }


# ==============================
# DRAW GRID
# ==============================

def draw_grid():
    left = math.floor(camera_x / TILE_SIZE) - 1

    right = math.ceil(
        (camera_x + (WIDTH - PALETTE_WIDTH) / zoom)
        / TILE_SIZE
    ) + 1

    top = math.floor(camera_y / TILE_SIZE) - 1

    bottom = math.ceil(
        (camera_y + HEIGHT / zoom) / TILE_SIZE
    ) + 1

    for gx in range(left, right + 1):
        x, _ = world_to_screen(gx * TILE_SIZE, 0)

        pygame.draw.line(
            screen,
            GRID,
            (x, 0),
            (x, HEIGHT)
        )

    for gy in range(top, bottom + 1):
        _, y = world_to_screen(0, gy * TILE_SIZE)

        pygame.draw.line(
            screen,
            GRID,
            (PALETTE_WIDTH, y),
            (WIDTH, y)
        )


# ==============================
# DRAW TILES
# ==============================

def draw_tiles():
    left = math.floor(camera_x / TILE_SIZE) - 1
    top = math.floor(camera_y / TILE_SIZE) - 1

    right = math.ceil(
        (camera_x + (WIDTH - PALETTE_WIDTH) / zoom)
        / TILE_SIZE
    ) + 1

    bottom = math.ceil(
        (camera_y + HEIGHT / zoom) / TILE_SIZE
    ) + 1

    for (tx, ty), (sprite_id, angle, is_flipped) in tiles.items():
        if not (
            left <= tx <= right
            and top <= ty <= bottom
        ):
            continue

        x, y = world_to_screen(
            tx * TILE_SIZE,
            ty * TILE_SIZE
        )

        next_x, next_y = world_to_screen(
            (tx + 1) * TILE_SIZE,
            (ty + 1) * TILE_SIZE
        )

        width = max(1, next_x - x)
        height = max(1, next_y - y)

        state, color = arrow_states.get(
            (tx, ty),
            (False, DEFAULT_ARROW_COLOR)
        )

        if color != (0, 0, 0):
            pygame.draw.rect(
                screen,
                color,
                (x, y, width, height)
            )

        image = pygame.transform.scale(
            sprites[sprite_id],
            (width, height)
        )

        if is_flipped:
            image = pygame.transform.flip(
                image,
                True,
                False
            )

        if angle:
            image = pygame.transform.rotate(
                image,
                -angle
            )

        screen.blit(image, (x, y))

        if sprite_id == 33:
            properties = get_default_properties(33)
            properties.update(tile_properties.get((tx, ty), {}))
            display_text = str(properties.get("text", "Text"))
            text_surface = small_font.render(display_text, True, WHITE)
            text_rect = text_surface.get_rect(
                midbottom=(x + width // 2, y - 2)
            )
            pygame.draw.rect(
                screen,
                PANEL_DARK,
                text_rect.inflate(6, 4),
                border_radius=3
            )
            screen.blit(text_surface, text_rect)

        elif sprite_id == 42:
            interval = arrow42_last_interval.get((tx, ty))
            interval_text = "..." if interval is None else f"{interval:.2f}s"
            interval_surface = small_font.render(interval_text, True, WHITE)
            interval_rect = interval_surface.get_rect(
                midbottom=(x + width // 2, y - 2)
            )
            pygame.draw.rect(
                screen,
                PANEL_DARK,
                interval_rect.inflate(6, 4),
                border_radius=3
            )
            screen.blit(interval_surface, interval_rect)

        elif sprite_id == 41:
            signal_count_text = str(arrow41_signal_counts.get((tx, ty), 0))
            signal_count_surface = small_font.render(
                signal_count_text,
                True,
                WHITE
            )
            signal_count_rect = signal_count_surface.get_rect(
                midbottom=(x + width // 2, y - 2)
            )
            pygame.draw.rect(
                screen,
                PANEL_DARK,
                signal_count_rect.inflate(6, 4),
                border_radius=3
            )
            screen.blit(signal_count_surface, signal_count_rect)

        if (tx, ty) in selected_tiles:
            pygame.draw.rect(
                screen,
                BLUE,
                (x, y, width, height),
                max(1, round(2 * zoom))
            )

        # Small customization indicator.
        if arrow_functions[sprite_id].customize is not None:
            indicator_x = x + width - max(7, round(10 * zoom))
            indicator_y = y + max(7, round(10 * zoom))

            pygame.draw.circle(
                screen,
                (255, 190, 65),
                (indicator_x, indicator_y),
                max(2, round(3 * zoom))
            )


# ==============================
# ARROW PREVIEW
# ==============================

def draw_preview():
    if selected_sprite is None:
        return

    mouse_pos = pygame.mouse.get_pos()

    if mouse_pos[0] < PALETTE_WIDTH:
        return

    grid_x, grid_y = get_grid_position(mouse_pos)

    x, y = world_to_screen(
        grid_x * TILE_SIZE,
        grid_y * TILE_SIZE
    )

    next_x, next_y = world_to_screen(
        (grid_x + 1) * TILE_SIZE,
        (grid_y + 1) * TILE_SIZE
    )

    width = max(1, next_x - x)
    height = max(1, next_y - y)

    preview_color = DEFAULT_ARROW_COLOR

    try:
        sprite_arrow = arrow_functions[selected_sprite]

        if sprite_arrow.customize is not None:
            preview_properties = get_default_properties(selected_sprite)

            preview_result = sprite_arrow.handler(
                0,
                False,
                None,
                preview_properties
            )
        else:
            preview_result = sprite_arrow.handler(
                0,
                False,
                None
            )

        _, preview_color, _ = normalize_handler_result(
            preview_result,
            selected_sprite
        )

    except Exception:
        pass

    if preview_color != (0, 0, 0):
        pygame.draw.rect(
            screen,
            preview_color,
            (x, y, width, height)
        )

    image = pygame.transform.scale(
        sprites[selected_sprite],
        (width, height)
    )

    if flipped:
        image = pygame.transform.flip(
            image,
            True,
            False
        )

    if rotation:
        image = pygame.transform.rotate(
            image,
            -rotation
        )

    image.set_alpha(125)
    screen.blit(image, (x, y))


# ==============================
# SELECTION
# ==============================

def update_selection():
    if selection_start is None or selection_end is None:
        return

    x1, y1 = selection_start
    x2, y2 = selection_end

    min_x, max_x = sorted((x1, x2))
    min_y, max_y = sorted((y1, y2))

    selected_tiles.clear()

    for pos in tiles:
        x, y = pos

        if (
            min_x <= x <= max_x
            and min_y <= y <= max_y
        ):
            selected_tiles.add(pos)


def draw_selection():
    if not selecting:
        return

    if selection_start is None or selection_end is None:
        return

    x1, y1 = selection_start
    x2, y2 = selection_end

    min_x, max_x = sorted((x1, x2))
    min_y, max_y = sorted((y1, y2))

    x, y = world_to_screen(
        min_x * TILE_SIZE,
        min_y * TILE_SIZE
    )

    right, bottom = world_to_screen(
        (max_x + 1) * TILE_SIZE,
        (max_y + 1) * TILE_SIZE
    )

    pygame.draw.rect(
        screen,
        BLUE,
        (x, y, right - x, bottom - y),
        2
    )


# ==============================
# PALETTE
# ==============================

def draw_palette():
    pygame.draw.rect(
        screen,
        PANEL,
        (0, 0, PALETTE_WIDTH, HEIGHT)
    )

    screen.blit(
        font.render("ARROWS", True, WHITE),
        (12, 12)
    )

    screen.blit(
        small_font.render(
            "F1-F12: Rows | 1-5: Arrows",
            True,
            (150, 150, 150)
        ),
        (12, 34)
    )

    pygame.draw.line(
        screen,
        (65, 65, 65),
        (0, 58),
        (PALETTE_WIDTH, 58)
    )

    for row_index, row in enumerate(ARROW_ROWS):
        for col, sprite_id in enumerate(row):
            x = PALETTE_PADDING + col * PALETTE_CELL

            y = (
                68
                + row_index * PALETTE_CELL
                - palette_scroll
            )

            if y < 58 or y + 48 > HEIGHT - 48:
                continue

            rect = pygame.Rect(x, y, 48, 48)

            if (
                selected_sprite is not None
                and row_index == selected_row
                and col == selected_slot
            ):
                pygame.draw.rect(
                    screen,
                    BLUE,
                    rect,
                    border_radius=5
                )
            else:
                pygame.draw.rect(
                    screen,
                    PANEL_DARK,
                    rect,
                    border_radius=5
                )

            image = pygame.transform.smoothscale(
                sprites[sprite_id],
                (40, 40)
            )

            screen.blit(image, (x + 4, y + 4))

            if arrow_functions[sprite_id].customize is not None:
                pygame.draw.circle(
                    screen,
                    (255, 190, 65),
                    (x + 42, y + 7),
                    3
                )

    pygame.draw.rect(
        screen,
        PANEL_DARK,
        (0, HEIGHT - 48, PALETTE_WIDTH, 48)
    )

    speed = TICK_SPEEDS[TICK_SPEED_INDEX]

    speed_text = (
        "Unlimited"
        if speed is None
        else f"{speed} ticks/sec"
    )

    run_text = (
        "PAUSED"
        if simulation_paused
        else "RUNNING"
    )

    screen.blit(
        small_font.render(
            f"Row: F{selected_row + 1} | Slot: {selected_slot + 1}",
            True,
            WHITE
        ),
        (10, HEIGHT - 38)
    )

    screen.blit(
        small_font.render(
            f"{run_text} | {speed_text}  ([ / ])",
            True,
            (230, 190, 90)
            if simulation_paused
            else (150, 210, 150)
        ),
        (10, HEIGHT - 20)
    )


def palette_click(pos):
    global selected_row
    global selected_slot
    global selected_sprite

    mx, my = pos

    if my < 68 or my >= HEIGHT - 48:
        return

    col = (
        mx - PALETTE_PADDING
    ) // PALETTE_CELL

    row = (
        my - 68 + palette_scroll
    ) // PALETTE_CELL

    if (
        0 <= col < PALETTE_COLUMNS
        and 0 <= row < len(ARROW_ROWS)
    ):
        if col < len(ARROW_ROWS[row]):
            selected_row = row
            selected_slot = col
            selected_sprite = ARROW_ROWS[row][col]


# ==============================
# LOGIC SIMULATION
# ==============================

def run_simulation_tick():
    global arrow_states
    tick_time = pygame.time.get_ticks() / 1000.0
    tracked_positions = (
        set(arrow42_last_signal_time)
        | set(arrow42_signal_active)
        | set(arrow42_last_interval)
    )
    for tracked_pos in tracked_positions:
        if tracked_pos not in tiles or tiles[tracked_pos][0] != 42:
            arrow42_last_signal_time.pop(tracked_pos, None)
            arrow42_signal_active.pop(tracked_pos, None)
            arrow42_last_interval.pop(tracked_pos, None)

    clicked_positions = set(pending_arrow_clicks)
    pending_arrow_clicks.clear()

    previous_states = {
        pos: arrow_states.get(
            pos,
            (False, DEFAULT_ARROW_COLOR)
        )
        for pos in tiles
    }

    incoming = {
        pos: {
            "count": 0,
            "force_off": False
        }
        for pos in tiles
    }
    for pos, count in pending_action_signals.items():
        if pos in incoming:
            incoming[pos]["count"] += count
    pending_action_signals.clear()

    actions_queue = []

    # ==============================
    # COLLECT OUTPUTS
    # ==============================

    for source_pos in sorted(tiles):
        source_tile = tiles[source_pos]

        source_on, source_color = previous_states[source_pos]

        if not source_on:
            continue

        source_id = source_tile[0]
        sx, sy = source_pos

        for dx, dy in get_tile_function_offsets(
            source_tile,
            "getOutputs"
        ):
            target_pos = (
                sx + dx,
                sy + dy
            )

            if target_pos not in tiles:
                continue

            target = incoming[target_pos]
            target["count"] += 1

            if source_id in BLOCKER_ARROW_IDS:
                target["force_off"] = True

    # Resolve occupied-cell hits before evaluating arrows so the hit target
    # receives its signal during this simulation tick.
    for source_pos in sorted(tuple(tiles)):
        source_tile = tiles.get(source_pos)
        if source_tile is None or source_tile[0] != 30:
            continue

        source_incoming = incoming.get(source_pos)
        if (
            source_incoming is None
            or source_incoming["count"] <= 0
            or source_incoming["force_off"]
        ):
            continue

        sx, sy = source_pos
        dx, dy = rotate_offset(
            (0, -1),
            source_tile[1],
            source_tile[2]
        )
        target_pos = (sx + dx, sy + dy)

        if target_pos not in tiles:
            continue

        tiles.pop(source_pos, None)
        tile_properties.pop(source_pos, None)

        if tiles[target_pos][0] == 30:
            tiles.pop(target_pos, None)
            tile_properties.pop(target_pos, None)
        else:
            incoming[target_pos]["count"] += 1
    # ==============================
    # EVALUATE ALL ARROWS
    # ==============================

    new_states = {}

    for pos in sorted(tiles):
        tile = tiles[pos]

        sprite_id = tile[0]
        arrow = arrow_functions[sprite_id]

        signal_count = incoming[pos]['count']
        if sprite_id == 23 and pos in clicked_positions:
            signal_count += 1
        force_off = incoming[pos]['force_off']
        last_signal = previous_states[pos]

        try:
            required_inputs = get_tile_function_offsets(
                tile,
                "getInputs"
            )

            inputs_met = True
            tx, ty = pos

            for dx, dy in required_inputs:
                input_pos = (
                    tx + dx,
                    ty + dy
                )

                input_on = previous_states.get(
                    input_pos,
                    (False, DEFAULT_ARROW_COLOR)
                )[0]

                if not input_on:
                    inputs_met = False
                    break

            total_signals = (
                signal_count
                + (
                    1
                    if inputs_met and len(required_inputs) > 0
                    else 0
                )
            )

            if sprite_id == 41:
                arrow41_signal_counts[pos] = (
                    total_signals
                    if not force_off and inputs_met
                    else 0
                )
            if sprite_id == 42:
                has_signal = total_signals > 0 and not force_off and inputs_met
                was_powered = arrow42_signal_active.get(pos, False)

                if has_signal and not was_powered:
                    previous_signal_time = arrow42_last_signal_time.get(pos)
                    if previous_signal_time is not None:
                        arrow42_last_interval[pos] = max(
                            0.0,
                            tick_time - previous_signal_time
                        )
                    arrow42_last_signal_time[pos] = tick_time

                arrow42_signal_active[pos] = has_signal
            if arrow.customize is not None:
                defaults = get_default_properties(sprite_id)

                properties = defaults.copy()
                properties.update(
                    tile_properties.get(pos, {})
                )

                result = arrow.handler(
                    total_signals,
                    force_off,
                    last_signal,
                    properties
                )

            else:
                result = arrow.handler(
                    total_signals,
                    force_off,
                    last_signal
                )

            is_on, color, actions = normalize_handler_result(
                result,
                sprite_id
            )

            if not inputs_met:
                is_on = False

            new_states[pos] = (
                is_on,
                color
            )

            if actions:
                actions_queue.append(
                    (pos, tile, actions)
                )

        except Exception as error:
            print(
                f"Error running arrow {sprite_id} "
                f"at {pos}: {error}"
            )
            traceback.print_exc()

            new_states[pos] = (
                False,
                DEFAULT_ARROW_COLOR
            )

    # ==============================
    # COLLECT ACTIONS
    # ==============================

    pending_deletes = set()
    pending_places = {}
    pending_rotations = {}
    pending_flips = set()
    pending_move_states = {}
    pending_move_properties = {}

    for source_pos, source_tile, actions in actions_queue:
        sx, sy = source_pos
        _, angle, is_flipped = source_tile

        for action in actions:
            action_type = action[0]

            dx, dy = rotate_offset(
                (action[1], action[2]),
                angle,
                is_flipped
            )

            target_pos = (
                sx + dx,
                sy + dy
            )

            if action_type == "delete":
                pending_deletes.add(target_pos)

            elif action_type == "place":
                sprite_id = action[3]

                if len(action) == 6:
                    new_angle = (
                        angle + action[4]
                    ) % 360

                    new_flipped = (
                        is_flipped ^ action[5]
                    )

                else:
                    new_angle = angle
                    new_flipped = is_flipped

                if target_pos not in pending_places:
                    pending_places[target_pos] = (
                        sprite_id,
                        new_angle,
                        new_flipped
                    )

            elif action_type == "advance":
                if target_pos in tiles:
                    pending_deletes.add(source_pos)
                    if tiles[target_pos][0] == source_tile[0]:
                        pending_deletes.add(target_pos)
                    else:
                        pending_action_signals[target_pos] = (
                            pending_action_signals.get(target_pos, 0) + 1
                        )
                elif target_pos not in pending_places:
                    pending_deletes.add(source_pos)
                    pending_places[target_pos] = source_tile
                    pending_move_states[target_pos] = new_states.get(
                        source_pos,
                        (False, DEFAULT_ARROW_COLOR)
                    )
                    pending_move_properties[target_pos] = tile_properties.get(
                        source_pos,
                        {}
                    ).copy()
            elif action_type == "rotate":
                degrees = action[3]

                pending_rotations.setdefault(
                    target_pos,
                    []
                ).append(degrees)

            elif action_type == "flip":
                pending_flips.add(target_pos)

    # ==============================
    # DELETE TILES
    # ==============================

    for pos in pending_deletes:
        tiles.pop(pos, None)
        new_states.pop(pos, None)
        tile_properties.pop(pos, None)

    # ==============================
    # ROTATE EXISTING TILES
    # ==============================

    for pos, rotations in pending_rotations.items():
        if pos in pending_deletes:
            continue

        if pos in tiles:
            sprite_id, angle, is_flipped = tiles[pos]

            for degrees in rotations:
                angle = (angle + degrees) % 360

            tiles[pos] = (
                sprite_id,
                angle,
                is_flipped
            )

    # ==============================
    # FLIP EXISTING TILES
    # ==============================

    for pos in pending_flips:
        if pos in pending_deletes:
            continue

        if pos in tiles:
            sprite_id, angle, is_flipped = tiles[pos]

            tiles[pos] = (
                sprite_id,
                angle,
                not is_flipped
            )

    # ==============================
    # PLACE NEW TILES
    # ==============================

    for pos, tile in pending_places.items():
        if pos not in tiles:
            tiles[pos] = tile

            new_states[pos] = pending_move_states.get(
                pos,
                (False, DEFAULT_ARROW_COLOR)
            )

            if pos in pending_move_properties:
                tile_properties[pos] = pending_move_properties[pos]
            else:
                tile_properties.pop(pos, None)

    # ==============================
    # UPDATE SIGNAL STATES
    # ==============================

    arrow_states = new_states


# ==============================
# MAIN LOOP
# ==============================

running = True

while running:

    dt = clock.tick(
        0
        if TICK_SPEEDS[TICK_SPEED_INDEX] is None
        else FPS
    ) / 1000

    if not simulation_paused:
        current_tick_speed = TICK_SPEEDS[TICK_SPEED_INDEX]

        if current_tick_speed is None:
            run_simulation_tick()
            simulation_timer = 0.0

        else:
            tick_interval = 1.0 / current_tick_speed
            simulation_timer += dt

            while simulation_timer >= tick_interval:
                run_simulation_tick()
                simulation_timer -= tick_interval

    keys = pygame.key.get_pressed()
    mouse = pygame.mouse.get_pos()
    grid_pos = get_grid_position(mouse)

    for event in pygame.event.get():

        if event.type == pygame.QUIT:
            try:
                save_project_data()
            except OSError as error:
                print(f"Could not save project data: {error}")
            running = False
            continue

        # ==============================
        # CUSTOMIZATION INPUT
        # ==============================

        if customize_target is not None:

            if event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1:
                    handle_customize_click(event.pos)

                continue

            elif event.type == pygame.KEYDOWN:
                handle_customize_key(event)
                continue

            # Ignore other input while popup is open.
            if event.type in (
                pygame.MOUSEBUTTONUP,
                pygame.MOUSEMOTION
            ):
                continue

        # ==============================
        # RESIZE WINDOW
        # ==============================

        if event.type == pygame.VIDEORESIZE:
            WIDTH = max(
                PALETTE_WIDTH + 200,
                event.w
            )

            HEIGHT = max(300, event.h)

            screen = pygame.display.set_mode(
                (WIDTH, HEIGHT),
                pygame.RESIZABLE
            )

        # ==============================
        # MOUSE DOWN
        # ==============================

        if event.type == pygame.MOUSEBUTTONDOWN:

            if event.button == 1:

                if mouse[0] < PALETTE_WIDTH:
                    palette_click(mouse)

                elif keys[pygame.K_e]:
                    selecting = True
                    placing = False

                    selection_start = grid_pos
                    selection_end = grid_pos

                elif grid_pos in tiles:
                    sprite_id = tiles[grid_pos][0]

                    if arrow_functions[sprite_id].customize is not None:
                        open_customize(grid_pos)
                    elif sprite_id == 23:
                        pending_arrow_clicks.add(grid_pos)
                    else:
                        placing = True

                else:
                    placing = True

            elif event.button == 3:
                if mouse[0] >= PALETTE_WIDTH:
                    deleting = True

            elif event.button == 2:
                panning = True

            # SCROLL

            elif event.button in (4, 5):
                if mouse[0] < PALETTE_WIDTH:
                    palette_scroll += (
                        -PALETTE_CELL
                        if event.button == 4
                        else PALETTE_CELL
                    )

                    max_scroll = max(
                        0,
                        len(ARROW_ROWS) * PALETTE_CELL
                        - HEIGHT + 125
                    )

                    palette_scroll = max(
                        0,
                        min(max_scroll, palette_scroll)
                    )

                else:
                    old_zoom = zoom

                    if event.button == 4:
                        zoom = min(
                            MAX_ZOOM,
                            zoom * 1.15
                        )
                    else:
                        zoom = max(
                            MIN_ZOOM,
                            zoom / 1.15
                        )

                    mx = mouse[0] - PALETTE_WIDTH
                    my = mouse[1]

                    camera_x += (
                        mx / old_zoom - mx / zoom
                    )

                    camera_y += (
                        my / old_zoom - my / zoom
                    )

        # ==============================
        # MOUSE UP
        # ==============================

        if event.type == pygame.MOUSEBUTTONUP:

            if event.button == 1:
                placing = False

                if selecting:
                    selecting = False

                    selection_end = get_grid_position(
                        mouse
                    )

                    update_selection()

            elif event.button == 3:
                deleting = False

            elif event.button == 2:
                panning = False

        # ==============================
        # MOUSE MOTION
        # ==============================

        if event.type == pygame.MOUSEMOTION:

            if panning:
                dx, dy = event.rel

                camera_x -= dx / zoom
                camera_y -= dy / zoom

            if selecting:
                selection_end = get_grid_position(mouse)

        # ==============================
        # KEYBOARD
        # ==============================

        if event.type == pygame.KEYDOWN:

            # PAUSE / RESUME

            if event.key == pygame.K_SPACE:
                simulation_paused = not simulation_paused
                simulation_timer = 0.0

            # DESELECT

            elif event.key == pygame.K_q:
                selected_sprite = None

            # RESET SIGNALS

            elif event.key == pygame.K_n:
                arrow_states = {
                    pos: (False, (0, 0, 0))
                    for pos in tiles
                }

                simulation_timer = 0.0

            # CHANGE SPEED

            elif event.key in (
                pygame.K_LEFTBRACKET,
                pygame.K_RIGHTBRACKET
            ):

                if event.key == pygame.K_LEFTBRACKET:
                    TICK_SPEED_INDEX = max(
                        0,
                        TICK_SPEED_INDEX - 1
                    )

                else:
                    TICK_SPEED_INDEX = min(
                        len(TICK_SPEEDS) - 1,
                        TICK_SPEED_INDEX + 1
                    )

                simulation_timer = 0.0

            # SELECT ROW

            if pygame.K_F1 <= event.key <= pygame.K_F12:
                row = event.key - pygame.K_F1

                if row < len(ARROW_ROWS):
                    selected_row = row

                    selected_slot = min(
                        selected_slot,
                        len(ARROW_ROWS[row]) - 1
                    )

                    selected_sprite = ARROW_ROWS[
                        row
                    ][selected_slot]

            # SELECT SLOT

            elif pygame.K_1 <= event.key <= pygame.K_5:
                slot = event.key - pygame.K_1

                if slot < len(ARROW_ROWS[selected_row]):
                    selected_slot = slot

                    selected_sprite = ARROW_ROWS[
                        selected_row
                    ][slot]

            # FLIP

            elif event.key == pygame.K_f:
                flipped = not flipped

            # ROTATE

            elif event.key == pygame.K_w:
                rotation = 0

            elif event.key == pygame.K_d:
                rotation = 90

            elif event.key == pygame.K_s:
                rotation = 180

            elif event.key == pygame.K_a:
                rotation = 270

            # COPY

            elif (
                event.key == pygame.K_c
                and event.mod & pygame.KMOD_CTRL
            ):
                if selected_tiles:
                    min_x = min(
                        x for x, y in selected_tiles
                    )

                    min_y = min(
                        y for x, y in selected_tiles
                    )

                    clipboard = {
                        (x - min_x, y - min_y): tiles[(x, y)]
                        for x, y in selected_tiles
                    }

                    clipboard_properties = {
                        (x - min_x, y - min_y): tile_properties[pos].copy()
                        for pos in selected_tiles
                        if pos in tile_properties
                    }

            # CLEAR

            elif event.key == pygame.K_c:
                tiles.clear()
                arrow_states.clear()
                tile_properties.clear()
                selected_tiles.clear()

            # PASTE

            elif (
                event.key == pygame.K_v
                and event.mod & pygame.KMOD_CTRL
            ):
                if clipboard:
                    paste_x, paste_y = get_grid_position(
                        pygame.mouse.get_pos()
                    )

                    pasted = {}

                    for (x, y), tile in clipboard.items():
                        new_pos = (
                            paste_x + x,
                            paste_y + y
                        )

                        pasted[new_pos] = tile

                    tiles.update(pasted)

                    for (x, y), properties in clipboard_properties.items():
                        new_pos = (
                            paste_x + x,
                            paste_y + y
                        )

                        tile_properties[new_pos] = properties.copy()

                    for pos in pasted:
                        arrow_states[pos] = (
                            False,
                            DEFAULT_ARROW_COLOR
                        )

                    selected_tiles = set(
                        pasted.keys()
                    )

            # DELETE SELECTED

            elif event.key in (
                pygame.K_DELETE,
                pygame.K_BACKSPACE
            ):
                for pos in selected_tiles:
                    tiles.pop(pos, None)
                    arrow_states.pop(pos, None)
                    tile_properties.pop(pos, None)

                selected_tiles.clear()

    # ==============================
    # CURRENT GRID POSITION
    # ==============================

    mouse = pygame.mouse.get_pos()
    grid_pos = get_grid_position(mouse)

    if selecting:
        selection_end = grid_pos

    # ==============================
    # PLACE
    # ==============================

    if (
        placing
        and not selecting
        and customize_target is None
        and selected_sprite is not None
    ):
        if mouse[0] >= PALETTE_WIDTH:
            if tiles.get(grid_pos) != (
                selected_sprite,
                rotation,
                flipped
            ):
                tile_properties.pop(grid_pos, None)

            tiles[grid_pos] = (
                selected_sprite,
                rotation,
                flipped
            )

    # ==============================
    # DELETE
    # ==============================

    if (
        deleting
        and mouse[0] >= PALETTE_WIDTH
        and customize_target is None
    ):
        tiles.pop(grid_pos, None)
        arrow_states.pop(grid_pos, None)
        tile_properties.pop(grid_pos, None)

    # ==============================
    # DRAW
    # ==============================

    screen.fill(BG)

    draw_grid()
    draw_tiles()
    draw_selection()
    draw_preview()
    draw_palette()

    draw_customize_popup()

    pygame.display.flip()


pygame.quit()
sys.exit()

















