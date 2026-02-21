"""Global constants for the ant colony simulator."""

# Window and grid
WINDOW_WIDTH = 1000
WINDOW_HEIGHT = 750
GRID_WIDTH = 200
GRID_HEIGHT = 150
CELL_SIZE = 5

# Simulation
FPS = 60
SIM_UPDATE_INTERVAL = 3  # sim update every N frames
SIM_TICKS_PER_SEC = FPS // SIM_UPDATE_INTERVAL  # 20

# Soil layer boundaries (as fraction of underground area)
SURFACE_ROWS = 15  # top rows are air/surface
UNDERGROUND_START = SURFACE_ROWS
TOPSOIL_FRAC = 0.20
CLAY_FRAC = 0.40
DENSE_FRAC = 0.30
BEDROCK_FRAC = 0.10

# Soil types
SOIL_AIR = 0
SOIL_TOPSOIL = 1
SOIL_CLAY = 2
SOIL_DENSE = 3
SOIL_BEDROCK = 4

# Dig difficulty per soil type (ticks needed to dig one cell)
DIG_DIFFICULTY = {
    SOIL_AIR: 0,
    SOIL_TOPSOIL: 3,
    SOIL_CLAY: 8,
    SOIL_DENSE: 15,
    SOIL_BEDROCK: 9999,  # impassable
}

# Colors
COLOR_SKY_DAY = (135, 206, 235)
COLOR_SKY_NIGHT = (15, 15, 50)
COLOR_GRASS = (34, 139, 34)
COLOR_TOPSOIL = (139, 90, 43)
COLOR_CLAY = (190, 100, 50)
COLOR_DENSE = (90, 70, 55)
COLOR_BEDROCK = (100, 100, 100)
COLOR_TUNNEL = (25, 20, 15)
COLOR_BACKGROUND = (0, 0, 0)

SOIL_COLORS = {
    SOIL_AIR: None,  # drawn as sky
    SOIL_TOPSOIL: COLOR_TOPSOIL,
    SOIL_CLAY: COLOR_CLAY,
    SOIL_DENSE: COLOR_DENSE,
    SOIL_BEDROCK: COLOR_BEDROCK,
}

# Ant colors
COLOR_ANT_WORKER = (60, 30, 10)
COLOR_ANT_QUEEN = (120, 40, 20)
COLOR_EGG = (240, 240, 220)
COLOR_LARVA = (245, 235, 200)
COLOR_PUPA = (200, 180, 140)

# Food colors
COLOR_FOOD_CRUMB = (200, 180, 50)
COLOR_FOOD_SUGAR = (255, 255, 200)
COLOR_FOOD_INSECT = (180, 50, 50)
FOOD_COLORS = [COLOR_FOOD_CRUMB, COLOR_FOOD_SUGAR, COLOR_FOOD_INSECT]

# Pheromone overlay colors (with alpha)
COLOR_PHERO_FOOD = (0, 255, 0)
COLOR_PHERO_HOME = (0, 100, 255)
COLOR_PHERO_DIG = (255, 255, 0)

# Lifecycle timings (in sim ticks, 20 ticks/sec)
EGG_HATCH_TICKS = 15 * SIM_TICKS_PER_SEC       # 15 sec
LARVA_GROW_TICKS = 20 * SIM_TICKS_PER_SEC       # 20 sec
PUPA_DEVELOP_TICKS = 15 * SIM_TICKS_PER_SEC     # 15 sec
QUEEN_EGG_INTERVAL = 15 * SIM_TICKS_PER_SEC     # 15 sec base
QUEEN_INITIAL_DIG_TIME = 5 * SIM_TICKS_PER_SEC  # time queen spends digging initial chamber

# Pheromone
PHEROMONE_DECAY = 0.985  # multiply per tick (1.5% decay)
PHEROMONE_DEPOSIT = 5.0
PHEROMONE_SENSE_RADIUS = 3
PHEROMONE_MAX = 100.0

# Day/night cycle
DAY_NIGHT_CYCLE_TICKS = int(3.5 * 60 * SIM_TICKS_PER_SEC)  # 3.5 min

# Colony
MAX_COLONY_SIZE = 150
FOOD_PER_DROP = 10.0
QUEEN_FOOD_CONSUMPTION = 0.008    # per tick (lower so colony can bootstrap)
ADULT_FOOD_CONSUMPTION = 0.003    # per tick
LARVA_FOOD_CONSUMPTION = 0.008    # per tick
FOOD_PER_EGG = 1.5                # food cost to lay an egg
STARVATION_DELAY_TICKS = 10 * SIM_TICKS_PER_SEC  # 10 sec before dying

# Ant roles
ROLE_QUEEN = "queen"
ROLE_FORAGER = "forager"
ROLE_DIGGER = "digger"
ROLE_NURSE = "nurse"

# Ant states
STATE_IDLE = "idle"
# Queen
STATE_DIGGING_CHAMBER = "digging_chamber"
STATE_LAYING_EGGS = "laying_eggs"
# Forager
STATE_LEAVING_COLONY = "leaving_colony"
STATE_SEARCHING_SURFACE = "searching_surface"
STATE_RETURNING_WITH_FOOD = "returning_with_food"
STATE_DEPOSITING_FOOD = "depositing_food"
# Digger
STATE_CHOOSING_DIG_SITE = "choosing_dig_site"
STATE_MOVING_TO_DIG = "moving_to_dig"
STATE_DIGGING = "digging"
STATE_DEPOSITING_SOIL = "depositing_soil"
# Nurse
STATE_CHECKING_BROOD = "checking_brood"
STATE_FETCHING_FOOD = "fetching_food"
STATE_FEEDING_LARVA = "feeding_larva"

# Pathfinding
PATHFIND_MAX_NODES = 2000  # limit A* expansion for performance

# Camera
CAMERA_PAN_SPEED = 10
ZOOM_MIN = 0.5
ZOOM_MAX = 3.0
ZOOM_STEP = 0.1

# UI
INFO_PANEL_WIDTH = 200
FONT_SIZE = 14

# Speed
SPEED_OPTIONS = [1, 2, 5]

# Pheromone display modes
PHERO_DISPLAY_OFF = 0
PHERO_DISPLAY_FOOD = 1
PHERO_DISPLAY_HOME = 2
PHERO_DISPLAY_DIG = 3
PHERO_DISPLAY_ALL = 4
PHERO_DISPLAY_MODES = ["Off", "Food", "Home", "Dig", "All"]

# Chamber sizes
ROYAL_CHAMBER_RADIUS = 4
BROOD_CHAMBER_RADIUS = 3
FOOD_CHAMBER_RADIUS = 3

# Royal chamber depth
ROYAL_CHAMBER_DEPTH = 25  # cells below surface
