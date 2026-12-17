"""
MINI PUBG 3D — прототип Battle Royale от третьего лица.
Требуется Python 3.10+.
Установка: pip install ursina
Запуск: python mini_pubg_3d.py

Управление:
WASD — движение, мышь — камера/прицел, ЛКМ — стрельба
Shift — бег, R — перезарядка, E — подобрать предмет / сесть в машину
1–5 — смена оружия, Esc — освободить/захватить мышь
"""

from ursina import *
from ursina.prefabs.health_bar import HealthBar
import random
import math

app = Ursina()
window.title = "Mini PUBG 3D — Battle Royale"
window.borderless = False
window.exit_button.visible = True
window.fps_counter.enabled = True
window.color = color.rgb(105, 160, 190)

# ---------- Игровые настройки ----------
MAP_SIZE = 180
BOT_COUNT = 50
WEAPONS = [
    {"name": "Пистолет", "damage": 20, "rate": .28, "mag": 15, "reserve": 60, "spread": 1.5},
    {"name": "AK-47", "damage": 28, "rate": .12, "mag": 30, "reserve": 120, "spread": 2.8},
    {"name": "M416", "damage": 24, "rate": .09, "mag": 30, "reserve": 150, "spread": 2.0},
    {"name": "Дробовик", "damage": 13, "rate": .65, "mag": 6, "reserve": 36, "spread": 8.0, "pellets": 7},
    {"name": "AWM", "damage": 90, "rate": 1.0, "mag": 5, "reserve": 25, "spread": .4},
]

ground = Entity(model="plane", scale=(MAP_SIZE, 1, MAP_SIZE),
                texture="white_cube", texture_scale=(45, 45),
                color=color.rgb(83, 135, 75), collider="box")
Sky()
sun = DirectionalLight()
sun.look_at(Vec3(1, -2, -1))
AmbientLight(color=color.rgba(125, 125, 125, 0.6))

# ---------- Мир ----------
obstacles = []
for _ in range(65):
    x, z = random.uniform(-MAP_SIZE/2+8, MAP_SIZE/2-8), random.uniform(-MAP_SIZE/2+8, MAP_SIZE/2-8)
    if abs(x) < 9 or abs(z) < 9:
        continue
    if random.random() < .48:
        w, h, d = random.uniform(5, 10), random.uniform(3, 6), random.uniform(5, 10)
        house = Entity(model="cube", position=(x, h/2, z), scale=(w, h, d),
                       color=color.rgb(155, 119, 82), collider="box")
        roof = Entity(model="cube", position=(x, h+0.5, z), scale=(w+1, 1, d+1),
                      color=color.rgb(105, 55, 48))
        obstacles.append(house)
    else:
        trunk = Entity(model="cylinder", position=(x, 1.4, z), scale=(.7, 2.8, .7),
                       color=color.rgb(100, 65, 35), collider="box")
        leaves = Entity(model="sphere", position=(x, 3.5, z), scale=(3.2, 3.5, 3.2),
                        color=color.rgb(38, 105, 45))
        obstacles.append(trunk)

# Дороги крестом
Entity(model="cube", position=(0, .025, 0), scale=(8, .05, MAP_SIZE),
       color=color.rgb(75, 75, 70))
Entity(model="cube", position=(0, .03, 0), scale=(MAP_SIZE, .05, 8),
       color=color.rgb(75, 75, 70))

# ---------- Игрок ----------
player = Entity(model="cube", color=color.rgb(55, 165, 85),
                scale=(.9, 1.8, .7), position=(0, .9, 0), collider="box")
player_head = Entity(parent=player, model="sphere", color=color.rgb(210, 170, 135),
                     scale=(.58, .58, .58), y=.72)
player.hp = 100
player.armor = 0
player.kills = 0
player.speed = 7
player.weapon_index = 0
player.inventory = {0: [15, 60]}
player.fire_timer = 0
player.reload_timer = 0
player.in_car = None
player.alive = True

camera.position = (0, 8, -13)
camera.rotation_x = 25
camera.parent = player
camera.position = (0, 7, -13)
camera.rotation = (25, 0, 0)
mouse.locked = True
mouse.visible = False

