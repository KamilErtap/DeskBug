"""Static procedural portraits. No timers, windows, simulation or filesystem I/O."""
from types import SimpleNamespace
from PySide6.QtCore import Qt
from PySide6.QtGui import QPainter,QColor,QPen
from PySide6.QtWidgets import QWidget
from animation import CharacterAnimation
from species import definition_for_pet
from graphics import RENDERERS

class PetPortrait(QWidget):
    def __init__(self,translator,size=64,parent=None):
        super().__init__(parent);self.i18n=translator;self._key=None;self.actor=None;self.renderer=None
        self.setFixedSize(size,size)
    def set_pet(self,pet):
        if pet is None:
            self._key=None;self.actor=None;self.renderer=None
            self.i18n.bind(self,'collection.portrait.empty','setAccessibleName');self.update();return
        definition=definition_for_pet(pet)
        renderer=definition.capabilities.renderer if definition else None
        key=(pet.id,pet.level,renderer)
        form_key={'spider':'species.spider','caterpillar':'species.caterpillar','cocoon':'meta.cocoon','butterfly':'meta.butterfly'}.get(renderer,'stage.unknown')
        self.i18n.bind(self,'collection.portrait','setAccessibleName',name=pet.name,form=self.i18n.text(form_key))
        if key==self._key:return
        self._key=key;self.renderer=RENDERERS.get(renderer)
        if self.renderer:
            character=CharacterAnimation(pet.level,definition.animation_profile)
            character.advance(.27,'walking' if renderer=='butterfly' else 'idle',pet.level)
            self.actor=SimpleNamespace(x=0,y=0,heading=0 if renderer=='caterpillar' else -90,character=character)
        else:self.actor=None
        self.update()
    def paintEvent(self,event):
        painter=QPainter(self)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(QPen(QColor('#4a4053'),.8));painter.setBrush(QColor('#211e28'))
            painter.drawRoundedRect(self.rect().adjusted(1,1,-1,-1),12,12)
            painter.translate(self.width()/2,self.height()/2-2)
            painter.scale(self.width()/78,self.height()/78)
            if self.actor:self.renderer(self.actor,painter)
            else:
                painter.setPen(Qt.PenStyle.NoPen);painter.setBrush(QColor('#786c84'));painter.drawEllipse(-8,-8,16,16)
        finally:painter.end()
