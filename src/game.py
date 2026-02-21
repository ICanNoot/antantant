"""Main game loop — ties together world, colony, pheromones, rendering."""

import pygame
import sys
from .constants import (
    WINDOW_WIDTH, WINDOW_HEIGHT, FPS, SIM_UPDATE_INTERVAL,
    DAY_NIGHT_CYCLE_TICKS, SPEED_OPTIONS, SURFACE_ROWS,
    PHERO_DISPLAY_OFF, PHERO_DISPLAY_ALL, CAMERA_PAN_SPEED,
    GRID_WIDTH, FOOD_PER_DROP,
)
from .world import World
from .colony import Colony
from .pheromones import PheromoneSystem
from .renderer import Renderer


class Game:
    """Top-level game controller."""

    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
        pygame.display.set_caption("Ant Colony Simulator")
        self.clock = pygame.time.Clock()

        self.world = World()
        self.colony = Colony()
        self.pheromones = PheromoneSystem()
        self.renderer = Renderer(self.screen)

        self.running = True
        self.frame_count = 0
        self.sim_tick = 0
        self.day_night_tick = 0

        # UI state
        self.speed_index = 0  # index into SPEED_OPTIONS
        self.phero_mode = PHERO_DISPLAY_OFF
        self.panning = False
        self.pan_start = None
        self.game_started = False  # queen placed?

    def run(self):
        """Main loop."""
        while self.running:
            self._handle_events()
            self._update()
            self._render()
            self.clock.tick(FPS)

        pygame.quit()

    def _handle_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False

            elif event.type == pygame.KEYDOWN:
                self._handle_key(event.key)

            elif event.type == pygame.MOUSEBUTTONDOWN:
                self._handle_mouse_down(event)

            elif event.type == pygame.MOUSEBUTTONUP:
                self._handle_mouse_up(event)

            elif event.type == pygame.MOUSEMOTION:
                self._handle_mouse_motion(event)

            elif event.type == pygame.MOUSEWHEEL:
                if event.y > 0:
                    self.renderer.camera.zoom_in()
                else:
                    self.renderer.camera.zoom_out()

    def _handle_key(self, key):
        if key == pygame.K_ESCAPE:
            self.running = False
        elif key == pygame.K_1:
            self.speed_index = 0
        elif key == pygame.K_2:
            self.speed_index = 1
        elif key == pygame.K_3:
            self.speed_index = 2
        elif key == pygame.K_p:
            self.phero_mode = (self.phero_mode + 1) % (PHERO_DISPLAY_ALL + 1)
        # Arrow key panning
        elif key == pygame.K_LEFT:
            self.renderer.camera.pan(-CAMERA_PAN_SPEED * 5, 0)
        elif key == pygame.K_RIGHT:
            self.renderer.camera.pan(CAMERA_PAN_SPEED * 5, 0)
        elif key == pygame.K_UP:
            self.renderer.camera.pan(0, -CAMERA_PAN_SPEED * 5)
        elif key == pygame.K_DOWN:
            self.renderer.camera.pan(0, CAMERA_PAN_SPEED * 5)

    def _handle_mouse_down(self, event):
        if event.button == 1:  # Left click
            gx, gy = self.renderer.camera.screen_to_grid(event.pos[0], event.pos[1])
            if not self.game_started:
                # Place queen
                if 0 < gx < GRID_WIDTH - 1 and gy < SURFACE_ROWS:
                    self.colony.place_queen(gx, self.world)
                    self.game_started = True
                    self.renderer.mark_world_dirty()
            else:
                # Drop food on surface
                if 0 <= gx < GRID_WIDTH and gy < SURFACE_ROWS:
                    self.colony.drop_food(gx, gy)

        elif event.button == 2:  # Middle click — start panning
            self.panning = True
            self.pan_start = event.pos

    def _handle_mouse_up(self, event):
        if event.button == 2:
            self.panning = False
            self.pan_start = None

    def _handle_mouse_motion(self, event):
        if self.panning and self.pan_start:
            dx = self.pan_start[0] - event.pos[0]
            dy = self.pan_start[1] - event.pos[1]
            self.renderer.camera.pan(dx, dy)
            self.pan_start = event.pos

    def _update(self):
        """Run simulation updates."""
        speed = SPEED_OPTIONS[self.speed_index]
        self.frame_count += 1

        # Run simulation at the configured speed
        for _ in range(speed):
            if self.frame_count % SIM_UPDATE_INTERVAL == 0:
                self.sim_tick += 1
                self.day_night_tick = (self.day_night_tick + 1) % max(1, DAY_NIGHT_CYCLE_TICKS)

                # Update systems
                self.pheromones.update()
                self.colony.update(self.world, self.pheromones)

                # Mark world dirty if ants dug something
                # (checked indirectly — mark dirty periodically)
                if self.sim_tick % 10 == 0:
                    self.renderer.mark_world_dirty()

    def _render(self):
        day_phase = self.day_night_tick / max(1, DAY_NIGHT_CYCLE_TICKS)
        self.renderer.render(
            self.world, self.colony, self.pheromones,
            day_phase, self.phero_mode, self.speed_index,
        )

        # Pre-game instruction
        if not self.game_started:
            font = pygame.font.SysFont("monospace", 20)
            text = font.render("Click on the surface to place the Queen", True, (255, 255, 200))
            rect = text.get_rect(center=(WINDOW_WIDTH // 2 - 100, 30))
            self.screen.blit(text, rect)

        pygame.display.flip()
