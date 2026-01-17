import math
import pygame
from pygame.locals import *

pygame.init()
WIDTH, HEIGHT = 1280, 720
screen = pygame.display.set_mode((WIDTH, HEIGHT))
clock = pygame.time.Clock()
FONT = pygame.font.SysFont("consolas", 18)

G = 6.67430e-11  # gravitational constant

# ---------- DATA CLASSES ----------

class Planet:
    def __init__(self, name, radius, mass, atmosphere_height, color):
        self.name = name
        self.radius = radius          # meters
        self.mass = mass              # kg
        self.atmosphere_height = atmosphere_height  # meters
        self.color = color
        self.flags = []

class Rocket:
    def __init__(self, name, dry_mass, fuel_mass, thrust, area, cd):
        self.name = name
        self.x = 0.0
        self.y = 10.0                 # altitude above surface (m)
        self.vx = 0.0
        self.vy = 0.0
        self.angle = 90.0             # degrees, 90 = straight up

        self.dry_mass = dry_mass
        self.fuel_mass = fuel_mass
        self.max_fuel_mass = fuel_mass
        self.thrust = thrust          # N
        self.area = area              # m^2 (cross-section)
        self.cd = cd                  # drag coefficient

        self.heat = 0.0
        self.max_heat = 1500.0
        self.science_points = 0

    @property
    def mass(self):
        return self.dry_mass + self.fuel_mass

    @property
    def speed(self):
        return math.hypot(self.vx, self.vy)

    @property
    def bank_angle(self):
        return abs(self.angle - 90.0)

class Task:
    def __init__(self, name, description, reward):
        self.name = name
        self.description = description
        self.reward = reward
        self.completed = False

class WarningManager:
    def __init__(self):
        self.active = []

    def trigger(self, msg):
        if msg not in self.active:
            self.active.append(msg)
            print("WARNING:", msg)

    def clear(self):
        self.active.clear()

    def check(self, rocket, planet):
        self.clear()
        if rocket.bank_angle > 60:
            self.trigger("BANK ANGLE")
        if rocket.vy < -100 and rocket.y < 5000:
            self.trigger("PULL UP")
        if rocket.heat > rocket.max_heat * 0.8:
            self.trigger("HEAT WARNING")
        if rocket.fuel_mass < rocket.max_fuel_mass * 0.1:
            self.trigger("FUEL LOW")

# ---------- PLANETS & ROCKETS ----------

planets = [
    Planet("Mercury", 2.44e6, 3.30e23, 0,       (120, 120, 120)),
    Planet("Venus",   6.05e6, 4.87e24, 2.5e5,   (200, 180, 120)),
    Planet("Earth",   6.37e6, 5.97e24, 8.0e4,   (80, 160, 255)),
    Planet("Mars",    3.39e6, 6.42e23, 1.1e4,   (200, 80, 50)),
    Planet("Jupiter", 6.99e7, 1.90e27, 3.0e5,   (200, 160, 120)),
    Planet("Saturn",  5.82e7, 5.68e26, 2.5e5,   (210, 190, 140)),
    Planet("Uranus",  2.54e7, 8.68e25, 1.5e5,   (150, 200, 220)),
    Planet("Neptune", 2.46e7, 1.02e26, 1.5e5,   (80, 120, 220)),
]

rocket_presets = [
    ("Light",  8000.0, 12000.0,  3.0e5,  5.0, 0.4),
    ("Medium", 20000.0, 30000.0, 8.0e5,  8.0, 0.4),
    ("Heavy",  60000.0, 90000.0, 2.5e6, 12.0, 0.5),
]

def make_rocket(idx):
    name, dry, fuel, thrust, area, cd = rocket_presets[idx]
    return Rocket(name, dry, fuel, thrust, area, cd)

current_planet_index = 2  # Earth
current_rocket_index = 1  # Medium
planet = planets[current_planet_index]
rocket = make_rocket(current_rocket_index)
warnings = WarningManager()

missions = [
    Task("Reach 10 km", "Climb to 10,000 m altitude.", {"science": 10}),
    Task("Reach space", "Climb above atmosphere height.", {"science": 50}),
    Task("Soft landing", "Land back on the surface with low speed.", {"science": 30}),
]

# ---------- PHYSICS HELPERS ----------

def gravity_accel(planet, altitude):
    r = planet.radius + altitude
    return G * planet.mass / (r * r)

def atmosphere_density(planet, altitude):
    if planet.atmosphere_height <= 0 or altitude > planet.atmosphere_height:
        return 0.0
    h = planet.atmosphere_height
    rho0 = 1.2  # surface density approx
    return rho0 * math.exp(-altitude / (h / 5.0))

def update_heat(rocket, planet, dt):
    dens = atmosphere_density(planet, rocket.y)
    rocket.heat += dens * rocket.speed**3 * 1e-7 * dt
    rocket.heat -= 10.0 * dt
    rocket.heat = max(0.0, rocket.heat)

def apply_thrust(rocket, dt, thrusting):
    if thrusting and rocket.fuel_mass > 0:
        ax = math.cos(math.radians(rocket.angle)) * rocket.thrust / rocket.mass
        ay = -math.sin(math.radians(rocket.angle)) * rocket.thrust / rocket.mass
        rocket.vx += ax * dt
        rocket.vy += ay * dt
        mass_flow = rocket.thrust / (300 * 9.81)  # rough ISP=300s
        rocket.fuel_mass -= mass_flow * dt
        rocket.fuel_mass = max(rocket.fuel_mass, 0)

