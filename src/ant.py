"""Ant entities — queen, workers (forager, digger, nurse), and brood."""

import random
import math
from .constants import (
    ROLE_QUEEN, ROLE_FORAGER, ROLE_DIGGER, ROLE_NURSE,
    STATE_IDLE, STATE_DIGGING_CHAMBER, STATE_LAYING_EGGS,
    STATE_LEAVING_COLONY, STATE_SEARCHING_SURFACE, STATE_RETURNING_WITH_FOOD,
    STATE_DEPOSITING_FOOD, STATE_CHOOSING_DIG_SITE, STATE_MOVING_TO_DIG,
    STATE_DIGGING, STATE_DEPOSITING_SOIL,
    STATE_CHECKING_BROOD, STATE_FETCHING_FOOD, STATE_FEEDING_LARVA,
    EGG_HATCH_TICKS, LARVA_GROW_TICKS, PUPA_DEVELOP_TICKS,
    QUEEN_EGG_INTERVAL, FOOD_PER_EGG,
    QUEEN_FOOD_CONSUMPTION, ADULT_FOOD_CONSUMPTION, LARVA_FOOD_CONSUMPTION,
    STARVATION_DELAY_TICKS, SURFACE_ROWS, GRID_WIDTH, GRID_HEIGHT,
    DIG_DIFFICULTY, SOIL_BEDROCK,
)
from .pathfinding import find_path, find_nearest_passable


class Brood:
    """Egg / Larva / Pupa — immobile colony members."""

    def __init__(self, x, y, stage="egg"):
        self.x = x
        self.y = y
        self.stage = stage  # "egg", "larva", "pupa"
        self.age = 0
        self.fed = True  # larvae need feeding

    def update(self):
        self.age += 1
        if self.stage == "egg" and self.age >= EGG_HATCH_TICKS:
            self.stage = "larva"
            self.age = 0
            self.fed = False
            return "hatched_to_larva"
        elif self.stage == "larva" and self.age >= LARVA_GROW_TICKS:
            if self.fed:
                self.stage = "pupa"
                self.age = 0
                return "pupated"
            # Unfed larva dies after growth time
            return "larva_died"
        elif self.stage == "pupa" and self.age >= PUPA_DEVELOP_TICKS:
            return "adult"
        return None


