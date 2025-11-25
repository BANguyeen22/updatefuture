from ursina import *
from panda3d.core import AmbientLight, DirectionalLight, Vec3
from player import Player
from door import Door
from world import create_world
from stamina import StaminaBar
from ursina.shaders import lit_with_shadows_shader
import random, time

app = Ursina()
Entity.default_shader = lit_with_shadows_shader

# =========================
# LIGHT
# =========================
ambient_light = AmbientLight('ambient')
ambient_light.setColor((0.2, 0.2, 0.2, 1))
ambient_node = render.attachNewNode(ambient_light)
render.setLight(ambient_node)

dir_light = DirectionalLight('directional')
dir_light.setColor((1, 1, 1, 1))
dir_light.setShadowCaster(True, 2048, 2048)
dir_node = render.attachNewNode(dir_light)
dir_node.setHpr(45, -60, 0)
render.setLight(dir_node)

sky = Sky()

# =========================
# PLAYER
# =========================
player = Player()
player.collider = 'box'
player.disable()
stamina = StaminaBar(player)

# =========================
# WORLD
# =========================
create_world()

# =========================
# TNT
# =========================
tnts = []
tnt_positions = [
    (3,0.5,3),(5,0.5,3),(7,0.5,3),
    (10,0.5,4),(12,0.5,4),(14,0.5,4),
    (16,0.5,4),(18,0.5,4),(20,0.5,3),(22,0.5,3)
]
for pos in tnt_positions:
    e = Entity(model='cube', texture='red.jpg', scale=1, position=pos)
    e.exploded = False
    tnts.append(e)

# =========================
# MONSTER
# =========================
class Monster(Entity):
    def __init__(self, position=Vec3(5,0.5,5), speed=2, max_health=50):
        super().__init__(
            model='cube',
            color=color.red,
            scale=1,
            position=position,
            collider='box'
        )
        self.speed = speed
        self.max_health = max_health
        self.health = max_health
        self.attack_cooldown = 1.5  # giây giữa 2 lần tấn công
        self.last_attack = 0
        self.alive = True

    def update(self):
        if not self.alive:
            return

        dist = distance_3d(player.position, self.position)
        # đi về phía player nếu gần
        if dist < 15:
            direction = (player.position - self.position).normalized()
            self.position += direction * time.dt * self.speed

        # nếu đủ gần player, tấn công
        if dist < 1.5 and time.time() - self.last_attack > self.attack_cooldown:
            health_bar.set_health(health_bar.current_health - 10)
            self.last_attack = time.time()

    def take_damage(self, dmg):
        self.health -= dmg
        if self.health <= 0:
            self.die()

    def die(self):
        self.alive = False
        create_explosion_effect(self.position)
        destroy(self)

monsters = [
    Monster(position=Vec3(10,0.5,10)),
    Monster(position=Vec3(15,0.5,5))
]

# =========================
# HEALTHBAR
# =========================
class HealthBar(Entity):
    def __init__(self, player, max_health=100):
        super().__init__(parent=camera.ui)
        self.player = player
        self.max_health = max_health
        self.current_health = max_health
        self.position = (0.5,0.45)
        self.bg = Entity(parent=self, model='quad', color=color.dark_gray, scale=(0.3,0.03), position=(0,0))
        self.bar = Entity(parent=self, model='quad', color=color.red, scale=(0.3,0.03), position=(0,0))
    def set_health(self, new_health):
        self.current_health = max(0, min(new_health, self.max_health))
        self.bar.scale_x = 0.3 * (self.current_health / self.max_health)

health_bar = HealthBar(player, 100)

# =========================
# GUN FPS
# =========================
gun = Entity(
    parent=camera,
    model='cube',         
    color=color.light_gray,
    scale=0.2,            
    position=Vec3(0.3, -0.25, 1)
)

muzzle_flash = Entity(
    parent=gun,
    model='quad',
    color=color.yellow,
    scale=0.1,
    position=Vec3(0, 0, 0.6),
    enabled=False
)

