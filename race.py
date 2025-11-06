import math
import pygame

# -----------------------------
# Config
# -----------------------------
WIDTH, HEIGHT = 1000, 700
FPS = 60

TRACK_BG = (20, 20, 24)
TRACK_EDGE = (80, 80, 90)
TRACK_ASPHALT = (35, 35, 40)
CAR_COLOR = (0, 180, 255)
AI_COLOR = (255, 120, 0)
TEXT_COLOR = (240, 240, 240)
CHECKPOINT_COLOR = (60, 200, 120)
NITRO_COLOR = (90, 220, 255)

MAX_SPEED = 7.5
ACCEL = 0.22
BRAKE = 0.35
FRICTION = 0.06
TURN_RATE = 3.0
DRIFT_FACTOR = 0.12
NITRO_BOOST = 4.0
NITRO_CAPACITY = 100
NITRO_RECHARGE = 0.3

LAPS_TO_WIN = 3

# -----------------------------
# Helpers
# -----------------------------
def clamp(v, lo, hi):
    return max(lo, min(hi, v))

def angle_to_vec(deg):
    rad = math.radians(deg)
    return math.cos(rad), math.sin(rad)

def vec_len(x, y):
    return math.hypot(x, y)

def rotate_point(px, py, cx, cy, angle_deg):
    ax = px - cx
    ay = py - cy
    rad = math.radians(angle_deg)
    rx = ax * math.cos(rad) - ay * math.sin(rad)
    ry = ax * math.sin(rad) + ay * math.cos(rad)
    return rx + cx, ry + cy

# -----------------------------
# Track
# -----------------------------
class Track:
    def __init__(self, surface):
        self.surface = surface
        self.inner, self.outer = self.build_oval()
        self.checkpoints = self.build_checkpoints()

    def build_oval(self):
        margin = 80
        outer_rect = pygame.Rect(margin, margin, WIDTH - 2 * margin, HEIGHT - 2 * margin)
        inner_rect = outer_rect.inflate(-250, -250)
        return inner_rect, outer_rect

    def build_checkpoints(self):
        cps = []
        for i in range(6):
            t = i / 6.0
            x = WIDTH * (0.5 + 0.35 * math.cos(2 * math.pi * t))
            y = HEIGHT * (0.5 + 0.28 * math.sin(2 * math.pi * t))
            rect = pygame.Rect(0, 0, 180, 10)
            rect.center = (x, y)
            angle = (i * 60) % 360
            cps.append((rect, angle))   # store rect + angle
        return cps

    def draw(self):
        self.surface.fill(TRACK_BG)
        pygame.draw.rect(self.surface, TRACK_EDGE, self.outer, border_radius=120)
        pygame.draw.rect(self.surface, TRACK_ASPHALT, self.outer.inflate(-18, -18), border_radius=110)
        pygame.draw.rect(self.surface, TRACK_BG, self.inner.inflate(18, 18), border_radius=100)
        pygame.draw.rect(self.surface, TRACK_EDGE, self.inner, border_radius=90)

        for i, (cp, angle) in enumerate(self.checkpoints):
            p1 = rotate_point(cp.left, cp.centery, cp.centerx, cp.centery, angle)
            p2 = rotate_point(cp.right, cp.centery, cp.centerx, cp.centery, angle)
            pygame.draw.line(self.surface,
                             CHECKPOINT_COLOR if i != 0 else (255, 255, 255),
                             p1, p2, 4)

    def is_on_asphalt(self, x, y):
        return self.outer.inflate(-18, -18).collidepoint(x, y) and not self.inner.inflate(18, 18).collidepoint(x, y)

    def checkpoint_hit(self, x, y):
        for i, (cp, angle) in enumerate(self.checkpoints):
            p1 = rotate_point(cp.left, cp.centery, cp.centerx, cp.centery, angle)
            p2 = rotate_point(cp.right, cp.centery, cp.centerx, cp.centery, angle)
            dx = p2[0] - p1[0]
            dy = p2[1] - p1[1]
            if dx == dy == 0:
                continue
            t = ((x - p1[0]) * dx + (y - p1[1]) * dy) / (dx * dx + dy * dy)
            t = clamp(t, 0, 1)
            cx = p1[0] + t * dx
            cy = p1[1] + t * dy
            d = vec_len(x - cx, y - cy)
            if d < 14:
                return i
        return None

