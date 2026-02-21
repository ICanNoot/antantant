"""World grid — soil layers, digging, and terrain management."""

import numpy as np
from .constants import (
    GRID_WIDTH, GRID_HEIGHT, SURFACE_ROWS, UNDERGROUND_START,
    TOPSOIL_FRAC, CLAY_FRAC, DENSE_FRAC,
    SOIL_AIR, SOIL_TOPSOIL, SOIL_CLAY, SOIL_DENSE, SOIL_BEDROCK,
    DIG_DIFFICULTY, ROYAL_CHAMBER_RADIUS, BROOD_CHAMBER_RADIUS,
    FOOD_CHAMBER_RADIUS,
)


class World:
    """Manages the 2D soil grid."""

    def __init__(self):
        self.width = GRID_WIDTH
        self.height = GRID_HEIGHT
        # Grid arrays
        self.soil_type = np.full((self.height, self.width), SOIL_AIR, dtype=np.int8)
        self.is_dug = np.zeros((self.height, self.width), dtype=bool)
        self.humidity = np.zeros((self.height, self.width), dtype=np.float32)
        # Special location tracking
        self.royal_chamber_pos = None  # (cx, cy)
        self.brood_chamber_pos = None
        self.food_chamber_pos = None
        self._generate_terrain()

    def _generate_terrain(self):
        """Fill the grid with soil layers."""
        underground_rows = self.height - UNDERGROUND_START
        topsoil_end = UNDERGROUND_START + int(underground_rows * TOPSOIL_FRAC)
        clay_end = topsoil_end + int(underground_rows * CLAY_FRAC)
        dense_end = clay_end + int(underground_rows * DENSE_FRAC)

        # Air / surface
        self.soil_type[:UNDERGROUND_START, :] = SOIL_AIR
        self.is_dug[:UNDERGROUND_START, :] = True  # air is traversable

        # Add slight variation to layer boundaries for organic feel
        rng = np.random.default_rng(42)
        for x in range(self.width):
            offset = rng.integers(-2, 3)
            ts = max(UNDERGROUND_START, topsoil_end + offset)
            cl = max(ts, clay_end + offset)
            de = max(cl, dense_end + offset)

            self.soil_type[UNDERGROUND_START:ts, x] = SOIL_TOPSOIL
            self.soil_type[ts:cl, x] = SOIL_CLAY
            self.soil_type[cl:de, x] = SOIL_DENSE
            self.soil_type[de:, x] = SOIL_BEDROCK

        # Set humidity (increases with depth)
        for y in range(self.height):
            depth_frac = max(0, (y - UNDERGROUND_START)) / max(1, underground_rows)
            self.humidity[y, :] = 0.2 + 0.6 * depth_frac

    # ── queries ──────────────────────────────────────────────

    def in_bounds(self, x, y):
        return 0 <= x < self.width and 0 <= y < self.height

    def is_passable(self, x, y):
        """Can an ant walk through this cell?"""
        if not self.in_bounds(x, y):
            return False
        return self.is_dug[y, x]

    def is_surface(self, y):
        return y < UNDERGROUND_START

    def get_surface_y(self):
        """Return the y-row just above the soil (last air row)."""
        return UNDERGROUND_START - 1

    def get_dig_cost(self, x, y):
        if not self.in_bounds(x, y):
            return 9999
        return DIG_DIFFICULTY.get(int(self.soil_type[y, x]), 9999)

    def can_dig(self, x, y):
        if not self.in_bounds(x, y):
            return False
        return (not self.is_dug[y, x]) and self.soil_type[y, x] != SOIL_BEDROCK

    # ── mutations ────────────────────────────────────────────

    def dig_cell(self, x, y):
        """Mark a cell as dug out. Returns True if successful."""
        if not self.can_dig(x, y):
            return False
        self.is_dug[y, x] = True
        return True

    def carve_chamber(self, cx, cy, radius):
        """Dig out a roughly circular chamber centred on (cx, cy)."""
        rng = np.random.default_rng()
        for dy in range(-radius, radius + 1):
            for dx in range(-radius, radius + 1):
                dist = (dx * dx + dy * dy) ** 0.5
                # Add slight randomness to the edge for organic shape
                threshold = radius + rng.uniform(-0.5, 0.5)
                if dist <= threshold:
                    nx, ny = cx + dx, cy + dy
                    if self.in_bounds(nx, ny) and self.soil_type[ny, nx] != SOIL_BEDROCK:
                        self.is_dug[ny, nx] = True

    def carve_tunnel(self, x1, y1, x2, y2):
        """Dig a rough vertical/horizontal tunnel between two points.

        Ensures full connectivity by carving a 2-wide path with slight wander.
        """
        rng = np.random.default_rng()
        cx, cy = x1, y1

        def _carve_at(px, py):
            """Carve a small cross at position for guaranteed connectivity."""
            for dx in range(-1, 2):
                if self.in_bounds(px + dx, py) and self.soil_type[py, px + dx] != SOIL_BEDROCK:
                    self.is_dug[py, px + dx] = True

        _carve_at(cx, cy)

        # Vertical segment first
        while cy != y2:
            prev_cx = cx
            cy += 1 if y2 > cy else -1
            # slight horizontal wander (only sometimes)
            if rng.random() < 0.3:
                cx += rng.integers(-1, 2)
                cx = max(1, min(self.width - 2, cx))
            # Carve current position and ensure connection to previous
            _carve_at(cx, cy)
            # If we wandered horizontally, carve the bridge
            if cx != prev_cx:
                bridge_x = min(cx, prev_cx)
                for bx in range(bridge_x, max(cx, prev_cx) + 1):
                    if self.in_bounds(bx, cy) and self.soil_type[cy, bx] != SOIL_BEDROCK:
                        self.is_dug[cy, bx] = True

        # Horizontal segment
        while cx != x2:
            cx += 1 if x2 > cx else -1
            for dy in range(-1, 2):
                if self.in_bounds(cx, cy + dy) and self.soil_type[cy + dy, cx] != SOIL_BEDROCK:
                    self.is_dug[cy + dy, cx] = True

    def setup_colony(self, surface_x):
        """Queen places colony: dig entrance tunnel + royal chamber + adjacent rooms."""
        # Start from last surface row to ensure air-to-soil connectivity
        entrance_y = SURFACE_ROWS - 1
        chamber_y = UNDERGROUND_START + 25  # moderate depth
        chamber_y = min(chamber_y, self.height - 20)

        # Carve entrance tunnel
        self.carve_tunnel(surface_x, entrance_y, surface_x, chamber_y)

        # Royal chamber
        self.carve_chamber(surface_x, chamber_y, ROYAL_CHAMBER_RADIUS)
        self.royal_chamber_pos = (surface_x, chamber_y)

        # Brood chamber (adjacent, slightly lower)
        brood_x = surface_x + ROYAL_CHAMBER_RADIUS + BROOD_CHAMBER_RADIUS + 2
        brood_x = min(brood_x, self.width - BROOD_CHAMBER_RADIUS - 1)
        brood_y = chamber_y + 3
        self.carve_chamber(brood_x, brood_y, BROOD_CHAMBER_RADIUS)
        self.carve_tunnel(surface_x + ROYAL_CHAMBER_RADIUS, chamber_y,
                          brood_x - BROOD_CHAMBER_RADIUS, brood_y)
        self.brood_chamber_pos = (brood_x, brood_y)

        # Food storage chamber (other side)
        food_x = surface_x - ROYAL_CHAMBER_RADIUS - FOOD_CHAMBER_RADIUS - 2
        food_x = max(FOOD_CHAMBER_RADIUS + 1, food_x)
        food_y = chamber_y + 2
        self.carve_chamber(food_x, food_y, FOOD_CHAMBER_RADIUS)
        self.carve_tunnel(surface_x - ROYAL_CHAMBER_RADIUS, chamber_y,
                          food_x + FOOD_CHAMBER_RADIUS, food_y)
        self.food_chamber_pos = (food_x, food_y)

        return (surface_x, chamber_y)