# Прицел
crosshair = Text("+", parent=camera.ui, origin=(0, 0), scale=1.8, color=color.white)
hud = Text("", parent=camera.ui, position=(-.86, .46), scale=1.0, background=True)
help_text = Text("WASD: движение | Мышь: обзор | ЛКМ: огонь | Shift: бег | R: перезарядка | E: предмет/машина",
                 parent=camera.ui, position=(-.86, -.47), scale=.72, background=True)
message = Text("", parent=camera.ui, origin=(0, 0), y=.32, scale=1.4, color=color.yellow)

# Android touch state: left virtual joystick, right-side camera swipe and fire.
touch_move_x = 0.0
touch_move_z = 0.0
touch_look_enabled = False
touch_fire_held = False
joystick_center = Vec2(-.66, -.28)
joystick_radius = .17

# ---------- Зона ----------
zone_radius = 85
zone_target = 12
zone_ring = Entity(model="circle", position=(0, .12, 0), rotation_x=90,
                   scale=zone_radius*2, color=color.rgba(220, 55, 55, 80),
                   wireframe=True)
zone_tick = 0

# ---------- Классы ----------
class Bot:
    def __init__(self):
        while True:
            x, z = random.uniform(-MAP_SIZE/2+5, MAP_SIZE/2-5), random.uniform(-MAP_SIZE/2+5, MAP_SIZE/2-5)
            if distance(Vec3(x, 0, z), player.position) > 28:
                break
        self.entity = Entity(model="cube", color=color.rgb(190, 55, 55),
                             scale=(.85, 1.7, .7), position=(x, .85, z), collider="box")
        self.head = Entity(parent=self.entity, model="sphere", color=color.rgb(190, 145, 115),
                           scale=.55, y=.7)
        self.hp = 75
        self.cooldown = random.uniform(.5, 2)
        self.alive = True
        self.speed = random.uniform(2.2, 3.2)
        self.health_bar = Entity(parent=self.entity, model="cube", color=color.red,
                                 scale=(1, .07, .04), y=1.2, billboard=True)

    def hurt(self, amount):
        if not self.alive:
            return
        self.hp -= amount
        self.health_bar.scale_x = max(.02, self.hp/75)
        if self.hp <= 0:
            self.alive = False
            destroy(self.entity)
            player.kills += 1

    def update(self):
        if not self.alive or not player.alive:
            return
        target = player.position
        direction = Vec3(target.x-self.entity.x, 0, target.z-self.entity.z)
        d = direction.length()
        if d > .01:
            self.entity.rotation_y = math.degrees(math.atan2(direction.x, direction.z))
        if d > 13:
            self.entity.position += direction.normalized() * self.speed * time.dt
        elif d < 8:
            self.entity.position -= direction.normalized() * self.speed * .5 * time.dt
        self.cooldown -= time.dt
        if d < 34 and self.cooldown <= 0:
            self.cooldown = random.uniform(1.1, 1.8)
            if random.random() < .32:
                damage_player(7)

class Loot:
    def __init__(self, x, z, kind):
        self.kind = kind
        colors = {"ammo": color.yellow, "med": color.lime, "gun": color.azure, "armor": color.cyan}
        self.entity = Entity(model="cube", position=(x, .45, z), scale=.8,
                             color=colors[kind], rotation=(0, 45, 0))
    def take(self):
        if self.kind == "ammo":
            for inv in player.inventory.values():
                inv[1] += 25
        elif self.kind == "med":
            player.hp = min(100, player.hp+40)
        elif self.kind == "armor":
            player.armor = min(100, player.armor+50)
        elif self.kind == "gun":
            idx = random.choice([1, 2, 3, 4])
            player.weapon_index = idx
            player.inventory.setdefault(idx, [WEAPONS[idx]["mag"], WEAPONS[idx]["reserve"]])
        destroy(self.entity)

class Car:
    def __init__(self, x, z):
        self.entity = Entity(model="cube", position=(x, .7, z), scale=(2.2, 1.2, 4),
                             color=color.rgb(45, 95, 175), collider="box")
        self.driver = False

bots = [Bot() for _ in range(BOT_COUNT)]
loot_items = [Loot(random.uniform(-MAP_SIZE/2+5, MAP_SIZE/2-5),
                   random.uniform(-MAP_SIZE/2+5, MAP_SIZE/2-5),
                   random.choices(["ammo", "med", "gun", "armor"], [40, 25, 20, 15])[0])
              for _ in range(90)]
cars = [Car(random.uniform(-65, 65), random.uniform(-65, 65)) for _ in range(7)]
bullets = []

