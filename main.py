
import sys
from windows_startup import configure_gui_com

configure_gui_com()  # Before any dependency can import pythoncom/comtypes.
import math
import random
import signal
import ctypes
import time
from animation import CharacterAnimation
from species import SPECIES, definition_for_pet
from desktop_layer import DesktopLayer, default_backend

from PySide6.QtWidgets import QApplication, QWidget
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPainter, QColor, QPen, QCursor

from desktop_icons import get_desktop_icons
from pet_panel import setup_pet_tray
from progression import Progression
from persistence import data_directory, configure_logging, close_logging, log
from state import Settings
from pet_manager import PetManager, PetNeeds
from behavior import turn_towards, step_towards, movement_speed, pause_probability, exploration_reward, advance_motion
from webs import connect_web
from graphics import draw_webs, draw_home, draw_spider, RENDERERS



class Spider(QWidget):
    def __init__(self):
        super().__init__()

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowTransparentForInput
        )

        self.setAttribute(
            Qt.WidgetAttribute.WA_TranslucentBackground
        )
        self.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents
        )

        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)

        screen = QApplication.primaryScreen()
        if screen is None:
            raise RuntimeError("DeskBug requires an available desktop screen")
        self.setGeometry(screen.availableGeometry())

        self.x = self.width() / 2
        self.y = self.height() / 2

        self.target_x = self.x
        self.target_y = self.y

        self.settings = Settings.load()
        self.pet_manager = PetManager()
        selected=self.pet_manager.selected_pet
        definition=definition_for_pet(selected)
        self.pet=selected if definition and definition.desktop_ready and definition.capabilities.renderer in RENDERERS else self.pet_manager.default_pet
        self.definition=definition_for_pet(self.pet)
        self._pet_sessions={}
        self.state = PetNeeds(self.pet, self.pet_manager.save)
        self.heading = -90.0
        self.speed = 2.2
        self._animation_time = time.monotonic()

        self.rest_frames = 0
        self.scared_frames = 0

        # Masaustu ikonlari
        self.desktop_icons = []
        self.current_icon = None

        # Orumcek agi
        self.last_anchor = None
        self.web_edges = []
        self.max_web_edges = 25

        # Gelisim sistemi
        self.progression = Progression(pet=self.pet, save_callback=self.pet_manager.save)
        self.character = CharacterAnimation(self.progression.level,self.definition.animation_profile)
    
        self.load_icons()

        self.home_icon = None
        self.sleeping = False
        self.sleep_requested = False
        self.sleep_frames = 0

        # Kayitli yuvayi yukle
        self.load_home()

        self.choose_target()


        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_spider)
        self.timer.start(30)
        self.desktop_layer = DesktopLayer(self, default_backend())

    
    def switch_pet(self,pet_id):
        """One QWidget/timer. Persist selection before rebinding live references."""
        pet=self.pet_manager.get(pet_id)
        if pet is None:raise KeyError(pet_id)
        definition=definition_for_pet(pet)
        if not definition or not definition.desktop_ready or definition.capabilities.renderer not in RENDERERS:
            raise ValueError('This species is not available on the desktop yet')
        if pet.id==self.pet.id:return
        next_character=CharacterAnimation(pet.level,definition.animation_profile)
        was_running=self.timer.isActive()
        previous_interval=self.timer.interval()
        self.timer.stop()
        try:
            self.pet_manager.select(pet.id)  # Includes both pets' latest state.
            fields=('x','y','target_x','target_y','heading','rest_frames','scared_frames',
                    'last_anchor','web_edges','current_icon','sleeping','sleep_requested','sleep_frames')
            self._pet_sessions[self.pet.id]={key:getattr(self,key) for key in fields}
            self._pet_sessions[self.pet.id]['form']=self.definition.capabilities.renderer
            self.pet=pet;self.definition=definition
            self.state=PetNeeds(pet,self.pet_manager.save)
            self.progression=Progression(pet=pet,save_callback=self.pet_manager.save)
            self.character=next_character  # Old one-shot animation has no timer and is detached.
            session=self._pet_sessions.get(pet.id)
            if session:
                for key,value in session.items():
                    if key!='form':setattr(self,key,value)
                if session.get('form')!=self.definition.capabilities.renderer:
                    self.sleeping=self.sleep_requested=False
                    self.rest_frames=self.scared_frames=self.sleep_frames=0
            else:
                self.rest_frames=self.scared_frames=self.sleep_frames=0
                self.sleeping=self.sleep_requested=False
                self.web_edges=[];self.last_anchor=self.current_icon=None
                self.choose_target()
            self.scared_frames=0  # Transient reactions do not resume after a switch.
            self.load_home()
            # Refresh/rebind saved anchor names against current icon coordinates.
            self.refresh_environment()
            self._animation_time=time.monotonic()
            if self.definition.capabilities.stationary:
                self.sleeping=self.sleep_requested=False
                self.scared_frames=self.rest_frames=0
            if self.sleeping:self.character.advance(.3,'sleeping',self.progression.level)
            if hasattr(self,'pet_panel'):self.pet_panel.bind_active_pet()
            self.update()
        finally:
            if was_running:self.timer.start((120 if self.sleeping else 30) if self.pet.id==pet_id else previous_interval)

    def refresh_form(self, *, emerging=False):
        """Rebind only the form, never pet identity, stats, HWND or timers."""
        self.definition=definition_for_pet(self.pet)
        self.character=CharacterAnimation(self.pet.level,self.definition.animation_profile)
        self.sleeping=self.sleep_requested=False
        self.rest_frames=self.scared_frames=self.sleep_frames=0
        self._animation_time=time.monotonic()
        if emerging:
            self.character.advance(.5,'sleeping',self.pet.level)
            self.character.advance(0,'idle',self.pet.level)
            self.character.trigger('celebrating')
        if hasattr(self,'pet_panel'):self.pet_panel.bind_active_pet()
        self.update()

    def new_game(self, *, confirmed=False):
        from save_operations import SaveOperations
        if confirmed is not True:raise PermissionError('Explicit confirmation required')
        was_running=self.timer.isActive();self.timer.stop()
        try:
            backup=SaveOperations(self.pet_manager).new_game(confirmed=True)
            self._pet_sessions.clear()
            self.pet=self.pet_manager.default_pet;self.definition=definition_for_pet(self.pet)
            self.state=PetNeeds(self.pet,self.pet_manager.save)
            self.progression=Progression(pet=self.pet,save_callback=self.pet_manager.save)
            self.character=CharacterAnimation(1,self.definition.animation_profile)
            self.x=self.width()/2;self.y=self.height()/2;self.heading=-90
            self.rest_frames=self.scared_frames=self.sleep_frames=0
            self.sleeping=self.sleep_requested=False
            self.web_edges=[];self.last_anchor=self.current_icon=self.home_icon=None
            self.home_name=None
            self.choose_target();self._animation_time=time.monotonic()
            if hasattr(self,'pet_panel'):
                self.pet_panel.bind_active_pet()
                self.pet_panel.eggs_panel.refresh()
            self.update()
            return backup
        finally:
            if was_running:self.timer.start(30)

    def award_xp(self,amount):
        if amount>0 and self.progression.add_xp(amount):
            self.character.trigger('celebrating')
            if hasattr(self,'pet_panel'):self.pet_panel.show_level_up()

    def record_exploration(self,distance):
        reward=self.definition.capabilities.exploration_xp
        if not reward:return
        previous=self.pet.habitat.get('exploration_distance',0)
        if not isinstance(previous,(float,int)) or not math.isfinite(previous) or previous<0:previous=0
        units,carry=exploration_reward(previous,distance)
        self.pet.habitat['exploration_distance']=carry
        if units:self.award_xp(units*reward)

    def load_home(self):
        if not self.definition.capabilities.uses_nest:
            self.home_icon=None;self.home_name=None
            return
        self.home_file = data_directory() / "home.json"
        self.home_name = self.pet.habitat.get("home_name")
        self.home_icon = next((icon for icon in self.desktop_icons if icon['name'] == self.home_name), None)
        if self.home_name is None and self.desktop_icons:
            self.home_icon = random.choice(self.desktop_icons)
            self.home_name = self.home_icon['name']
            self.pet.habitat['home_name'] = self.home_name
            self.pet_manager.save()

    def refresh_environment(self):
        screen = QApplication.primaryScreen()
        if screen is None:
            return
        self.setGeometry(screen.availableGeometry())
        self.x = max(20, min(self.width()-20, self.x))
        self.y = max(20, min(self.height()-20, self.y))
        old_target = self.current_icon['name'] if self.current_icon else None
        old_anchor = self.last_anchor['name'] if self.last_anchor else None
        if not self.load_icons():
            return
        self.load_home()
        icons = {icon['name']: icon for icon in self.desktop_icons}
        self.web_edges = [dict(edge, start=icons[edge['start']['name']], end=icons[edge['end']['name']])
                          for edge in self.web_edges
                          if edge['start']['name'] in icons and edge['end']['name'] in icons]
        self.last_anchor = icons.get(old_anchor)
        self.current_icon = icons.get(old_target)
        if self.current_icon:
            self.target_x, self.target_y = self.current_icon['x'], self.current_icon['y']
        else:
            self.choose_target()

    def apply_settings(self):
        self.settings.save()
        self.desktop_layer.sync()
        self.update()

    def request_sleep(self):
        self.sleep_requested = True
        self.rest_frames = 0
        if self.home_icon is None:
            self.sleeping = True
        if not hasattr(self, "pet_panel"):
            return
        self.pet_panel.set_message('returning' if self.home_icon else 'resting')
        self.pet_panel.update_bars()

    def load_icons(self):
        screen = QApplication.primaryScreen()
        if screen is None:
            return False
        try:
            raw_icons = get_desktop_icons()
        except Exception:
            log.exception("Desktop icon scan failed; retaining last known anchors")
            return False
        icons = []
        scale = screen.devicePixelRatio()
        if not isinstance(raw_icons, (list, tuple)):
            log.warning("Ignoring an invalid desktop icon scan result")
            return False
        for icon in raw_icons:
            try:
                name = icon['name']
                if not isinstance(name, str) or not name:
                    continue
                # Preserve the Windows-tested 125% conversion.
                x = float(icon['x']) / scale - self.geometry().x()
                y = float(icon['y']) / scale - self.geometry().y()
                if math.isfinite(x) and math.isfinite(y) and 0 <= x < self.width() and 0 <= y < self.height():
                    icons.append({'name': name, 'x': x, 'y': y})
            except (KeyError, TypeError, ValueError, OverflowError):
                log.warning("Ignoring malformed desktop icon coordinates")
        self.desktop_icons = icons
        log.debug("Found %s icons", len(icons))
        return True

    def choose_target(self):
        if self.desktop_icons:
            candidates = [
                icon for icon in self.desktop_icons
                if icon is not self.last_anchor
            ]

            if not candidates:
                candidates = self.desktop_icons

            self.current_icon = random.choice(candidates)

            self.target_x = self.current_icon["x"]
            self.target_y = self.current_icon["y"]

            log.debug("%s", " ".join(str(value) for value in ("Yeni hedef:", self.current_icon["name"],)))

        else:
            self.current_icon = None
            margin = 35

            self.target_x = random.uniform(
                margin,
                max(margin, self.width() - margin)
            )

            self.target_y = random.uniform(
                margin,
                max(margin, self.height() - margin)
            )

    connect_web = connect_web

    def get_pet_stats(self):
        return self.state.food, self.state.energy, self.state.happiness

    def update_sleep(self):
        if not self.sleeping:
            return False

        self.sleep_frames += self.frame_scale

        # Yaklasik 3 saniyede bir enerji kazan
        if self.sleep_frames >= 100:
            self.sleep_frames = 0

            self.state.energy = min(100, self.state.energy + 5)
            self.state.save()
            if hasattr(self, 'pet_panel'):
                self.pet_panel.update_bars()
                self.pet_panel.set_message('sleeping',name=self.pet.name)
            if self.state.energy >= 60:
                self.sleeping = False
                self.sleep_requested = False
                if hasattr(self, 'pet_panel'):
                    self.pet_panel.set_message('awake')
                self.choose_target()

        self.update()
        return True



    def update_spider(self):
        now = time.monotonic()
        elapsed = max(0, now - self._animation_time)
        self._animation_time = now
        if self.definition.capabilities.stationary:
            self.timer.setInterval(120)
            self.character.advance(elapsed,'idle',self.progression.level,self.settings.animation_speed/100)
            self.update()
            return
        old_x, old_y = self.x, self.y
        if self.character.pauses_movement and not self.sleeping:
            # Continue detecting fright; one-shot poses never suppress avoidance.
            mouse = self.mapFromGlobal(QCursor.pos())
            if math.hypot(self.x-mouse.x(), self.y-mouse.y()) >= self.definition.capabilities.cursor_radius:
                self.character.advance(elapsed, 'idle', self.progression.level, self.settings.animation_speed/100)
                self.timer.setInterval(30 if self.settings.pet_visible else 120)
                self.update()
                return
        self._update_behavior()
        base = ('sleeping' if self.sleeping else 'frightened' if self.scared_frames > 0
                else 'walking' if math.hypot(self.x-old_x,self.y-old_y) > 0.01 else 'idle')
        self.character.advance(elapsed, base, self.progression.level, self.settings.animation_speed/100)

    def _update_behavior(self):
        interval = 120 if self.sleeping or self.rest_frames > 0 or not self.settings.pet_visible else 30
        self.timer.setInterval(interval)
        self.frame_scale = interval / 30
        profile = self.definition.animation_profile(self.progression.level)
        motion_scale = self.frame_scale * self.settings.animation_speed / 100 * profile.speed


        # Webby uyuyorsa hareket etmesin
        if self.update_sleep():
            return

        # Enerji azsa yuvasina donsun
        food, energy, happiness = self.get_pet_stats()

        if (energy <= 20 or self.sleep_requested) and self.home_icon is None:
            self.sleeping = True
            self.sleep_frames = 0
            return

        if (energy <= 20 or self.sleep_requested) and self.home_icon is not None:
            self.current_icon = self.home_icon
            self.target_x = self.home_icon["x"]
            self.target_y = self.home_icon["y"]
            self.rest_frames = 0

            # Yuvaya ulasti mi?
            home_distance = math.hypot(
                self.x - self.target_x,
                self.y - self.target_y
            )

            if home_distance < 4:
                self.x = self.target_x
                self.y = self.target_y

                self.sleeping = True
                self.sleep_frames = 0

                if hasattr(self, "pet_panel"):
                    self.pet_panel.set_message('nest.sleep')

                self.update()
                return


        mouse = self.mapFromGlobal(QCursor.pos())

        dx_mouse = self.x - mouse.x()
        dy_mouse = self.y - mouse.y()

        mouse_distance = math.hypot(
            dx_mouse, dy_mouse
        )

        # Fare cok yakindaysa kac
        if mouse_distance < self.definition.capabilities.cursor_radius:
            self.scared_frames = 35
            self.rest_frames = 0

        if self.scared_frames > 0:
            self.scared_frames = max(0, self.scared_frames - self.frame_scale)

            # Fareden uzaklasma yonu
            if mouse_distance > 0.01:
                vx = dx_mouse / mouse_distance
                vy = dy_mouse / mouse_distance
            else:
                vx, vy = 1, 0

            self.x = max(
                20,
                min(self.width() - 20, self.x + vx * self.definition.capabilities.escape_speed * motion_scale)
            )

            self.y = max(
                20,
                min(self.height() - 20, self.y + vy * self.definition.capabilities.escape_speed * motion_scale)
            )

            self.heading = turn_towards(self.heading, math.degrees(math.atan2(vy, vx)), profile.turn_blend)
            self.update()
            return

        if self.rest_frames > 0:
            self.rest_frames = max(0, self.rest_frames - self.frame_scale)
            self.update()
            return

        dx = self.target_x - self.x
        dy = self.target_y - self.y

        distance = math.hypot(dx, dy)

        
        if distance < 4:
            self.x = self.target_x
            self.y = self.target_y

            food, energy, happiness = self.get_pet_stats()

            # Mutluysa daha fazla ag orer
            web_chance = 0.25 + happiness * 0.007

            if self.definition.capabilities.builds_silk and self.current_icon is not None:
                if random.random() < web_chance:
                    self.connect_web(self.current_icon)

            # Enerjisi dustukce daha cok dinlenir
            rest_chance = pause_probability(energy,self.definition.capabilities.pause_bonus)

            if random.random() < rest_chance:
                self.rest_frames = random.randint(
                    30, 130
                )

            self.choose_target()
        
        else:
            food, energy, happiness = self.get_pet_stats()

            # Tokluk ve enerji hareketi etkiler
            current_speed = movement_speed(food,energy,self.speed,1)

            # Tamamen hareketsiz kalmasin
            current_speed = max(0.45, current_speed)

            self.heading = turn_towards(self.heading, math.degrees(math.atan2(dy, dx)), profile.turn_blend)
            old_x,old_y=self.x,self.y
            self.x, self.y = advance_motion(self.x,self.y,self.target_x,self.target_y,current_speed*motion_scale,self.definition.capabilities.motion,self.character.phase)
            self.record_exploration(math.hypot(self.x-old_x,self.y-old_y))


        self.update()

    draw_webs = draw_webs
    draw_home = draw_home
    draw_spider = draw_spider

    def paintEvent(self, event):
        painter = QPainter(self)

        painter.setRenderHint(
            QPainter.RenderHint.Antialiasing
        )

        try:
            if self.definition.capabilities.builds_silk:self.draw_webs(painter)
            if self.definition.capabilities.uses_nest:self.draw_home(painter)
            RENDERERS[self.definition.capabilities.renderer](self,painter)
        finally:
            painter.end()



