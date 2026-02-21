"""Rendering — draws the world, ants, pheromones, UI overlay."""

import pygame
import numpy as np
from .constants import (
    WINDOW_WIDTH, WINDOW_HEIGHT, GRID_WIDTH, GRID_HEIGHT, CELL_SIZE,
    SURFACE_ROWS, SOIL_AIR, SOIL_COLORS, COLOR_TUNNEL, COLOR_GRASS,
    COLOR_SKY_DAY, COLOR_SKY_NIGHT, COLOR_BACKGROUND,
    COLOR_ANT_WORKER, COLOR_ANT_QUEEN, COLOR_EGG, COLOR_LARVA, COLOR_PUPA,
    FOOD_COLORS, COLOR_PHERO_FOOD, COLOR_PHERO_HOME, COLOR_PHERO_DIG,
    PHERO_DISPLAY_OFF, PHERO_DISPLAY_FOOD, PHERO_DISPLAY_HOME,
    PHERO_DISPLAY_DIG, PHERO_DISPLAY_ALL, PHERO_DISPLAY_MODES,
    INFO_PANEL_WIDTH, FONT_SIZE, ZOOM_MIN, ZOOM_MAX, ZOOM_STEP,
    CAMERA_PAN_SPEED, DAY_NIGHT_CYCLE_TICKS, SPEED_OPTIONS,
    ROLE_QUEEN, ROLE_FORAGER, ROLE_DIGGER, ROLE_NURSE,
)


def lerp_color(c1, c2, t):
    """Linearly interpolate between two RGB colors."""
    t = max(0.0, min(1.0, t))
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


class Camera:
    """Handles pan and zoom."""

    def __init__(self):
        self.x = 0.0
        self.y = 0.0
        self.zoom = 1.0

    def screen_to_grid(self, sx, sy):
        """Convert screen pixel coordinates to grid cell."""
        gx = int((sx + self.x) / (CELL_SIZE * self.zoom))
        gy = int((sy + self.y) / (CELL_SIZE * self.zoom))
        return gx, gy

    def grid_to_screen(self, gx, gy):
        """Convert grid cell to screen pixel coordinates."""
        sx = gx * CELL_SIZE * self.zoom - self.x
        sy = gy * CELL_SIZE * self.zoom - self.y
        return sx, sy

    def pan(self, dx, dy):
        self.x += dx
        self.y += dy

    def zoom_in(self):
        self.zoom = min(ZOOM_MAX, self.zoom + ZOOM_STEP)

    def zoom_out(self):
        self.zoom = max(ZOOM_MIN, self.zoom - ZOOM_STEP)