class Ant:
    """An adult ant with role-based behavior."""

    def __init__(self, x, y, role=ROLE_FORAGER):
        self.x = x
        self.y = y
        self.role = role
        self.state = STATE_IDLE
        self.alive = True
        self.carrying_food = False
        self.path = None
        self.path_index = 0
        self.target = None
        self.dig_progress = 0
        self.dig_target = None
        self.ticks_since_ate = 0
        self.starvation_counter = 0
        self.wander_dir = random.choice([-1, 1])
        self._move_cooldown = 0
        self._rng = random.Random()

    def update(self, world, pheromones, colony):
        """Run one tick of behavior for this ant."""
        if not self.alive:
            return

        self._move_cooldown = max(0, self._move_cooldown - 1)

        if self.role == ROLE_QUEEN:
            self._update_queen(world, colony)
        elif self.role == ROLE_FORAGER:
            self._update_forager(world, pheromones, colony)
        elif self.role == ROLE_DIGGER:
            self._update_digger(world, pheromones, colony)
        elif self.role == ROLE_NURSE:
            self._update_nurse(world, pheromones, colony)

    # ── Queen ────────────────────────────────────────────────

    def _update_queen(self, world, colony):
        if self.state == STATE_IDLE:
            self.state = STATE_LAYING_EGGS
        elif self.state == STATE_LAYING_EGGS:
            # Stay in royal chamber, lay eggs periodically
            if world.royal_chamber_pos:
                rx, ry = world.royal_chamber_pos
                # Move toward chamber center if not there
                if abs(self.x - rx) > 1 or abs(self.y - ry) > 1:
                    self._move_toward(rx, ry, world)

    # ── Forager ──────────────────────────────────────────────

    def _update_forager(self, world, pheromones, colony):
        if self.state == STATE_IDLE:
            self.state = STATE_LEAVING_COLONY

        elif self.state == STATE_LEAVING_COLONY:
            # Navigate to the surface
            if world.is_surface(self.y):
                self.state = STATE_SEARCHING_SURFACE
                self.target = None
                self.path = None
                pheromones.deposit("home", self.x, self.y)
            else:
                # Try to path to surface
                self._move_toward_surface(world, pheromones)
                pheromones.deposit("home", self.x, self.y)

        elif self.state == STATE_SEARCHING_SURFACE:
            # Wander on surface looking for food
            food = colony.find_nearest_food(self.x, self.y)
            if food is not None:
                fx, fy = food
                if abs(self.x - fx) <= 1 and abs(self.y - fy) <= 1:
                    colony.pickup_food(fx, fy)
                    self.carrying_food = True
                    self.path = None  # clear path for new destination
                    self.state = STATE_RETURNING_WITH_FOOD
                else:
                    self._move_toward(fx, fy, world)
            else:
                # Follow food pheromone or wander
                fdx, fdy, fval = pheromones.sense_direction("food", self.x, self.y)
                if fval > 1.0:
                    self._move_surface(fdx, world)
                else:
                    self._wander_surface(world)

        elif self.state == STATE_RETURNING_WITH_FOOD:
            pheromones.deposit("food", self.x, self.y, 8.0)
            # Navigate back to food chamber using direct pathfinding
            target = world.food_chamber_pos or world.royal_chamber_pos
            if target:
                fx, fy = target
                if abs(self.x - fx) <= 2 and abs(self.y - fy) <= 2:
                    self.state = STATE_DEPOSITING_FOOD
                else:
                    self._move_toward(fx, fy, world)

        elif self.state == STATE_DEPOSITING_FOOD:
            colony.food_stores += 1.0
            self.carrying_food = False
            self.path = None
            self.target = None
            self.state = STATE_LEAVING_COLONY

    # ── Digger ───────────────────────────────────────────────

    def _update_digger(self, world, pheromones, colony):
        if self.state == STATE_IDLE:
            self.state = STATE_CHOOSING_DIG_SITE

        elif self.state == STATE_CHOOSING_DIG_SITE:
            # Find a diggable cell adjacent to existing tunnels
            target = self._find_dig_target(world, pheromones)
            if target:
                self.dig_target = target
                self.state = STATE_MOVING_TO_DIG
            else:
                # Wander a bit
                self._wander_tunnels(world)

        elif self.state == STATE_MOVING_TO_DIG:
            if self.dig_target is None:
                self.state = STATE_CHOOSING_DIG_SITE
                return
            tx, ty = self.dig_target
            # Check if we're adjacent to the dig target
            if abs(self.x - tx) <= 1 and abs(self.y - ty) <= 1:
                self.state = STATE_DIGGING
                self.dig_progress = 0
            else:
                # Find passable cell adjacent to target
                adj = self._find_adjacent_passable(tx, ty, world)
                if adj:
                    self._move_toward(adj[0], adj[1], world)
                else:
                    self.state = STATE_CHOOSING_DIG_SITE

        elif self.state == STATE_DIGGING:
            if self.dig_target is None:
                self.state = STATE_CHOOSING_DIG_SITE
                return
            tx, ty = self.dig_target
            cost = world.get_dig_cost(tx, ty)
            self.dig_progress += 1
            pheromones.deposit("dig", tx, ty, 2.0)
            if self.dig_progress >= cost:
                world.dig_cell(tx, ty)
                self.dig_target = None
                self.dig_progress = 0
                # Small chance to continue digging in same direction
                self.state = STATE_CHOOSING_DIG_SITE

        elif self.state == STATE_DEPOSITING_SOIL:
            self.state = STATE_CHOOSING_DIG_SITE

    # ── Nurse ────────────────────────────────────────────────

    def _update_nurse(self, world, pheromones, colony):
        if self.state == STATE_IDLE:
            self.state = STATE_CHECKING_BROOD

        elif self.state == STATE_CHECKING_BROOD:
            # Find an unfed larva
            unfed = None
            for brood in colony.brood:
                if brood.stage == "larva" and not brood.fed:
                    unfed = brood
                    break
            if unfed:
                self.target = (unfed.x, unfed.y)
                if colony.food_stores >= LARVA_FOOD_CONSUMPTION * 20:
                    self.state = STATE_FETCHING_FOOD
                else:
                    # No food, wait
                    self._wander_tunnels(world)
            else:
                # No hungry larvae, wander brood area
                if world.brood_chamber_pos:
                    bx, by = world.brood_chamber_pos
                    if abs(self.x - bx) > 3 or abs(self.y - by) > 3:
                        self._move_toward(bx, by, world)
                    else:
                        self._wander_tunnels(world)
                else:
                    self._wander_tunnels(world)

        elif self.state == STATE_FETCHING_FOOD:
            # Go to food chamber
            if world.food_chamber_pos:
                fx, fy = world.food_chamber_pos
                if abs(self.x - fx) <= 2 and abs(self.y - fy) <= 2:
                    if colony.food_stores >= 1.0:
                        colony.food_stores -= 1.0
                        self.carrying_food = True
                        self.state = STATE_FEEDING_LARVA
                    else:
                        self.state = STATE_CHECKING_BROOD
                else:
                    self._move_toward(fx, fy, world)
            else:
                self.state = STATE_CHECKING_BROOD

        elif self.state == STATE_FEEDING_LARVA:
            if self.target:
                tx, ty = self.target
                if abs(self.x - tx) <= 1 and abs(self.y - ty) <= 1:
                    # Feed the larva
                    for brood in colony.brood:
                        if brood.x == tx and brood.y == ty and brood.stage == "larva":
                            brood.fed = True
                            break
                    self.carrying_food = False
                    self.target = None
                    self.state = STATE_CHECKING_BROOD
                else:
                    self._move_toward(tx, ty, world)
            else:
                self.state = STATE_CHECKING_BROOD

    # ── Movement helpers ─────────────────────────────────────

    def _move_toward(self, tx, ty, world):
        """Move one step toward target using A* pathfinding."""
        if self._move_cooldown > 0:
            return

        # If very close, use direct movement
        dist = abs(self.x - tx) + abs(self.y - ty)
        if dist <= 3:
            dx = 0 if tx == self.x else (1 if tx > self.x else -1)
            dy = 0 if ty == self.y else (1 if ty > self.y else -1)
            for attempt_dx, attempt_dy in [(dx, dy), (dx, 0), (0, dy)]:
                if attempt_dx == 0 and attempt_dy == 0:
                    continue
                nx, ny = self.x + attempt_dx, self.y + attempt_dy
                if world.is_passable(nx, ny):
                    self.x = nx
                    self.y = ny
                    self._move_cooldown = 1
                    return

        # Compute path if needed
        if self.path is None or self.path_index >= len(self.path):
            self.path = find_path(world, (self.x, self.y), (tx, ty))
            self.path_index = 1  # skip start position

        # Follow the path
        if self.path and self.path_index < len(self.path):
            nx, ny = self.path[self.path_index]
            # Check we're adjacent to the next step (might have drifted)
            if abs(self.x - nx) <= 1 and abs(self.y - ny) <= 1 and world.is_passable(nx, ny):
                self.x = nx
                self.y = ny
                self.path_index += 1
                self._move_cooldown = 1
            else:
                # Path is stale, recompute
                self.path = None
        else:
            # No path found — try random adjacent passable cell as last resort
            self._wander_tunnels(world)

    def _move_toward_surface(self, world, pheromones):
        """Move toward the surface using pathfinding."""
        if self._move_cooldown > 0:
            return
        # Use the entrance point (column where tunnel meets surface)
        surface_y = world.get_surface_y()
        # Pathfind to the entrance — use stored path if valid
        if self.target is None or self.target[1] >= SURFACE_ROWS:
            # Find a surface cell to target
            entrance = find_nearest_passable(world, self.x, surface_y)
            if entrance:
                self.target = entrance
        if self.target:
            self._move_toward(self.target[0], self.target[1], world)

    def _move_toward_target(self, tx, ty, world, pheromones, phero_type):
        """Move toward target, following pheromone if available."""
        if self._move_cooldown > 0:
            return
        pdx, pdy, pval = pheromones.sense_direction(phero_type, self.x, self.y)
        if pval > 1.0:
            nx, ny = self.x + pdx, self.y + pdy
            if world.is_passable(nx, ny):
                self.x = nx
                self.y = ny
                self._move_cooldown = 1
                return
        self._move_toward(tx, ty, world)

    def _move_surface(self, dx, world):
        """Move horizontally on the surface."""
        if self._move_cooldown > 0:
            return
        nx = self.x + dx
        ny = self.y
        if world.is_passable(nx, ny):
            self.x = nx
            self.y = ny
        elif world.is_passable(nx, ny - 1):
            self.x = nx
            self.y = ny - 1
        self._move_cooldown = 1

    def _wander_surface(self, world):
        """Randomly wander on the surface."""
        if self._move_cooldown > 0:
            return
        if self._rng.random() < 0.1:
            self.wander_dir *= -1
        self._move_surface(self.wander_dir, world)

    def _wander_tunnels(self, world):
        """Randomly wander through tunnels."""
        if self._move_cooldown > 0:
            return
        dirs = [(-1, 0), (1, 0), (0, -1), (0, 1)]
        self._rng.shuffle(dirs)
        for dx, dy in dirs:
            nx, ny = self.x + dx, self.y + dy
            if world.is_passable(nx, ny):
                self.x = nx
                self.y = ny
                self._move_cooldown = 1
                return

    def _find_dig_target(self, world, pheromones):
        """Find a diggable cell near existing tunnels."""
        # Check for dig pheromone first
        ddx, ddy, dval = pheromones.sense_direction("dig", self.x, self.y)

        # Look for diggable cells in a radius around the ant
        candidates = []
        search_radius = 8
        for dy in range(-search_radius, search_radius + 1):
            for dx in range(-search_radius, search_radius + 1):
                nx, ny = self.x + dx, self.y + dy
                if world.can_dig(nx, ny):
                    # Must be adjacent to a passable cell
                    has_adj_tunnel = False
                    for adx, ady in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
                        if world.is_passable(nx + adx, ny + ady):
                            has_adj_tunnel = True
                            break
                    if has_adj_tunnel:
                        dist = abs(dx) + abs(dy)
                        # Prefer digging downward and toward dig pheromone
                        score = dist - dy * 0.5
                        if dval > 0:
                            score -= (dx * ddx + dy * ddy) * 2
                        candidates.append((score, nx, ny))

        if candidates:
            candidates.sort()
            # Pick from top candidates with some randomness
            top = candidates[:min(5, len(candidates))]
            choice = self._rng.choice(top)
            return (choice[1], choice[2])
        return None

    def _find_adjacent_passable(self, tx, ty, world):
        """Find a passable cell adjacent to (tx, ty)."""
        for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            nx, ny = tx + dx, ty + dy
            if world.is_passable(nx, ny):
                return (nx, ny)
        return None