def main():
    configure_logging()
    # Qt 6 enables per-monitor high-DPI support before creating native windows.
    signal.signal(signal.SIGINT, signal.default_int_handler)
    app = QApplication(sys.argv)
    app.setApplicationName("DeskBug")
    app.setQuitOnLastWindowClosed(False)
    spider = Spider()
    pet_panel, tray = setup_pet_tray(app, spider)
    spider.pet_panel = pet_panel
    pet_panel.set_progression(spider.progression)
    spider.apply_settings()

    refresh_timer = QTimer(spider)
    refresh_timer.timeout.connect(spider.refresh_environment)
    refresh_timer.start(60000)
    def watch_screen(screen):
        screen.availableGeometryChanged.connect(lambda *_: spider.refresh_environment())
        screen.logicalDotsPerInchChanged.connect(lambda *_: spider.refresh_environment())
    def screen_added(screen):
        watch_screen(screen)
        spider.refresh_environment()
    app.screenAdded.connect(screen_added)
    app.screenRemoved.connect(lambda *_: spider.refresh_environment())
    app.primaryScreenChanged.connect(lambda *_: spider.refresh_environment())
    for screen in app.screens():
        watch_screen(screen)

    shortcut_timer = QTimer(spider)
    def check_exit_shortcut():
        if sys.platform == 'win32':
            user32 = ctypes.windll.user32
            if all(user32.GetAsyncKeyState(key) & 0x8000 for key in (0x11,0x12,0x51)):
                app.quit()
    shortcut_timer.timeout.connect(check_exit_shortcut)
    shortcut_timer.start(100)

    def shutdown():
        spider.timer.stop()
        spider.desktop_layer.stop()
        refresh_timer.stop()
        shortcut_timer.stop()
        pet_panel.stop_resources()
        tray.pet_menu.close()
        spider.state.save()
        spider.progression.save()
        spider.settings.save()
        tray.hide()
        spider.close()
        log.info("DeskBug shut down cleanly")
        close_logging()
    app.aboutToQuit.connect(shutdown)
    log.info("DeskBug started")
    try:
        return app.exec()
    except KeyboardInterrupt:
        app.quit()
        return 0

if __name__ == '__main__':
    sys.exit(main())