fire_rate = 0.2
last_shot_time = 0

# =========================
# BULLET CLASS
# =========================
class Bullet(Entity):
    def __init__(self, position, direction, speed=30):
        super().__init__(
            model='sphere',
            color=color.yellow,
            scale=0.1,
            position=position
        )
        self.direction = direction.normalized()
        self.speed = speed
        self.alive_time = 0

    def update(self):
        self.position += self.direction * time.dt * self.speed
        self.alive_time += time.dt

        hit = raycast(self.position, self.direction, distance=0.5, ignore=[player, self])
        if hit.hit:
            # TNT explode
            if hasattr(hit.entity, 'exploded'):
                explode_tnt(hit.entity)
            # Monster take damage
            elif isinstance(hit.entity, Monster):
                hit.entity.take_damage(25)
            destroy(self)
            return

        if self.alive_time > 3:
            destroy(self)

# =========================
# SHOOT FUNCTION
# =========================
def shoot():
    global last_shot_time
    muzzle_flash.enabled = True
    muzzle_flash.scale = 0.1
    muzzle_flash.animate_scale(0, duration=0.1)
    invoke(setattr, muzzle_flash, "enabled", False, delay=0.1)

    gun.animate_position(gun.position - Vec3(0,0,0.2), duration=0.05)
    gun.animate_position(gun.position, duration=0.1, delay=0.05)

    Bullet(
        position=camera.world_position + camera.forward * 1.5,
        direction=camera.forward,
        speed=30
    )

# =========================
# EXPLOSION
# =========================
def create_explosion_effect(pos):
    flash = Entity(model='sphere', color=color.yellow, scale=0.2, position=pos)
    smoke = [Entity(model='sphere', color=color.gray, scale=0.1, position=pos) for _ in range(10)]
    flash.animate_scale(Vec3(3,3,3), duration=0.2, curve=curve.linear)
    flash.animate_color(color.clear, duration=0.2)
    for s in smoke:
        target_y = s.y + 1 + random.uniform(0,0.5)
        s.animate_scale(s.scale*5, duration=0.4, curve=curve.linear)
        s.animate_position(Vec3(s.x, target_y, s.z), duration=0.4)
        s.animate_color(color.clear, duration=0.4)
    invoke(setattr, flash, 'enabled', False, delay=0.4)
    for s in smoke:
        invoke(setattr, s, 'enabled', False, delay=0.4)

def distance_3d(a, b):
    return ((a.x-b.x)**2 + (a.y-b.y)**2 + (a.z-b.z)**2)**0.5

def explode_tnt(tnt):
    if hasattr(tnt, 'exploded') and tnt.exploded: 
        return
    if hasattr(tnt, 'exploded'):
        tnt.exploded = True
        tnt.enabled = False
    create_explosion_effect(tnt.position)
    camera.shake(duration=0.2, magnitude=0.15)
    if distance_xz(player.position, tnt.position) < 5:
        health_bar.set_health(health_bar.current_health - 30)
    for other in tnts:
        if not other.exploded and distance_xz(tnt.position, other.position) < 6:
            invoke(explode_tnt, other, delay=0.2)

# =========================
# DOORS
# =========================
door1 = Door(texture='wood', collider='box', open_rot=-90, origin=(0.5,0,0), scale=(4.5,4.1,0.2), position=(34.5,2,20.5))
door2 = Door(collider='box', texture='iron', open_rot=90, origin=(-0.5,0,0), scale=(2.5,5,0.2), position=(38,1.2,30), color=color.azure)
door2.rotation_y = 90
doors = [door1, door2]

# =========================
# UI PROMPT
# =========================
text_prompt = Text("", origin=(0,0), y=-0.4, enabled=False)

# =========================
# MENU
# =========================
mouse.locked = False
mouse.visible = True
menu_bg = Entity(parent=camera.ui, model='quad', scale=2, color=color.black66, z=1)
title = Text("DC TULEN", parent=camera.ui, y=.3, scale=3, color=color.azure)

