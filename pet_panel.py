
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QProgressBar,
    QSystemTrayIcon,
    QMenu, QCheckBox, QComboBox, QTabWidget, QSlider, QDialog, QButtonGroup, QScrollArea, QFrame
)

from PySide6.QtCore import Qt, QTimer, QPropertyAnimation, QEasingCurve
from state import PetState, Settings
from localization import Translator
from metamorphosis_panel import MetamorphosisPanel,LifecycleDialog
from persistence import log
from egg_panel import EggsPanel
from pets_panel import PetsPanel
from evolution import SPECIALIZATIONS, SPECIALIZATION_BY_KEY
from PySide6.QtGui import (
    QIcon,
    QPixmap,
    QPainter,
    QColor,
    QAction
)



class PetPanel(QWidget):
    def __init__(self, spider=None):
        super().__init__()

        self.setWindowTitle("DeskBug - Webby")
        self.spider = spider
        self.state = spider.state if spider else PetState.load()
        self.settings = spider.settings if spider else Settings.load()
        self.i18n=Translator(self.settings.language,self)
        self._reset_busy=False
        self.setFixedWidth(344)

        self.setStyleSheet("""
            QWidget {
                background-color: #1d1b23;
                color: #ece7f0;
                font-family: Segoe UI;
                font-size: 13px;
            }

            QLabel#title {
                font-size: 28px;
                font-weight: bold;
                color: #c4aedb;
            }

            QPushButton {
                background-color: #302a3b;
                border: 1px solid #494051;
                border-radius: 8px;
                padding: 9px;
            }
            QPushButton:disabled { color: #8b8193; background: #27222d; border-color: #39313f; }
            QPushButton:pressed {
                background-color: #61506d;
            }
            QCheckBox { spacing: 8px; }
            QSlider::groove:horizontal { height: 4px; background: #39313f; }
            QSlider::handle:horizontal { width: 12px; margin: -4px 0; background: #c4aedb; border-radius: 6px;
            }

            QPushButton:hover {
                background-color: #45384f;
            }

            QProgressBar {
                border: none;
                border-radius: 6px;
                background: #302b38;
                height: 15px;
                text-align: center;
            }

            QScrollBar:vertical { background: #1d1b23; width: 8px; margin: 0; }
            QScrollBar::handle:vertical { background: #51445e; min-height: 24px; border-radius: 4px; }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
            QProgressBar::chunk {
                background-color: #a58abd;
                border-radius: 6px;
            }
        """)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0,0,0,0)
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content = QWidget()
        scroll.setWidget(content)
        self.tabs=QTabWidget()
        self.tabs.setStyleSheet('QTabWidget::pane { border: none; } QTabBar::tab { padding: 9px 12px; color: #a99ab4; background: #24202b; } QTabBar::tab:selected { color: #e3d4ed; background: #352c40; border-bottom: 2px solid #b79acd; }')
        self.tabs.addTab(scroll,'Webby')
        outer.addWidget(self.tabs)
        layout = QVBoxLayout(content)
        layout.setSpacing(9)
        layout.setContentsMargins(20, 18, 20, 18)

        title = self.title = QLabel("Webby")
        title.setObjectName("title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        subtitle = self.i18n.label('subtitle')
        subtitle.setStyleSheet("color: #9d91aa; font-size: 10px; letter-spacing: 1px;")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(subtitle)


        # XP ve seviye sistemi
        self.progression = None

        self._displayed_level = None
        self.level_label = self.i18n.label('level',level=1,stage=self.i18n.stage('Baby'))
        self.level_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
        layout.addWidget(self.level_label)

        self.xp_bar = QProgressBar()
        self.xp_bar.setRange(0, 50)
        self.xp_bar.setValue(0)
        self.xp_bar.setFormat("0 / 50 XP")

        layout.addWidget(self.xp_bar)
        self.evolution_label = QLabel()
        self.evolution_label.setStyleSheet("color: #b5a7bf; font-size: 11px;")
        layout.addWidget(self.evolution_label)
        self.evolution_bar = QProgressBar()
        self.evolution_bar.setRange(0,1000)
        self.evolution_bar.setTextVisible(False)
        self.evolution_bar.setFixedHeight(5)
        layout.addWidget(self.evolution_bar)
        self.specialization_button = self.i18n.button('path.locked')
        self.specialization_button.clicked.connect(self.open_evolution)
        layout.addWidget(self.specialization_button)
        self.level_feedback = QLabel()
        self.level_feedback.setWordWrap(True)
        self.level_feedback.setStyleSheet("color: #c4aedb; font-size: 11px;")
        self.level_feedback.hide()
        layout.addWidget(self.level_feedback)

        # XP degisikliklerini panelde guncelle
        self.xp_timer = QTimer(self)
        self.xp_timer.timeout.connect(
            self.update_progression
        )
        self.xp_timer.start(500)


        # Ihtiyac cubuklari
        self.food_bar = QProgressBar()
        self.energy_bar = QProgressBar()
        self.happiness_bar = QProgressBar()

        layout.addWidget(self.i18n.label('food'))
        layout.addWidget(self.food_bar)

        layout.addWidget(self.i18n.label('energy'))
        layout.addWidget(self.energy_bar)

        layout.addWidget(self.i18n.label('happiness'))
        layout.addWidget(self.happiness_bar)

        buttons = QHBoxLayout()

        self.meta_panel=MetamorphosisPanel(self)
        layout.addWidget(self.meta_panel)

        feed_button = self.feed_button = self.i18n.button('feed')
        sleep_button = self.sleep_button = self.i18n.button('rest')
        love_button = self.love_button = self.i18n.button('pet')

        buttons.addWidget(feed_button)
        buttons.addWidget(sleep_button)
        buttons.addWidget(love_button)

        layout.addLayout(buttons)

        self.message = self.i18n.label('quiet')
        self.message.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.message.setWordWrap(True)
        self.message.setMinimumHeight(36)
        self.message.setStyleSheet("color: #b5a7bf; font-size: 12px;")
        layout.addWidget(self.message)
        settings_content=QWidget()
        settings_layout=QVBoxLayout(settings_content)
        settings_layout.setContentsMargins(20,18,20,18);settings_layout.setSpacing(12)
        layout=settings_layout
        settings_label = self.i18n.label('settings')
        settings_label.setStyleSheet("color: #9d91aa; font-size: 10px; letter-spacing: 1px;")
        layout.addWidget(settings_label)
        self.mode_combo = QComboBox()
        self.mode_combo.addItem('', 'desktop')
        self.i18n.bind(self.mode_combo,'mode.desktop',('item',0))
        self.mode_combo.addItem('', 'overlay')
        self.i18n.bind(self.mode_combo,'mode.overlay',('item',1))
        self.mode_combo.setCurrentIndex(self.mode_combo.findData(self.settings.rendering_mode))
        self.i18n.bind(self.mode_combo,'mode.label','setAccessibleName')
        self.mode_combo.setStyleSheet('QComboBox { background: #302a3b; padding: 7px; border: 1px solid #494051; border-radius: 6px; } QComboBox QAbstractItemView { background: #302a3b; selection-background-color: #45384f; }')
        layout.addWidget(self.mode_combo)
        self.layer_status = self.i18n.label('layer.wait')
        self.layer_status.setWordWrap(True)
        self.layer_status.setStyleSheet('color: #b5a7bf; font-size: 11px;')
        layout.addWidget(self.layer_status)
        self.mode_combo.currentIndexChanged.connect(self.change_settings)
        self.pet_toggle = QCheckBox("Show Webby")
        self.web_toggle = self.i18n.bind(QCheckBox(),'silk')
        self.pet_toggle.setChecked(self.settings.pet_visible)
        self.web_toggle.setChecked(self.settings.web_visible)
        toggles = QHBoxLayout()
        toggles.addWidget(self.pet_toggle)
        toggles.addWidget(self.web_toggle)
        layout.addLayout(toggles)
        self.speed_label = QLabel()
        layout.addWidget(self.speed_label)
        self.speed_slider = QSlider(Qt.Orientation.Horizontal)
        self.speed_slider.setRange(50,150)
        self.speed_slider.setSingleStep(10)
        self.speed_slider.setValue(self.settings.animation_speed)
        self.i18n.bind(self.speed_slider,'speed.label','setAccessibleName')
        layout.addWidget(self.speed_slider)
        self.pet_toggle.toggled.connect(self.change_settings)
        self.web_toggle.toggled.connect(self.change_settings)
        self.speed_slider.valueChanged.connect(self.change_settings)
        self.i18n.set_text(self.speed_label,'speed',speed=self.settings.animation_speed)

        feed_button.clicked.connect(self.feed)
        sleep_button.clicked.connect(self.sleep)
        love_button.clicked.connect(self.love)

        self.bar_animations = {}
        self.update_bars()

        # Her 60 saniyede ihtiyaclar azalir
        self.needs_timer = QTimer(self)
        self.needs_timer.timeout.connect(self.update_needs)
        self.needs_timer.start(60000)
        self.eggs_panel=EggsPanel(spider.pet_manager if spider else None,self,translator=self.i18n)
        self.tabs.addTab(self.eggs_panel,'')
        self.i18n.bind(self.tabs,'eggs',('tab',1))
        self.pets_panel=PetsPanel(spider.pet_manager if spider else None,
                                 spider.switch_pet if spider else lambda _:None,
                                 (lambda:spider.pet.id) if spider else lambda:None,self,translator=self.i18n)
        self.tabs.addTab(self.pets_panel,'')
        self.i18n.bind(self.tabs,'pets',('tab',2))
        self._webby_content=content
        self._webby_panel_height=content.sizeHint().height()+36
        self._resize_for_tab(0)
        self.tabs.currentChanged.connect(self._resize_for_tab)
        self.language_combo=QComboBox()
        self.language_combo.addItem('English','en');self.language_combo.addItem('Türkçe','tr')
        self.language_combo.setCurrentIndex(self.language_combo.findData(self.settings.language))
        layout.addWidget(self.i18n.label('language'));layout.addWidget(self.language_combo)
        self.language_combo.currentIndexChanged.connect(self.change_language)
        self.new_game_button=self.i18n.button('newgame')
        self.i18n.bind(self.new_game_button,'newgame.tip','setToolTip')
        self.new_game_button.clicked.connect(self.confirm_new_game)
        self.new_game_button.setEnabled(spider is not None and not spider.pet_manager.store.read_only)
        layout.addWidget(self.new_game_button)
        layout.addStretch()
        settings_scroll=QScrollArea();settings_scroll.setWidgetResizable(True)
        settings_scroll.setFrameShape(QFrame.Shape.NoFrame)
        settings_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        settings_scroll.setWidget(settings_content)
        self.tabs.addTab(settings_scroll,'')
        self.i18n.bind(self.tabs,'settings',('tab',3))
        self.i18n.changed.connect(self.retranslate_dynamic)
        if spider:self.bind_active_pet()

    
    def set_message(self,key,**params):
        self.i18n.set_text(self.message,key,**params)

    def change_language(self):
        language=self.language_combo.currentData()
        previous=self.settings.language
        self.settings.language=language
        if not self.settings.save():
            self.settings.language=previous
            self.language_combo.blockSignals(True)
            self.language_combo.setCurrentIndex(self.language_combo.findData(previous))
            self.language_combo.blockSignals(False)
            self.set_message('error.save');return
        self.i18n.set_language(language)

    def retranslate_dynamic(self):
        self.update_progression()
        if not self.level_feedback.isHidden():
            level=self.progression.level
            self.level_feedback.setText(self.i18n.text('level.up',level=level,stage=self.i18n.stage(self.progression.stage()))+
                (self.i18n.text('paths.unlocked') if self.progression.specialization_unlocked and self.progression.specialization is None else ''))
        self.pets_panel.refresh();self.eggs_panel.refresh()
        self._webby_content.layout().invalidate()
        self._webby_panel_height=max(self._webby_content.sizeHint().height(),self._webby_content.layout().totalHeightForWidth(328))+40
        self._resize_for_tab(self.tabs.currentIndex())

    def confirm_new_game(self):
        if self._reset_busy or self.spider is None:return
        self._reset_busy=True;self.new_game_button.setEnabled(False)
        dialog=NewGameDialog(self.i18n,self)
        try:
            if dialog.exec()==QDialog.DialogCode.Accepted:
                try:
                    backup=self.spider.new_game(confirmed=True)
                    self.set_message('newgame.success',path=str(backup))
                except (OSError,ValueError,RuntimeError):
                    log.exception('New Game failed')
                    self.set_message('newgame.error')
        finally:
            dialog.deleteLater();self._reset_busy=False;self.new_game_button.setEnabled(not self.spider.pet_manager.store.read_only)

    def _resize_for_tab(self,index):
        height=self._webby_panel_height if index==0 else 520
        self.resize(344,min(height,self.screen().availableGeometry().height()-48))

    @property
    def food(self): return self.state.food
    @food.setter
    def food(self, value): self.state.food = value
    @property
    def energy(self): return self.state.energy
    @energy.setter
    def energy(self, value): self.state.energy = value
    @property
    def happiness(self): return self.state.happiness
    @happiness.setter
    def happiness(self, value): self.state.happiness = value

    def save_state(self):
        self.state.save()

    def change_settings(self, *_):
        self.settings.rendering_mode = self.mode_combo.currentData()
        self.settings.pet_visible = self.pet_toggle.isChecked()
        self.settings.web_visible = self.web_toggle.isChecked()
        self.settings.animation_speed = self.speed_slider.value()
        self.i18n.set_text(self.speed_label,'speed',speed=self.settings.animation_speed)
        self.settings.save()
        if self.spider:
            self.spider.apply_settings()

    def bind_active_pet(self):
        if self.spider is None:return
        for animation in self.bar_animations.values():animation.stop()
        for dialog in self.findChildren(EvolutionDialog):dialog.reject()
        for dialog in self.findChildren(LifecycleDialog):dialog.reject()
        self.state=self.spider.state
        self.progression=self.spider.progression
        self._displayed_level=None
        self.level_feedback.hide()
        pet=self.spider.pet
        self.title.setText(pet.name)
        self.setWindowTitle('DeskBug - '+pet.name)
        self.tabs.setTabText(0,pet.name)
        self.i18n.set_text(self.pet_toggle,'show.pet',name=pet.name)
        self.specialization_button.setVisible(self.spider.definition.capabilities.specialization)
        self.web_toggle.setEnabled(self.spider.definition.capabilities.builds_silk)
        self.i18n.bind(self.web_toggle,'silk.tip','setToolTip')
        self.set_message(('meta.ready' if pet.evolution_state.get('metamorphosis',{}).get('state')=='ready_to_emerge' else 'meta.started') if self.spider.definition.capabilities.stationary else 'exploring',name=pet.name)
        for bar,value in ((self.food_bar,self.food),(self.energy_bar,self.energy),(self.happiness_bar,self.happiness)):bar.setValue(value)
        self.update_bars();self.update_progression()
        self.needs_timer.start(60000)
        if hasattr(self.spider,'tray'):
            self.spider.tray.setToolTip('DeskBug - '+pet.name)
            self.i18n.set_text(self.spider.tray.open_action,'visit',name=pet.name)
        self.pets_panel.refresh()
        self.meta_panel.refresh(force=True)
        for button in (self.feed_button,self.sleep_button,self.love_button):button.setEnabled(not self.spider.definition.capabilities.stationary)
        self._webby_content.layout().invalidate()
        self._webby_panel_height=self._webby_content.sizeHint().height()+36
        if self.tabs.currentIndex()==0:self._resize_for_tab(0)

    def set_progression(self, progression):
        self.progression = progression
        self.update_progression()

    def update_progression(self):
        if hasattr(self,'meta_panel'):self.meta_panel.refresh()
        if hasattr(self,'pets_panel') and self.pets_panel.isVisible():self.pets_panel.refresh()
        if self.progression is None:
            self.i18n.set_text(self.level_label,'level',level=1,stage=self.i18n.stage('Baby'))
            return

        level = self.progression.level
        if self._displayed_level is not None and level > self._displayed_level:
            self.show_level_up()
        self._displayed_level = level
        fraction, goal = self.progression.evolution_progress()
        self.evolution_bar.setValue(round(fraction*1000))
        self.i18n.set_text(self.evolution_label,'progress',goal=self.i18n.goal(self.progression),percent=round(fraction*100))
        selected = self.progression.specialization
        path = SPECIALIZATION_BY_KEY.get(selected) if isinstance(selected,str) else None
        if selected is not None:
            self.i18n.set_text(self.specialization_button,'path.'+selected if path else 'path.unknown')
        elif self.progression.specialization_unlocked:
            self.i18n.set_text(self.specialization_button,'path.choose')
        else:
            self.i18n.set_text(self.specialization_button,'path.locked')
        xp = self.progression.xp
        required = self.progression.required_xp()
        stage = self.progression.stage()

        self.level_label.setText(
            self.i18n.text('level',level=level,stage=self.i18n.stage(stage))
        )

        self.xp_bar.setRange(0, required)
        self.xp_bar.setValue(min(xp, required))

        self.xp_bar.setFormat(
            f"{xp} / {required} XP"
        )


    def show_level_up(self):
        if self.progression is None:
            return
        level = self.progression.level
        self.level_feedback.setText(self.i18n.text('level.up',level=level,stage=self.i18n.stage(self.progression.stage()))+
                                    (self.i18n.text('paths.unlocked') if self.progression.specialization_unlocked and self.progression.specialization is None else ''))
        self.level_feedback.show()
        self.set_message('older')

    def open_evolution(self):
        if self.spider and not self.spider.definition.capabilities.specialization:return
        if self.progression is None:
            return
        dialog = EvolutionDialog(self.progression, self)
        try:
            dialog.exec()
        finally:
            dialog.deleteLater()
        self.update_progression()

    def stop_resources(self):
        self.eggs_panel.stop()
        self.needs_timer.stop()
        self.xp_timer.stop()
        for animation in self.bar_animations.values():
            animation.stop()
        for dialog in self.findChildren(LifecycleDialog):dialog.reject()
        for dialog in self.findChildren(EvolutionDialog):
            dialog.reject()
            dialog.deleteLater()
        self.hide()

    def update_bars(self):
        for bar, value in ((self.food_bar,self.food), (self.energy_bar,self.energy), (self.happiness_bar,self.happiness)):
            animation = self.bar_animations.get(bar)
            if animation:
                animation.stop()
            if bar.value() < 0 or not self.isVisible():
                bar.setValue(value)
            else:
                if animation is None:
                    animation = QPropertyAnimation(bar, b"value", self)
                    animation.setDuration(240)
                    animation.setEasingCurve(QEasingCurve.Type.OutCubic)
                    self.bar_animations[bar] = animation
                animation.setStartValue(bar.value())
                animation.setEndValue(value)
                animation.start()

        self.food_bar.setFormat(f"{self.food}/100")
        self.energy_bar.setFormat(f"{self.energy}/100")
        self.happiness_bar.setFormat(
            f"{self.happiness}/100"
            
        )
        
        self.save_state()

    def feed(self):
        if self.spider and self.spider.definition.capabilities.stationary:return
        previous=self.food
        self.food = min(100, self.food + 20)
        self.set_message('fed')
        if self.spider:
            self.spider.character.trigger('eating')
            if self.food>previous:self.spider.award_xp(self.spider.definition.capabilities.feed_xp)
        self.update_bars()

    def sleep(self):
        if self.spider and self.spider.definition.capabilities.stationary:return
        if self.spider:
            self.spider.request_sleep()
        else:
            self.set_message('resting')

    def love(self):
        if self.spider and self.spider.definition.capabilities.stationary:return
        previous=self.happiness
        self.happiness = min(
            100, self.happiness + 15
        )
        self.set_message('loved')
        if self.spider and self.happiness>previous:self.spider.award_xp(self.spider.definition.capabilities.affection_xp)
        self.update_bars()

    def update_needs(self):
        if self.spider and self.spider.definition.capabilities.stationary:return
        self.state.decay()
        self.update_bars()

    def open_panel(self):
        self.show()
        self.raise_()
        self.activateWindow()


class EvolutionDialog(QDialog):
    """Explicit, permanent selection; future abilities are labeled as planned."""
    def __init__(self, progression, parent=None):
        super().__init__(parent)
        self.progression = progression
        self.i18n=parent.i18n if parent is not None and hasattr(parent,'i18n') else Translator(parent=self)
        self.selected_key = None
        name=progression._pet.name if progression._pet is not None else 'Webby'
        self.i18n.bind(self,'evo.window','setWindowTitle',name=name)
        self.setFixedWidth(344)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20,20,20,20)
        layout.setSpacing(12)
        title = self.i18n.label('evo.title')
        title.setStyleSheet("font-size: 21px; color: #c4aedb; font-weight: bold;")
        layout.addWidget(title)
        intro = self.i18n.label('evo.intro',name=name)
        intro.setWordWrap(True)
        layout.addWidget(intro)
        self.group = QButtonGroup(self)
        self.cards = {}
        for item in SPECIALIZATIONS:
            button = QPushButton()
            button.setStyleSheet("QPushButton { text-align: left; padding: 12px; font-size: 12px; } QPushButton:checked { border: 1px solid #c4aedb; background: #45384f; }")
            button.setCheckable(True)
            button.setChecked(progression.specialization == item.key)
            button.setEnabled(progression.specialization is None and progression.specialization_unlocked)
            button.clicked.connect(lambda checked=False, key=item.key: self.choose(key))
            self.group.addButton(button)
            self.cards[item.key] = button
            layout.addWidget(button)
        self.detail = self.i18n.label('evo.base')
        self.detail.setWordWrap(True)
        self.detail.setStyleSheet("color: #b5a7bf; font-size: 12px;")
        layout.addWidget(self.detail)
        self.status=self.i18n.label('evo.level' if not progression.specialization_unlocked else 'evo.saved' if progression.specialization is not None else 'evo.review')
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.confirm = self.i18n.button('evo.confirm')
        self.confirm.setEnabled(False)
        self.confirm.clicked.connect(self.commit)
        layout.addWidget(self.confirm)
        close = self.i18n.button('close' if progression.specialization is not None else 'later')
        close.clicked.connect(self.reject)
        layout.addWidget(close)
        self.i18n.changed.connect(self.retranslate)
        self.retranslate()

    def retranslate(self):
        for item in SPECIALIZATIONS:
            self.i18n.set_text(self.cards[item.key],'path.card',path=self.i18n.text('path.'+item.key),description=self.i18n.text('path.'+item.key+'.description'))
        if self.selected_key:self.choose(self.selected_key)

    def choose(self, key):
        if self.progression.specialization is not None or not self.progression.specialization_unlocked:
            return
        self.selected_key = key
        item = SPECIALIZATION_BY_KEY[key]
        self.i18n.set_text(self.detail,'evo.detail',path=self.i18n.text('path.'+key),planned=self.i18n.text('path.'+key+'.planned'))
        self.i18n.set_text(self.status,'evo.no.effect')
        self.confirm.setEnabled(True)

    def commit(self):
        if self.progression.select_specialization(self.selected_key):
            self.accept()
        else:
            self.i18n.set_text(self.status,'error.save')


