"""Pheromone grid layers — food, home, and dig signals."""

import numpy as np
from .constants import (
    GRID_WIDTH, GRID_HEIGHT,
    PHEROMONE_DECAY, PHEROMONE_DEPOSIT, PHEROMONE_MAX,
    PHEROMONE_SENSE_RADIUS,
)


class PheromoneSystem:
    """Three floating-point grids for pheromone signals."""

    def __init__(self):
        self.width = GRID_WIDTH
        self.height = GRID_HEIGHT
        self.food = np.zeros((self.height, self.width), dtype=np.float32)
        self.home = np.zeros((self.height, self.width), dtype=np.float32)
        self.dig = np.zeros((self.height, self.width), dtype=np.float32)

    def update(self):
        """Decay all pheromone layers."""
        self.food *= PHEROMONE_DECAY
        self.home *= PHEROMONE_DECAY
        self.dig *= PHEROMONE_DECAY
        # Zero out tiny values to avoid float accumulation
        self.food[self.food < 0.01] = 0
        self.home[self.home < 0.01] = 0
        self.dig[self.dig < 0.01] = 0

    def deposit(self, layer, x, y, amount=None):
        """Deposit pheromone at a position."""
        if amount is None:
            amount = PHEROMONE_DEPOSIT
        if 0 <= x < self.width and 0 <= y < self.height:
            grid = self._get_layer(layer)
            grid[y, x] = min(grid[y, x] + amount, PHEROMONE_MAX)

    def sense(self, layer, x, y):
        """Return the total pheromone in a small radius around (x, y)."""
        r = PHEROMONE_SENSE_RADIUS
        grid = self._get_layer(layer)
        y0 = max(0, y - r)
        y1 = min(self.height, y + r + 1)
        x0 = max(0, x - r)
        x1 = min(self.width, x + r + 1)
        return float(np.sum(grid[y0:y1, x0:x1]))

    def sense_direction(self, layer, x, y):
        """Return (dx, dy) pointing toward the strongest nearby pheromone."""
        r = PHEROMONE_SENSE_RADIUS
        grid = self._get_layer(layer)

        best_val = 0.0
        best_dx, best_dy = 0, 0
        for dy in range(-r, r + 1):
            for dx in range(-r, r + 1):
                if dx == 0 and dy == 0:
                    continue
                nx, ny = x + dx, y + dy
                if 0 <= nx < self.width and 0 <= ny < self.height:
                    val = grid[ny, nx]
                    if val > best_val:
                        best_val = val
                        best_dx = 1 if dx > 0 else (-1 if dx < 0 else 0)
                        best_dy = 1 if dy > 0 else (-1 if dy < 0 else 0)
        return best_dx, best_dy, best_val

    def get_layer_array(self, layer):
        return self._get_layer(layer)

    def _get_layer(self, layer):
        if layer == "food":
            return self.food
        elif layer == "home":
            return self.home
        elif layer == "dig":
            return self.dig
        raise ValueError(f"Unknown pheromone layer: {layer}")