def start_game():
    menu_bg.disable()
    title.disable()
    play_btn.disable()
    setting_btn.disable()
    player.enable()
    mouse.visible = False
    mouse.locked = True

play_btn = Button(text="Chơi", parent=camera.ui, y=.05, scale=(.3,.1), color=color.lime, on_click=start_game)
setting_btn = Button(text="Setting", parent=camera.ui, y=-.15, scale=(.3,.1), color=color.orange)

# =========================
# DEATH PANEL + RESPAWN
# =========================
death_panel = Entity(parent=camera.ui, model='quad', color=color.rgba(200,0,0,180), scale=2, enabled=False, z=0)
death_text = Text("You Died", parent=camera.ui, origin=(0,0), scale=2, color=color.white, enabled=False)
respawn_btn = Button(text="Hồi Sinh", parent=camera.ui, scale=(0.3,0.1), y=-0.2, color=color.lime, enabled=False)

def player_die():
    player.disable()
    mouse.visible = True
    mouse.locked = False
    death_panel.enabled = True
    death_text.enabled = True
    respawn_btn.enabled = True

def respawn_player():
    health_bar.set_health(health_bar.max_health)
    death_panel.enabled = False
    death_text.enabled = False
    respawn_btn.enabled = False
    player.enable()
    mouse.visible = False
    mouse.locked = True
    player.position = Vec3(0,1,0)

respawn_btn.on_click = respawn_player

# =========================
# PAUSE
# =========================
pause_panel = Entity(parent=camera.ui, model='quad', scale=1.2, color=color.rgba(0,0,0,180), enabled=False, z=1)
pause_title = Text("Pause", parent=pause_panel, y=.3, scale=2, color=color.azure)

def resume_game():
    pause_panel.enabled = False
    resume_btn.enabled = False
    quit_btn.enabled = False
    mouse.visible = False
    mouse.locked = True
    player.enable()

def return_to_menu():
    pause_panel.enabled = False
    resume_btn.enabled = False
    quit_btn.enabled = False
    menu_bg.enable()
    title.enable()
    play_btn.enable()
    setting_btn.enable()
    player.disable()
    mouse.visible = True
    mouse.locked = False

resume_btn = Button(text="Tiếp tục", parent=pause_panel, y=.05, scale=(.4,.12), color=color.lime, enabled=False, on_click=resume_game)
quit_btn = Button(text="Trở về menu", parent=pause_panel, y=-.2, scale=(.4,.12), color=color.orange, enabled=False, on_click=return_to_menu)

# =========================
# UPDATE
# =========================
ui_distance = 6
def update():
    global last_shot_time

    # Update Bullet
    for b in scene.entities:
        if isinstance(b, Bullet):
            b.update()

    # Update Monster
    for m in monsters:
        m.update()

    if not player.enabled:
        text_prompt.enabled = False
        return

    # Door prompt
    near = None
    for d in doors:
        if distance_xz(player.position, d.position) < ui_distance:
            near = d
            break
    text_prompt.enabled = near is not None
    if near: text_prompt.text = "Nhấn E để mở/đóng cửa"

    # TNT bắn liên tục
    if held_keys['left mouse']:
        if time.time() - last_shot_time > fire_rate:
            shoot()
            last_shot_time = time.time()
    if held_keys['f']:
        for tnt in tnts:
            if not tnt.exploded and distance_3d(player.position, tnt.position) < 5:
                explode_tnt(tnt)
                break

    # Health check
    if health_bar.current_health <= 0:
        player_die()

# =========================
# INPUT
# =========================
interaction_distance = 6
def input(key):
    if key == 'e':
        for d in doors:
            if distance_xz(player.position, d.position) < interaction_distance:
                d.toggle()
    if key == 'escape' and player.enabled:
        pause_panel.enabled = True
        resume_btn.enabled = True
        quit_btn.enabled = True
        mouse.visible = True
        mouse.locked = False
        player.disable()

app.run()