# -----------------------------
# Car
# -----------------------------
class Car:
    def __init__(self, x, y, color):
        self.x = x
        self.y = y
        self.angle = -90
        self.vx = 0.0
        self.vy = 0.0
        self.speed = 0.0
        self.color = color
        self.nitro = NITRO_CAPACITY
        self.width = 26
        self.length = 46
        self.last_cp = 0
        self.lap = 0
        self.lap_time = 0.0
        self.best_lap = None

    def update(self, input_state, track: Track, dt):
        self.nitro = clamp(self.nitro + NITRO_RECHARGE * dt * FPS, 0, NITRO_CAPACITY)

        steer = 0
        if input_state['left']: steer -= 1
        if input_state['right']: steer += 1
        self.angle += steer * TURN_RATE * (0.6 + 0.4 * (self.speed / MAX_SPEED))

        ax = ay = 0.0
        if input_state['up']:
            ax, ay = angle_to_vec(self.angle)
            ax *= ACCEL
            ay *= ACCEL
        elif input_state['down']:
            ax, ay = angle_to_vec(self.angle)
            ax *= -BRAKE
            ay *= -BRAKE

        if input_state['nitro'] and self.nitro > 0:
            bx, by = angle_to_vec(self.angle)
            ax += bx * (NITRO_BOOST * 0.08)
            ay += by * (NITRO_BOOST * 0.08)
            self.nitro = clamp(self.nitro - 1.2, 0, NITRO_CAPACITY)

        self.vx += ax
        self.vy += ay

        fx, fy = angle_to_vec(self.angle + 90)
        lateral = (self.vx * fx + self.vy * fy)
        self.vx -= lateral * DRIFT_FACTOR
        self.vy -= lateral * DRIFT_FACTOR

        self.vx *= (1 - FRICTION)
        self.vy *= (1 - FRICTION)

        self.speed = vec_len(self.vx, self.vy)
        cap = MAX_SPEED + (NITRO_BOOST * 0.6 if input_state['nitro'] else 0)
        if self.speed > cap:
            scale = cap / self.speed
            self.vx *= scale
            self.vy *= scale

        self.x += self.vx * dt * FPS
        self.y += self.vy * dt * FPS

        if not track.is_on_asphalt(self.x, self.y):
            self.vx *= 0.90
            self.vy *= 0.90

        cp = track.checkpoint_hit(self.x, self.y)
        if cp is not None:
            if cp == (self.last_cp + 1) % len(track.checkpoints):
                self.last_cp = cp
                if cp == 0:
                    self.lap += 1
                    if self.best_lap is None or self.lap_time < self.best_lap:
                        self.best_lap = self.lap_time
                    self.lap_time = 0.0

        self.lap_time += dt

    def rect_points(self):
        half_w = self.width / 2
        half_l = self.length / 2
        corners = [(-half_l, -half_w), (-half_l, half_w), (half_l, half_w), (half_l, -half_w)]
        pts = []
        for dx, dy in corners:
            pts.append(rotate_point(self.x + dx, self.y + dy, self.x, self.y, self.angle))
        return pts

    def draw(self, surface):
        pts = self.rect_points()
        pygame.draw.polygon(surface, self.color, pts)
        fx, fy = angle_to_vec(self.angle)
        nose = (self.x + fx * (self.length / 2), self.y + fy * (self.lengthimport math
import pygame

# -----------------------------
# Config
# -----------------------------
WIDTH, HEIGHT = 1000, 700
FPS = 60

TRACK_BG = (20, 20, 24)
TRACK_EDGE = (80, 80, 90)
TRACK_ASPHALT = (35, 35, 40)
CAR_COLOR = (0, 180, 255)
AI_COLOR = (255, 120, 0)
TEXT_COLOR = (240, 240, 240)
CHECKPOINT_COLOR = (60, 200, 120)
NITRO_COLOR = (90, 220, 255)

MAX_SPEED = 7.5
ACCEL = 0.22
BRAKE = 0.35
FRICTION = 0.06
TURN_RATE = 3.0
DRIFT_FACTOR = 0.12
NITRO_BOOST = 4.0
NITRO_CAPACITY = 100
NITRO_RECHARGE = 0.3

LAPS_TO_WIN = 3

# -----------------------------
# Helpers
# -----------------------------
def clamp(v, lo, hi):
    return max(lo, min(hi, v))

def angle_to_vec(deg):
    rad = math.radians(deg)
    return math.cos(rad), math.sin(rad)

def vec_len(x, y):
    return math.hypot(x, y)

def rotate_point(px, py, cx, cy, angle_deg):
    ax = px - cx
    ay = py - cy
    rad = math.radians(angle_deg)
    rx = ax * math.cos(rad) - ay * math.sin(rad)
    ry = ax * math.sin(rad) + ay * math.cos(rad)
    return rx + cx, ry + cy

# -----------------------------
# Track
# -----------------------------
class Track:
    def __init__(self, surface):
        self.surface = surface
        self.inner, self.outer = self.build_oval()
        self.checkpoints = self.build_checkpoints()

    def build_oval(self):
        margin = 80
        outer_rect = pygame.Rect(margin, margin, WIDTH - 2 * margin, HEIGHT - 2 * margin)
        inner_rect = outer_rect.inflate(-250, -250)
        return inner_rect, outer_rect

    def build_checkpoints(self):
        cps = []
        for i in range(6):
            t = i / 6.0
            x = WIDTH * (0.5 + 0.35 * math.cos(2 * math.pi * t))
            y = HEIGHT * (0.5 + 0.28 * math.sin(2 * math.pi * t))
            rect = pygame.Rect(0, 0, 180, 10)
            rect.center = (x, y)
            angle = (i * 60) % 360
            cps.append((rect, angle))   # store rect + angle
        return cps

    def draw(self):
        self.surface.fill(TRACK_BG)
        pygame.draw.rect(self.surface, TRACK_EDGE, self.outer, border_radius=120)
        pygame.draw.rect(self.surface, TRACK_ASPHALT, self.outer.inflate(-18, -18), border_radius=110)
        pygame.draw.rect(self.surface, TRACK_BG, self.inner.inflate(18, 18), border_radius=100)
        pygame.draw.rect(self.surface, TRACK_EDGE, self.inner, border_radius=90)

        for i, (cp, angle) in enumerate(self.checkpoints):
            p1 = rotate_point(cp.left, cp.centery, cp.centerx, cp.centery, angle)
            p2 = rotate_point(cp.right, cp.centery, cp.centerx, cp.centery, angle)
            pygame.draw.line(self.surface,
                             CHECKPOINT_COLOR if i != 0 else (255, 255, 255),
                             p1, p2, 4)

    def is_on_asphalt(self, x, y):
        return self.outer.inflate(-18, -18).collidepoint(x, y) and not self.inner.inflate(18, 18).collidepoint(x, y)

    def checkpoint_hit(self, x, y):
        for i, (cp, angle) in enumerate(self.checkpoints):
            p1 = rotate_point(cp.left, cp.centery, cp.centerx, cp.centery, angle)
            p2 = rotate_point(cp.right, cp.centery, cp.centerx, cp.centery, angle)
            dx = p2[0] - p1[0]
            dy = p2[1] - p1[1]
            if dx == dy == 0:
                continue
            t = ((x - p1[0]) * dx + (y - p1[1]) * dy) / (dx * dx + dy * dy)
            t = clamp(t, 0, 1)
            cx = p1[0] + t * dx
            cy = p1[1] + t * dy
            d = vec_len(x - cx, y - cy)
            if d < 14:
                return i
        return None

# -----------------------------
# Car
# -----------------------------
class Car:
    def __init__(self, x, y, color):
        self.x = x
        self.y = y
        self.angle = -90
        self.vx = 0.0
        self.vy = 0.0
        self.speed = 0.0
        self.color = color
        self.nitro = NITRO_CAPACITY
        self.width = 26
        self.length = 46
        self.last_cp = 0
        self.lap = 0
        self.lap_time = 0.0
        self.best_lap = None

    def update(self, input_state, track: Track, dt):
        self.nitro = clamp(self.nitro + NITRO_RECHARGE * dt * FPS, 0, NITRO_CAPACITY)

        steer = 0
        if input_state['left']: steer -= 1
        if input_state['right']: steer += 1
        self.angle += steer * TURN_RATE * (0.6 + 0.4 * (self.speed / MAX_SPEED))

        ax = ay = 0.0
        if input_state['up']:
            ax, ay = angle_to_vec(self.angle)
            ax *= ACCEL
            ay *= ACCEL
        elif input_state['down']:
            ax, ay = angle_to_vec(self.angle)
            ax *= -BRAKE
            ay *= -BRAKE

        if input_state['nitro'] and self.nitro > 0:
            bx, by = angle_to_vec(self.angle)
            ax += bx * (NITRO_BOOST * 0.08)
            ay += by * (NITRO_BOOST * 0.08)
            self.nitro = clamp(self.nitro - 1.2, 0, NITRO_CAPACITY)

        self.vx += ax
        self.vy += ay

        fx, fy = angle_to_vec(self.angle + 90)
        lateral = (self.vx * fx + self.vy * fy)
        self.vx -= lateral * DRIFT_FACTOR
        self.vy -= lateral * DRIFT_FACTOR

        self.vx *= (1 - FRICTION)
        self.vy *= (1 - FRICTION)

        self.speed = vec_len(self.vx, self.vy)
        cap = MAX_SPEED + (NITRO_BOOST * 0.6 if input_state['nitro'] else 0)
        if self.speed > cap:
            scale = cap / self.speed
            self.vx *= scale
            self.vy *= scale

        self.x += self.vx * dt * FPS
        self.y += self.vy * dt * FPS

        if not track.is_on_asphalt(self.x, self.y):
            self.vx *= 0.90
            self.vy *= 0.90

        cp = track.checkpoint_hit(self.x, self.y)
        if cp is not None:
            if cp == (self.last_cp + 1) % len(track.checkpoints):
                self.last_cp = cp
                if cp == 0:
                    self.lap += 1
                    if self.best_lap is None or self.lap_time < self.best_lap:
                        self.best_lap = self.lap_time
                    self.lap_time = 0.0

        self.lap_time += dt

    def rect_points(self):
        half_w = self.width / 2
        half_l = self.length / 2
        corners = [(-half_l, -half_w), (-half_l, half_w), (half_l, half_w), (half_l, -half_w)]
        pts = []
        for dx, dy in corners:
            pts.append(rotate_point(self.x + dx, self.y + dy, self.x, self.y, self.angle))
        return pts

    def draw(self, surface):
        pts = self.rect_points()
        pygame.draw.polygon(surface, self.color, pts)
        fx, fy = angle_to_vec(self.angle)
        nose = (self.x + fx * (self.length / 2), self.y + fy * (self.length