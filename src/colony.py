"""Colony management — ants, brood, food, role assignment."""

import random
from .constants import (
    ROLE_QUEEN, ROLE_FORAGER, ROLE_DIGGER, ROLE_NURSE,
    STATE_LAYING_EGGS, QUEEN_EGG_INTERVAL, FOOD_PER_EGG,
    QUEEN_FOOD_CONSUMPTION, ADULT_FOOD_CONSUMPTION, LARVA_FOOD_CONSUMPTION,
    STARVATION_DELAY_TICKS, MAX_COLONY_SIZE, SURFACE_ROWS,
)
from .ant import Ant, Brood


class FoodItem:
    """A food item on the surface."""

    def __init__(self, x, y, amount=10.0):
        self.x = x
        self.y = y
        self.amount = amount
        self.color_index = random.randint(0, 2)


class Colony:
    """Manages all ants, brood, food, and colony-level logic."""

    def __init__(self):
        self.queen = None
        self.ants = []  # adult workers
        self.brood = []  # eggs, larvae, pupae
        self.surface_food = []  # FoodItem list
        self.food_stores = 50.0  # starting food (queen needs to survive until first workers)
        self.colony_age = 0
        self.egg_timer = 0
        self.total_ants_born = 0
        self.queen_placed = False
        self._rng = random.Random()

    @property
    def total_adults(self):
        return len(self.ants) + (1 if self.queen else 0)

    @property
    def worker_count(self):
        return len(self.ants)

    def count_by_role(self):
        counts = {ROLE_FORAGER: 0, ROLE_DIGGER: 0, ROLE_NURSE: 0}
        for ant in self.ants:
            if ant.role in counts:
                counts[ant.role] += 1
        return counts

    def count_brood(self):
        eggs = sum(1 for b in self.brood if b.stage == "egg")
        larvae = sum(1 for b in self.brood if b.stage == "larva")
        pupae = sum(1 for b in self.brood if b.stage == "pupa")
        return eggs, larvae, pupae

    def place_queen(self, x, world):
        """Place the queen and set up the initial colony."""
        chamber_pos = world.setup_colony(x)
        self.queen = Ant(chamber_pos[0], chamber_pos[1], ROLE_QUEEN)
        self.queen.state = STATE_LAYING_EGGS
        self.queen_placed = True
        return chamber_pos

    def update(self, world, pheromones):
        """Run one simulation tick."""
        self.colony_age += 1

        if not self.queen_placed:
            return

        # ── Queen logic ─────────────────────
        if self.queen and self.queen.alive:
            self.queen.update(world, pheromones, self)
            self._queen_eat_and_lay(world)

        # ── Worker updates ──────────────────
        for ant in self.ants:
            if ant.alive:
                ant.update(world, pheromones, self)

        # ── Auto-feed larvae if no nurses available ──
        nurse_count = sum(1 for a in self.ants if a.role == ROLE_NURSE)
        for brood in self.brood:
            if brood.stage == "larva" and not brood.fed:
                # If few/no nurses, auto-feed from food stores (queen tends them)
                if nurse_count < 2 and self.food_stores >= 1.0:
                    brood.fed = True

        # ── Brood updates ───────────────────
        new_adults = []
        dead_brood = []
        for brood in self.brood:
            result = brood.update()
            if result == "adult":
                new_adults.append(brood)
            elif result == "larva_died":
                dead_brood.append(brood)

        for brood in dead_brood:
            self.brood.remove(brood)

        for brood in new_adults:
            self.brood.remove(brood)
            if len(self.ants) < MAX_COLONY_SIZE:
                role = self._assign_role()
                ant = Ant(brood.x, brood.y, role)
                self.ants.append(ant)
                self.total_ants_born += 1

        # ── Food consumption ────────────────
        self._consume_food()

        # ── Role reassignment ───────────────
        if self.colony_age % 100 == 0:  # every 5 seconds
            self._rebalance_roles()

        # ── Clean up dead ants ──────────────
        self.ants = [a for a in self.ants if a.alive]
        if self.queen and not self.queen.alive:
            self.queen = None

    def _queen_eat_and_lay(self, world):
        """Queen eats and lays eggs."""
        if self.food_stores > 0:
            self.food_stores -= QUEEN_FOOD_CONSUMPTION
            self.queen.starvation_counter = 0
        else:
            self.queen.starvation_counter += 1
            if self.queen.starvation_counter > STARVATION_DELAY_TICKS:
                self.queen.alive = False
                return

        # Lay eggs
        self.egg_timer += 1
        egg_interval = max(QUEEN_EGG_INTERVAL // 3,
                           int(QUEEN_EGG_INTERVAL / (1 + self.food_stores * 0.05)))
        if (self.egg_timer >= egg_interval
                and self.food_stores >= FOOD_PER_EGG
                and self.total_adults + len(self.brood) < MAX_COLONY_SIZE):
            self.food_stores -= FOOD_PER_EGG
            self.egg_timer = 0
            # Place egg in brood chamber
            if world.brood_chamber_pos:
                bx, by = world.brood_chamber_pos
            else:
                bx, by = self.queen.x, self.queen.y
            ox = self._rng.randint(-2, 2)
            oy = self._rng.randint(-2, 2)
            egg = Brood(bx + ox, by + oy, "egg")
            self.brood.append(egg)

    def _consume_food(self):
        """All ants consume food passively."""
        for ant in self.ants:
            if self.food_stores > 0:
                self.food_stores -= ADULT_FOOD_CONSUMPTION
                ant.starvation_counter = 0
            else:
                ant.starvation_counter += 1
                if ant.starvation_counter > STARVATION_DELAY_TICKS:
                    ant.alive = False

        for brood in self.brood:
            if brood.stage == "larva" and self.food_stores > 0:
                self.food_stores -= LARVA_FOOD_CONSUMPTION

        self.food_stores = max(0, self.food_stores)

    def _assign_role(self):
        """Assign a role to a new adult ant based on colony needs."""
        n = self.worker_count
        counts = self.count_by_role()
        eggs, larvae, pupae = self.count_brood()

        if n < 5:
            # Small colony: alternate forager/digger
            return ROLE_FORAGER if counts[ROLE_FORAGER] <= counts[ROLE_DIGGER] else ROLE_DIGGER

        # Dynamic assignment
        forager_ratio = counts[ROLE_FORAGER] / max(1, n)
        digger_ratio = counts[ROLE_DIGGER] / max(1, n)
        nurse_ratio = counts[ROLE_NURSE] / max(1, n)

        # Target ratios adjust based on needs
        food_need = 0.4 if self.food_stores < 10 else 0.3
        brood_need = 0.3 if (larvae + eggs) > 3 else 0.15
        dig_need = 1.0 - food_need - brood_need

        if forager_ratio < food_need:
            return ROLE_FORAGER
        if nurse_ratio < brood_need and (larvae + eggs) > 0:
            return ROLE_NURSE
        if digger_ratio < dig_need:
            return ROLE_DIGGER
        return ROLE_FORAGER

    def _rebalance_roles(self):
        """Periodically reassign some ants based on colony needs."""
        if len(self.ants) < 5:
            return

        counts = self.count_by_role()
        eggs, larvae, pupae = self.count_brood()
        n = self.worker_count

        # If food is critically low, convert some diggers/nurses to foragers
        if self.food_stores < 3 and counts[ROLE_FORAGER] < n * 0.5:
            for ant in self.ants:
                if ant.role == ROLE_DIGGER and counts[ROLE_FORAGER] < n * 0.5:
                    ant.role = ROLE_FORAGER
                    ant.state = "idle"
                    ant.path = None
                    counts[ROLE_DIGGER] -= 1
                    counts[ROLE_FORAGER] += 1

        # If no brood, don't need nurses
        if (larvae + eggs) == 0 and counts[ROLE_NURSE] > 0:
            for ant in self.ants:
                if ant.role == ROLE_NURSE:
                    ant.role = ROLE_FORAGER if self.food_stores < 10 else ROLE_DIGGER
                    ant.state = "idle"
                    ant.path = None

    def drop_food(self, x, y):
        """Player drops food on the surface."""
        if y < SURFACE_ROWS:
            self.surface_food.append(FoodItem(x, y))

    def find_nearest_food(self, x, y):
        """Find the nearest surface food item."""
        best_dist = float('inf')
        best = None
        for food in self.surface_food:
            dist = abs(food.x - x) + abs(food.y - y)
            if dist < best_dist:
                best_dist = dist
                best = food
        if best and best_dist < 100:
            return (best.x, best.y)
        return None

    def pickup_food(self, x, y):
        """Remove a food item from the surface."""
        for food in self.surface_food:
            if abs(food.x - x) <= 1 and abs(food.y - y) <= 1:
                food.amount -= 1
                if food.amount <= 0:
                    self.surface_food.remove(food)
                return True
        return False