def apply_gravity(rocket, planet, dt):
    g = gravity_accel(planet, rocket.y)
    rocket.vy += g * dt

def apply_drag(rocket, planet, dt):
    dens = atmosphere_density(planet, rocket.y)
    if dens <= 0 or rocket.speed == 0:
        return
    drag = 0.5 * dens * rocket.speed**2 * rocket.cd * rocket.area
    ax = -drag * (rocket.vx / rocket.speed) / rocket.mass
    ay = -drag * (rocket.vy / rocket.speed) / rocket.mass
    rocket.vx += ax * dt
    rocket.vy += ay * dt

def update_position(rocket, dt):
    rocket.x += rocket.vx * dt
    rocket.y += rocket.vy * dt
    if rocket.y < 0:
        rocket.y = 0
        rocket.vy = 0

def check_missions(rocket, missions, planet):
    for m in missions:
        if m.completed:
            continue
        if m.name == "Reach 10 km" and rocket.y >= 10000:
            m.completed = True
            rocket.science_points += m.reward["science"]
        if m.name == "Reach space" and rocket.y >= planet.atmosphere_height and planet.atmosphere_height > 0:
            m.completed = True
            rocket.science_points += m.reward["science"]
        if m.name == "Soft landing" and rocket.y == 0 and abs(rocket.vy) < 5:
            m.completed = True
            rocket.science_points += m.reward["science"]

# ---------- RENDERING ----------

def draw_text(surface, text, x, y, color=(255, 255, 255)):
    img = FONT.render(text, True, color)
    surface.blit(img, (x, y))

def world_to_screen(y):
    scale = 1000.0  # 1000 m per pixel
    sy = HEIGHT - int(y / scale)
    return WIDTH // 2, sy

def draw_scene(screen, rocket, planet, warnings, missions):
    screen.fill((0, 0, 0))

    pygame.draw.rect(screen, planet.color, (0, HEIGHT - 40, WIDTH, 40))

    rx, ry = world_to_screen(rocket.y)
    color = (200, 200, 200)
    if rocket.heat > rocket.max_heat * 0.7:
        color = (255, 150, 50)
    if rocket.heat > rocket.max_heat * 0.9:
        color = (255, 80, 0)
    pygame.draw.rect(screen, color, (rx - 5, ry - 20, 10, 40))

    draw_text(screen, f"PLANET: {planet.name}", 10, 10)
    draw_text(screen, f"ROCKET: {rocket.name}", 10, 30)
    draw_text(screen, f"ALT: {int(rocket.y)} m", 10, 50)
    draw_text(screen, f"VEL: {int(rocket.speed)} m/s", 10, 70)
    draw_text(screen, f"FUEL: {int(rocket.fuel_mass)} kg", 10, 90)
    draw_text(screen, f"HEAT: {int(rocket.heat)}/{int(rocket.max_heat)}", 10, 110)
    draw_text(screen, f"SCIENCE: {rocket.science_points}", 10, 130)
    draw_text(screen, f"ANGLE: {int(rocket.angle)}°", 10, 150)

    y = 190
    draw_text(screen, "MISSIONS:", 10, y)
    y += 20
    for m in missions:
        status = "DONE" if m.completed else "ACTIVE"
        draw_text(screen, f"- {m.name} [{status}]", 10, y)
        y += 20

    y = HEIGHT - 120
    for w in warnings.active:
        draw_text(screen, w, 10, y, (255, 80, 80))
        y += 20

    draw_text(screen, "1-8: planet | Z/X: rocket | ↑: thrust | ←/→: rotate | ESC: quit", 10, HEIGHT - 20)

    pygame.display.flip()

# ---------- MAIN LOOP ----------

running = True
while running:
    dt = clock.tick(60) / 1000.0

    thrusting = False
    for event in pygame.event.get():
        if event.type == QUIT:
            running = False
        if event.type == KEYDOWN:
            if K_1 <= event.key <= K_8:
                current_planet_index = event.key - K_1
                planet = planets[current_planet_index]
                rocket = make_rocket(current_rocket_index)
                missions = [
                    Task("Reach 10 km", "Climb to 10,000 m altitude.", {"science": 10}),
                    Task("Reach space", "Climb above atmosphere height.", {"science": 50}),
                    Task("Soft landing", "Land back on the surface with low speed.", {"science": 30}),
                ]
            if event.key == K_z:
                current_rocket_index = (current_rocket_index - 1) % len(rocket_presets)
                rocket = make_rocket(current_rocket_index)
            if event.key == K_x:
                current_rocket_index = (current_rocket_index + 1) % len(rocket_presets)
                rocket = make_rocket(current_rocket_index)

    keys = pygame.key.get_pressed()
    if keys[K_ESCAPE]:
        running = False
    if keys[K_UP]:
        thrusting = True
    if keys[K_LEFT]:
        rocket.angle += 60 * dt
    if keys[K_RIGHT]:
        rocket.angle -= 60 * dt

    apply_thrust(rocket, dt, thrusting)
    apply_gravity(rocket, planet, dt)
    apply_drag(rocket, planet, dt)
    update_heat(rocket, planet, dt)
    update_position(rocket, dt)

    if rocket.heat >= rocket.max_heat:
        rocket = make_rocket(current_rocket_index)

    check_missions(rocket, missions, planet)
    warnings.check(rocket, planet)

    draw_scene(screen, rocket, planet, warnings, missions)

pygame.quit()