def current_weapon():
    return WEAPONS[player.weapon_index]

def current_ammo():
    return player.inventory.setdefault(player.weapon_index,
        [current_weapon()["mag"], current_weapon()["reserve"]])

def damage_player(amount):
    if player.armor > 0:
        absorbed = min(player.armor, amount*.5)
        player.armor -= absorbed
        amount -= absorbed
    player.hp -= amount
    if player.hp <= 0:
        player.hp = 0
        player.alive = False

def reload_weapon():
    inv = current_ammo()
    w = current_weapon()
    if player.reload_timer <= 0 and inv[1] > 0 and inv[0] < w["mag"]:
        player.reload_timer = 1.4

def fire():
    if player.fire_timer > 0 or player.reload_timer > 0:
        return
    inv = current_ammo()
    w = current_weapon()
    if inv[0] <= 0:
        reload_weapon()
        return
    inv[0] -= 1
    player.fire_timer = w["rate"]
    origin = camera.world_position
    direction = camera.forward
    pellets = w.get("pellets", 1)
    for _ in range(pellets):
        spread = w["spread"]
        shot_dir = (direction + Vec3(random.uniform(-spread, spread)*.01,
                                     random.uniform(-spread, spread)*.01, 0)).normalized()
        hit = raycast(origin, shot_dir, distance=100, ignore=[player], debug=False)
        if hit.hit:
            victim = next((b for b in bots if b.alive and hit.entity == b.entity), None)
            if victim:
                victim.hurt(w["damage"])
            else:
                impact = Entity(model="sphere", position=hit.world_point, scale=.12,
                                color=color.orange)
                destroy(impact, delay=.25)

def nearest_item_or_car():
    nearby = [(distance(player.position, l.entity.position), l) for l in loot_items if l.entity]
    nearby += [(distance(player.position, c.entity.position), c) for c in cars if c.entity]
    nearby = [v for v in nearby if v[0] < 4]
    return min(nearby, key=lambda v:v[0])[1] if nearby else None

def interact():
    obj = nearest_item_or_car()
    if isinstance(obj, Loot):
        obj.take()
        loot_items.remove(obj)
    elif isinstance(obj, Car):
        if player.in_car is None:
            player.in_car = obj
            obj.driver = True
            player.visible = False
            player_head.visible = False
        else:
            player.in_car.driver = False
            player.in_car = None
            player.visible = True
            player_head.visible = True

def input(key):
    global touch_move_x, touch_move_z, touch_look_enabled, touch_fire_held

    if key == "escape":
        mouse.locked = not mouse.locked
        mouse.visible = not mouse.locked

    if key == "left mouse down":
        pos = mouse.position
        delta = Vec2(pos.x - joystick_center.x, pos.y - joystick_center.y)
        if pos.x < -.35 and pos.y < .05 and delta.length() < .27:
            touch_look_enabled = False
            update_touch_joystick()
        elif pos.x > .48 and pos.y < -.12:
            touch_fire_held = True
            touch_look_enabled = False
            fire()
        elif pos.x > -.05:
            touch_look_enabled = True
        else:
            touch_look_enabled = False

    if key == "left mouse up":
        touch_move_x = 0
        touch_move_z = 0
        touch_look_enabled = False
        touch_fire_held = False
        joystick_knob.position = joystick_center

    if key == "r":
        reload_weapon()
    if key == "e":
        interact()
    if key in ("1", "2", "3", "4", "5"):
        idx = int(key)-1
        if idx == 0 or idx in player.inventory:
            player.weapon_index = idx
            player.inventory.setdefault(idx, [WEAPONS[idx]["mag"], WEAPONS[idx]["reserve"]])

def update_touch_joystick():
    global touch_move_x, touch_move_z
    delta = Vec2(mouse.position.x - joystick_center.x,
                 mouse.position.y - joystick_center.y)
    if delta.length() > joystick_radius:
        delta = delta.normalized() * joystick_radius
    touch_move_x = clamp(delta.x / joystick_radius, -1, 1)
    touch_move_z = clamp(delta.y / joystick_radius, -1, 1)
    joystick_knob.position = joystick_center + delta