class NewGameDialog(QDialog):
    def __init__(self,translator,parent=None):
        super().__init__(parent)
        self.i18n=translator
        self.setFixedWidth(344)
        translator.bind(self,'newgame.title','setWindowTitle')
        layout=QVBoxLayout(self);layout.setContentsMargins(20,20,20,20);layout.setSpacing(14)
        self.explanation=translator.label('newgame.explain');self.explanation.setWordWrap(True);layout.addWidget(self.explanation)
        self.cancel=translator.button('cancel');self.cancel.setDefault(True);self.cancel.clicked.connect(self.reject)
        self.confirm=translator.button('newgame.confirm');self.confirm.clicked.connect(self.accept)
        layout.addWidget(self.cancel);layout.addWidget(self.confirm)
        translator.changed.connect(self.fit_text)
        self.fit_text()

    def showEvent(self,event):
        super().showEvent(event)
        self.fit_text()

    def fit_text(self):
        self.ensurePolished();self.explanation.ensurePolished()
        self.explanation.setMinimumHeight(self.explanation.heightForWidth(304))
        self.adjustSize()


def create_tray_icon():
    # Disaridan resim dosyasi gerektirmeyen ikon
    pixmap = QPixmap(64, 64)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(
        QPainter.RenderHint.Antialiasing
    )

    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#9975EA"))
    painter.drawEllipse(10, 10, 44, 44)

    painter.setBrush(QColor("white"))
    painter.drawEllipse(22, 25, 8, 9)
    painter.drawEllipse(35, 25, 8, 9)

    painter.setBrush(QColor("#1d1b23"))
    painter.drawEllipse(25, 28, 3, 4)
    painter.drawEllipse(38, 28, 3, 4)

    painter.end()
    return QIcon(pixmap)