class Renderer:
    """Draws everything to the screen."""

    def __init__(self, screen):
        self.screen = screen
        self.camera = Camera()
        self.font = pygame.font.SysFont("monospace", FONT_SIZE)
        self.small_font = pygame.font.SysFont("monospace", FONT_SIZE - 2)
        # Pre-render soil surface for performance
        self._world_surface = None
        self._world_dirty = True
        self._phero_surface = pygame.Surface(
            (GRID_WIDTH * CELL_SIZE, GRID_HEIGHT * CELL_SIZE), pygame.SRCALPHA
        )

    def mark_world_dirty(self):
        self._world_dirty = True

    def render(self, world, colony, pheromones, day_night_phase, phero_mode, speed_index):
        """Render a complete frame."""
        self.screen.fill(COLOR_BACKGROUND)

        # Build or refresh the cached world surface
        if self._world_dirty or self._world_surface is None:
            self._render_world_surface(world, day_night_phase)
            self._world_dirty = False

        # Update sky color each frame for smooth day/night
        self._update_sky(world, day_night_phase)

        # Blit world
        zoom = self.camera.zoom
        if zoom != 1.0:
            w = int(GRID_WIDTH * CELL_SIZE * zoom)
            h = int(GRID_HEIGHT * CELL_SIZE * zoom)
            scaled = pygame.transform.scale(self._world_surface, (w, h))
            self.screen.blit(scaled, (-self.camera.x, -self.camera.y))
        else:
            self.screen.blit(self._world_surface, (-self.camera.x, -self.camera.y))

        # Pheromone overlay
        if phero_mode != PHERO_DISPLAY_OFF:
            self._render_pheromones(pheromones, phero_mode)

        # Surface food
        self._render_surface_food(colony)

        # Brood
        self._render_brood(colony)

        # Ants
        self._render_ants(colony)

        # Info panel
        self._render_info_panel(colony, day_night_phase, phero_mode, speed_index)

    def _render_world_surface(self, world, day_night_phase):
        """Build a cached surface of the entire world grid."""
        if self._world_surface is None:
            self._world_surface = pygame.Surface(
                (GRID_WIDTH * CELL_SIZE, GRID_HEIGHT * CELL_SIZE)
            )

        sky_color = self._get_sky_color(day_night_phase)

        for y in range(GRID_HEIGHT):
            for x in range(GRID_WIDTH):
                soil = int(world.soil_type[y, x])
                dug = world.is_dug[y, x]

                if soil == SOIL_AIR:
                    color = sky_color
                elif dug:
                    color = COLOR_TUNNEL
                else:
                    base = SOIL_COLORS.get(soil, COLOR_BACKGROUND)
                    # Add slight variation
                    v = ((x * 7 + y * 13) % 11) - 5
                    color = (
                        max(0, min(255, base[0] + v)),
                        max(0, min(255, base[1] + v)),
                        max(0, min(255, base[2] + v)),
                    )

                rect = pygame.Rect(x * CELL_SIZE, y * CELL_SIZE, CELL_SIZE, CELL_SIZE)
                self._world_surface.fill(color, rect)

        # Grass line at surface boundary
        grass_y = SURFACE_ROWS * CELL_SIZE - CELL_SIZE
        for x in range(GRID_WIDTH):
            variation = ((x * 17) % 5) - 2
            rect = pygame.Rect(x * CELL_SIZE, grass_y + variation, CELL_SIZE, CELL_SIZE + 2)
            self._world_surface.fill(COLOR_GRASS, rect)

    def _update_sky(self, world, day_night_phase):
        """Update just the sky portion for smooth day/night transitions."""
        sky_color = self._get_sky_color(day_night_phase)
        if self._world_surface:
            for y in range(SURFACE_ROWS - 1):
                for x in range(GRID_WIDTH):
                    rect = pygame.Rect(x * CELL_SIZE, y * CELL_SIZE, CELL_SIZE, CELL_SIZE)
                    self._world_surface.fill(sky_color, rect)

    def _get_sky_color(self, phase):
        """Get sky color based on day/night phase (0.0 = noon, 0.5 = midnight)."""
        # phase: 0->0.25 day->dusk, 0.25->0.5 dusk->night,
        #         0.5->0.75 night->dawn, 0.75->1.0 dawn->day
        if phase < 0.25:
            return lerp_color(COLOR_SKY_DAY, COLOR_SKY_NIGHT, phase / 0.25 * 0.5)
        elif phase < 0.5:
            t = (phase - 0.25) / 0.25
            return lerp_color(
                lerp_color(COLOR_SKY_DAY, COLOR_SKY_NIGHT, 0.5),
                COLOR_SKY_NIGHT,
                t,
            )
        elif phase < 0.75:
            t = (phase - 0.5) / 0.25
            return lerp_color(COLOR_SKY_NIGHT,
                              lerp_color(COLOR_SKY_DAY, COLOR_SKY_NIGHT, 0.5),
                              t)
        else:
            t = (phase - 0.75) / 0.25
            return lerp_color(
                lerp_color(COLOR_SKY_DAY, COLOR_SKY_NIGHT, 0.5),
                COLOR_SKY_DAY,
                t,
            )

    def _render_pheromones(self, pheromones, mode):
        """Draw pheromone overlay as semi-transparent heatmap."""
        self._phero_surface.fill((0, 0, 0, 0))
        zoom = self.camera.zoom
        cs = int(CELL_SIZE * zoom)

        layers = []
        if mode == PHERO_DISPLAY_FOOD or mode == PHERO_DISPLAY_ALL:
            layers.append(("food", COLOR_PHERO_FOOD))
        if mode == PHERO_DISPLAY_HOME or mode == PHERO_DISPLAY_ALL:
            layers.append(("home", COLOR_PHERO_HOME))
        if mode == PHERO_DISPLAY_DIG or mode == PHERO_DISPLAY_ALL:
            layers.append(("dig", COLOR_PHERO_DIG))

        # Downsample for performance — render every 2nd cell
        step = max(1, int(2 / zoom))
        for layer_name, color in layers:
            arr = pheromones.get_layer_array(layer_name)
            for y in range(0, GRID_HEIGHT, step):
                for x in range(0, GRID_WIDTH, step):
                    val = arr[y, x]
                    if val > 0.1:
                        alpha = min(150, int(val * 3))
                        sx, sy = self.camera.grid_to_screen(x, y)
                        if -cs < sx < WINDOW_WIDTH and -cs < sy < WINDOW_HEIGHT:
                            s = pygame.Surface((cs * step, cs * step), pygame.SRCALPHA)
                            s.fill((*color, alpha))
                            self.screen.blit(s, (sx, sy))

    def _render_surface_food(self, colony):
        """Draw food items on the surface."""
        zoom = self.camera.zoom
        cs = int(CELL_SIZE * zoom)
        for food in colony.surface_food:
            sx, sy = self.camera.grid_to_screen(food.x, food.y)
            if -cs < sx < WINDOW_WIDTH and -cs < sy < WINDOW_HEIGHT:
                color = FOOD_COLORS[food.color_index]
                size = max(2, int(3 * zoom))
                pygame.draw.circle(self.screen, color,
                                   (int(sx + cs // 2), int(sy + cs // 2)), size)

    def _render_brood(self, colony):
        """Draw eggs, larvae, pupae."""
        zoom = self.camera.zoom
        cs = int(CELL_SIZE * zoom)
        for brood in colony.brood:
            sx, sy = self.camera.grid_to_screen(brood.x, brood.y)
            if -cs < sx < WINDOW_WIDTH and -cs < sy < WINDOW_HEIGHT:
                if brood.stage == "egg":
                    color = COLOR_EGG
                    size = max(1, int(1.5 * zoom))
                elif brood.stage == "larva":
                    color = COLOR_LARVA
                    size = max(2, int(2 * zoom))
                else:  # pupa
                    color = COLOR_PUPA
                    size = max(2, int(2.5 * zoom))
                pygame.draw.circle(self.screen, color,
                                   (int(sx + cs // 2), int(sy + cs // 2)), size)

    def _render_ants(self, colony):
        """Draw all adult ants."""
        zoom = self.camera.zoom
        cs = int(CELL_SIZE * zoom)

        # Queen
        if colony.queen and colony.queen.alive:
            q = colony.queen
            sx, sy = self.camera.grid_to_screen(q.x, q.y)
            if -cs < sx < WINDOW_WIDTH and -cs < sy < WINDOW_HEIGHT:
                size = max(3, int(4 * zoom))
                pygame.draw.circle(self.screen, COLOR_ANT_QUEEN,
                                   (int(sx + cs // 2), int(sy + cs // 2)), size)

        # Workers
        for ant in colony.ants:
            if not ant.alive:
                continue
            sx, sy = self.camera.grid_to_screen(ant.x, ant.y)
            if -cs < sx < WINDOW_WIDTH and -cs < sy < WINDOW_HEIGHT:
                size = max(2, int(2.5 * zoom))
                # Color varies slightly by role
                if ant.role == ROLE_FORAGER:
                    color = COLOR_ANT_WORKER
                elif ant.role == ROLE_DIGGER:
                    color = (80, 50, 20)
                else:  # nurse
                    color = (50, 30, 30)

                pygame.draw.circle(self.screen, color,
                                   (int(sx + cs // 2), int(sy + cs // 2)), size)

                # Show food being carried
                if ant.carrying_food:
                    food_size = max(1, int(1.5 * zoom))
                    pygame.draw.circle(self.screen, (200, 200, 50),
                                       (int(sx + cs // 2 + size), int(sy + cs // 2 - size)),
                                       food_size)

    def _render_info_panel(self, colony, day_night_phase, phero_mode, speed_index):
        """Draw the info panel on the right side."""
        panel_x = WINDOW_WIDTH - INFO_PANEL_WIDTH
        # Semi-transparent background
        panel_surface = pygame.Surface((INFO_PANEL_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
        panel_surface.fill((20, 20, 20, 180))
        self.screen.blit(panel_surface, (panel_x, 0))

        x = panel_x + 10
        y = 10
        line_h = FONT_SIZE + 4

        def draw_text(text, color=(220, 220, 220)):
            nonlocal y
            surf = self.font.render(text, True, color)
            self.screen.blit(surf, (x, y))
            y += line_h

        def draw_small(text, color=(180, 180, 180)):
            nonlocal y
            surf = self.small_font.render(text, True, color)
            self.screen.blit(surf, (x, y))
            y += line_h - 2

        draw_text("ANT COLONY", (255, 200, 100))
        y += 5

        # Colony age
        age_sec = colony.colony_age // 20
        age_min = age_sec // 60
        draw_text(f"Age: {age_min}m {age_sec % 60}s")

        # Time of day
        if day_night_phase < 0.25 or day_night_phase >= 0.75:
            tod = "Day"
        elif day_night_phase < 0.5:
            tod = "Dusk"
        else:
            tod = "Night"
        draw_text(f"Time: {tod}")
        y += 5

        # Population
        draw_text("-- Population --", (200, 180, 140))
        draw_text(f"Total: {colony.total_adults}")
        if colony.queen and colony.queen.alive:
            draw_text(f"Queen: alive", (200, 150, 100))
        else:
            draw_text(f"Queen: DEAD", (255, 80, 80))

        counts = colony.count_by_role()
        draw_small(f"  Foragers: {counts[ROLE_FORAGER]}")
        draw_small(f"  Diggers:  {counts[ROLE_DIGGER]}")
        draw_small(f"  Nurses:   {counts[ROLE_NURSE]}")
        y += 5

        # Brood
        eggs, larvae, pupae = colony.count_brood()
        draw_text("-- Brood --", (200, 180, 140))
        draw_small(f"  Eggs:   {eggs}")
        draw_small(f"  Larvae: {larvae}")
        draw_small(f"  Pupae:  {pupae}")
        y += 5

        # Food
        draw_text("-- Food --", (200, 180, 140))
        draw_text(f"Stores: {colony.food_stores:.1f}")
        draw_small(f"Surface: {len(colony.surface_food)} items")
        y += 10

        # Controls
        draw_text("-- Controls --", (200, 180, 140))
        draw_small(f"LClick: Drop food")
        draw_small(f"MClick+Drag: Pan")
        draw_small(f"Scroll: Zoom")
        draw_small(f"1/2/3: Speed ({SPEED_OPTIONS[speed_index]}x)")
        draw_small(f"P: Pheromones")
        draw_small(f"  [{PHERO_DISPLAY_MODES[phero_mode]}]")
        draw_small(f"ESC: Quit")