def update():
    global zone_radius, zone_tick
    if not player.alive:
        return

    # Update the virtual joystick while a finger is held in the left control area.
    if mouse.left and mouse.position.x < -.35 and mouse.position.y < .05:
        update_touch_joystick()

    # Camera: mouse on desktop, right-side swipe on touch screens.
    if touch_look_enabled and mouse.left:
        player.rotation_y += mouse.velocity[0] * 260
        camera.rotation_x = clamp(camera.rotation_x - mouse.velocity[1] * 220, 5, 55)
    elif not mouse.left:
        player.rotation_y += mouse.velocity[0] * 40
        camera.rotation_x = clamp(camera.rotation_x - mouse.velocity[1] * 40, 5, 55)

    move = Vec3(
        (held_keys["d"] - held_keys["a"]) + touch_move_x,
        0,
        (held_keys["w"] - held_keys["s"]) + touch_move_z
    )
    if move.length() > 0:
        move = move.normalized()
        speed = player.speed * (1.55 if held_keys["shift"] else 1)
        if player.in_car:
            speed = 19
            player.in_car.entity.rotation_y = player.rotation_y
            player.in_car.entity.position += player.forward * speed * time.dt
            player.position = player.in_car.entity.position + Vec3(0, .2, 0)
        else:
            player.position += (player.right*move.x + player.forward*move.z) * speed * time.dt
    player.x = clamp(player.x, -MAP_SIZE/2+2, MAP_SIZE/2-2)
    player.z = clamp(player.z, -MAP_SIZE/2+2, MAP_SIZE/2-2)

    player.fire_timer = max(0, player.fire_timer-time.dt)
    if touch_fire_held:
        fire()
    if player.reload_timer > 0:
        player.reload_timer -= time.dt
        if player.reload_timer <= 0:
            inv = current_ammo()
            amount = min(current_weapon()["mag"]-inv[0], inv[1])
            inv[0] += amount
            inv[1] -= amount

    for bot in bots:
        bot.update()

    # Уменьшение зоны и урон снаружи
    zone_radius = max(12, zone_radius - .035*time.dt*60)
    zone_ring.scale = zone_radius*2
    zone_tick += time.dt
    if zone_tick >= 1:
        zone_tick = 0
        if distance(player.position, Vec3(0,0,0)) > zone_radius:
            damage_player(5)
        for bot in bots:
            if bot.alive and distance(bot.entity.position, Vec3(0,0,0)) > zone_radius:
                bot.hurt(6)

    # HUD
    inv = current_ammo()
    hud.text = (f"HP: {int(player.hp)}   Броня: {int(player.armor)}\\n"
                f"{current_weapon()['name']}  {inv[0]}/{inv[1]}\\n"
                f"Убийств: {player.kills}   Врагов: {sum(b.alive for b in bots)}")
    if distance(player.position, Vec3(0,0,0)) > zone_radius:
        message.text = "ВНЕ БЕЗОПАСНОЙ ЗОНЫ!"
    else:
        message.text = ""
    if not any(b.alive for b in bots):
        message.text = "ПОБЕДА! CHICKEN DINNER!"
        player.alive = False
    if not player.alive and player.hp <= 0:
        message.text = "ТЫ ПОГИБ — перезапусти игру"

# ---------- Android touch controls ----------
mobile_hint = Text("ANDROID: джойстик слева | свайп справа — камера | кнопки справа",
                   parent=camera.ui, position=(-.86, -.47), scale=.62, color=color.white)

joystick_base = Entity(parent=camera.ui, model="circle", position=joystick_center,
                       scale=.34, color=color.rgba(25, 35, 35, 150), z=-.1)
joystick_knob = Entity(parent=camera.ui, model="circle", position=joystick_center,
                       scale=.14, color=color.rgba(210, 220, 220, 210), z=-.05)
Text("MOVE", parent=camera.ui, position=(-.70, -.48), scale=.55, color=color.white)

fire_button = Button(parent=camera.ui, text="ОГОНЬ", scale=(.19,.13),
                     position=(.70,-.28), color=color.rgba(175,45,40,220))
fire_button.on_click = fire
reload_button = Button(parent=camera.ui, text="ПЕРЕЗАРЯДКА", scale=(.19,.075),
                       position=(.70,-.43), color=color.rgba(55,85,140,220))
reload_button.on_click = reload_weapon
use_button = Button(parent=camera.ui, text="ПОДОБРАТЬ / АВТО", scale=(.23,.075),
                    position=(.43,-.43), color=color.rgba(55,125,75,220))
use_button.on_click = interact

app.run()
