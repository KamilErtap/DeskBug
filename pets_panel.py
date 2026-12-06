"""Owned pet cards; uses the parent panel's existing refresh, no extra timers."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget,QVBoxLayout,QLabel,QPushButton,QFrame,QScrollArea
from species import SPECIES
from localization import Translator
from persistence import log

class OwnedPetCard(QFrame):
    def __init__(self,pet,activate,parent):
        super().__init__(parent)
        self.i18n=parent.i18n
        self.setStyleSheet('OwnedPetCard { background: #28232f; border: 1px solid #44394e; border-radius: 10px; } OwnedPetCard QLabel { background: transparent; }')
        layout=QVBoxLayout(self);layout.setContentsMargins(14,12,14,12);layout.setSpacing(8)
        self.name=QLabel();self.name.setWordWrap(True);self.name.setStyleSheet('font-size: 18px; color: #d5c2e4; font-weight: bold;')
        self.details=QLabel();self.details.setWordWrap(True)
        self.needs=QLabel();self.needs.setWordWrap(True);self.needs.setStyleSheet('font-size: 11px; color: #b5a7bf;')
        self.button=QPushButton();self.button.clicked.connect(lambda:activate(pet.id))
        for widget in (self.name,self.details,self.needs,self.button):layout.addWidget(widget)

    def refresh(self,pet,active,read_only):
        definition=SPECIES.get(pet.species)
        self.name.setText(pet.name)
        self.i18n.set_text(self.details,'owned.details',species=self.i18n.species(pet.species),level=pet.level,stage=self.i18n.stage(pet.life_stage))
        self.i18n.set_text(self.needs,'owned.needs',food=100-pet.hunger,energy=pet.energy,happiness=pet.happiness)
        available=bool(definition and definition.desktop_ready)
        self.i18n.set_text(self.button,'owned.active' if active else 'owned.activate' if available else 'owned.unavailable')
        self.button.setEnabled(available and not active and not read_only)

class PetsPanel(QWidget):
    def __init__(self,manager,activate,active_id,parent=None, *, translator=None):
        super().__init__(parent)
        self.i18n=translator or Translator(parent=self)
        self.manager=manager;self.activate=activate;self.active_id=active_id;self.cards={}
        outer=QVBoxLayout(self);outer.setContentsMargins(0,0,0,0)
        scroll=QScrollArea();scroll.setWidgetResizable(True);scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content=QWidget();scroll.setWidget(content);outer.addWidget(scroll)
        layout=QVBoxLayout(content);layout.setContentsMargins(20,18,20,18);layout.setSpacing(12)
        title=self.i18n.label('owned.title');title.setWordWrap(True);title.setStyleSheet('font-size: 21px; color: #c4aedb; font-weight: bold;')
        intro=self.i18n.label('owned.intro');intro.setWordWrap(True);intro.setStyleSheet('font-size: 12px; color: #b5a7bf;')
        self.feedback=QLabel();self.feedback.setWordWrap(True)
        layout.addWidget(title);layout.addWidget(intro)
        self.cards_host=QWidget();self.cards_host.i18n=self.i18n;self.cards_layout=QVBoxLayout(self.cards_host);self.cards_layout.setContentsMargins(0,0,0,0);self.cards_layout.setSpacing(12)
        layout.addWidget(self.cards_host);layout.addWidget(self.feedback);layout.addStretch()
        self.i18n.changed.connect(self.refresh)
        self.refresh()

    def refresh(self):
        if self.manager is None:return
        active=self.active_id()
        for identifier in set(self.cards)-{pet.id for pet in self.manager.pets}:
            card=self.cards.pop(identifier);self.cards_layout.removeWidget(card);card.deleteLater()
        for pet in self.manager.pets:
            if pet.id not in self.cards:
                self.cards[pet.id]=OwnedPetCard(pet,self.choose,self.cards_host)
                self.cards_layout.addWidget(self.cards[pet.id])
            self.cards[pet.id].refresh(pet,pet.id==active,self.manager.store.read_only)

    def choose(self,pet_id):
        try:
            self.activate(pet_id)
            self.i18n.set_text(self.feedback,'owned.ready')
        except (OSError,ValueError,KeyError) as error:
            log.warning('Pet selection failed: %s',error)
            self.i18n.set_text(self.feedback,'owned.error')
        self.refresh()

    def showEvent(self,event):
        super().showEvent(event);self.refresh()