def setup_pet_tray(app, spider=None):
    panel = PetPanel(spider)
    icon = create_tray_icon()

    tray = QSystemTrayIcon(icon, app)
    tray.setToolTip("DeskBug - Webby")

    menu = QMenu()
    menu.setStyleSheet("""
        QMenu {
            background: #252532;
            color: white;
            padding: 6px;
        }
        QMenu::item {
            padding: 8px 22px;
        }
        QMenu::item:selected {
            background: #45384f;
        }
    """)

    open_action = panel.i18n.bind(QAction(menu),'visit',name=panel.spider.pet.name if panel.spider else 'Webby')
    open_action.triggered.connect(panel.open_panel)
    menu.addAction(open_action)

    menu.addSeparator()

    quit_action = panel.i18n.bind(QAction(menu),'quit')
    quit_action.triggered.connect(app.quit)
    menu.addAction(quit_action)

    tray.setContextMenu(menu)

    def tray_clicked(reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            panel.open_panel()

    tray.activated.connect(tray_clicked)
    tray.show()
    if not QSystemTrayIcon.isSystemTrayAvailable():
        panel.open_panel()

    # Referanslari koru
    tray.pet_menu = menu
    tray.pet_panel = panel
    tray.open_action = open_action
    if spider is not None:
        spider.tray=tray
        tray.setToolTip("DeskBug - "+spider.pet.name)
        panel.i18n.set_text(open_action,'visit',name=spider.pet.name)

    return panel, tray
