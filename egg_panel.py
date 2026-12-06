"""Compact, low-frequency nursery UI. It never allocates a desktop renderer."""
import math
from PySide6.QtCore import Qt, QTimer, QRectF
from PySide6.QtGui import QPainter, QColor, QPen, QRadialGradient
from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel, QPushButton, QProgressBar, QFrame, QScrollArea
from species import SPECIES
from localization import Translator, MESSAGES
from persistence import log


class EggGlyph(QWidget):
    def __init__(self,parent=None,translator=None):
        super().__init__(parent)
        self.i18n=translator or Translator(parent=self)
        self.setFixedHeight(92)
        self.i18n.bind(self,'egg.art','setAccessibleName')

    def paintEvent(self,event):
        painter=QPainter(self)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.translate(self.width()/2,46)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(154,134,177,20))
            painter.drawEllipse(QRectF(-31,25,62,8))
            gradient=QRadialGradient(-9,-12,42)
            gradient.setColorAt(0,QColor('#c6cfb1'))
            gradient.setColorAt(1,QColor('#6c7c68'))
            painter.setBrush(gradient)
            painter.setPen(QPen(QColor('#b3bea1'),.8))
            painter.drawEllipse(QRectF(-22,-32,44,63))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(74,88,71,95))
            for x,y,radius in ((-8,-14,2),(9,-4,1.5),(-11,8,1.4),(5,17,2),(-2,3,1),(9,-20,1)):
                painter.drawEllipse(QRectF(x-radius,y-radius,radius*2,radius*2))
        finally:painter.end()


class EggCard(QFrame):
    def __init__(self,egg,hatch,parent):
        super().__init__(parent)
        self.i18n=parent.i18n
        self.setStyleSheet('EggCard { background: #28232f; border: 1px solid #44394e; border-radius: 10px; } EggCard QLabel { background: transparent; }')
        layout=QVBoxLayout(self);layout.setContentsMargins(14,14,14,14);layout.setSpacing(9)
        self.title=QLabel();self.title.setStyleSheet('font-size: 16px; color: #d5c2e4; font-weight: bold;')
        self.detail=QLabel();self.detail.setStyleSheet('font-size: 11px; color: #b4a6bd;');self.detail.setWordWrap(True)
        self.progress=QProgressBar();self.progress.setRange(0,1000);self.progress.setTextVisible(False);self.progress.setFixedHeight(7)
        self.remaining=QLabel();self.remaining.setWordWrap(True)
        self.button=self.i18n.button('egg.hatch')
        self.i18n.bind(self.button,'egg.hatch.label','setAccessibleName',species=self.i18n.species(egg.species_id))
        self.button.clicked.connect(lambda: hatch(egg.id))
        for widget in (self.title,self.detail,self.progress,self.remaining,self.button):layout.addWidget(widget)

    def update_egg(self,egg,now,read_only,pet_name=None):
        self.i18n.bind(self.button,'egg.hatch.label','setAccessibleName',species=self.i18n.species(egg.species_id))
        self.i18n.set_text(self.title,'egg.title',species=self.i18n.species(egg.species_id))
        self.detail.setText(' · '.join(self.i18n.text(key) if key in MESSAGES else value for value,key in ((egg.rarity,'rarity.'+str(egg.rarity).lower()),(egg.visual_variant,'variant.'+str(egg.visual_variant))) if value) or self.i18n.text('egg.beginning'))
        self.progress.setValue(round(egg.progress(now)*1000))
        if egg.status=='hatched':
            self.i18n.set_text(self.remaining,'egg.done',name=pet_name or self.i18n.species(egg.species_id))
            self.i18n.set_text(self.button,'egg.hatched');self.button.setEnabled(False)
        elif egg.status=='ready':
            self.i18n.set_text(self.remaining,'egg.ready')
            self.i18n.set_text(self.button,'egg.hatch');self.button.setEnabled(not read_only)
        else:
            seconds=math.ceil(egg.remaining(now));minutes,seconds=divmod(seconds,60)
            self.i18n.set_text(self.remaining,'egg.remaining',minutes=minutes,seconds=seconds)
            self.i18n.set_text(self.button,'egg.incubating');self.button.setEnabled(False)


class EggsPanel(QWidget):
    def __init__(self,manager=None,parent=None, *, translator=None):
        super().__init__(parent)
        self.manager=manager
        self.i18n=translator or Translator(parent=self)
        self.cards={}
        self._refresh_failed=False
        outer=QVBoxLayout(self);outer.setContentsMargins(0,0,0,0)
        scroll=QScrollArea();scroll.setWidgetResizable(True);scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content=QWidget();scroll.setWidget(content);outer.addWidget(scroll)
        layout=QVBoxLayout(content);layout.setContentsMargins(20,18,20,18);layout.setSpacing(12)
        heading=self.i18n.label('nursery.title');heading.setStyleSheet('font-size: 21px; color: #c4aedb; font-weight: bold;');heading.setWordWrap(True)
        intro=self.i18n.label('nursery.intro');intro.setWordWrap(True);intro.setStyleSheet('color: #b5a7bf; font-size: 12px;')
        self.empty=self.i18n.label('nursery.empty');self.empty.setWordWrap(True);self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.claim=self.i18n.button('egg.claim');self.claim.clicked.connect(self.claim_starter)
        self.i18n.bind(self.claim,'egg.claim.tip','setToolTip')
        self.feedback=QLabel();self.feedback.setWordWrap(True);self.feedback.setStyleSheet('color: #c4aedb; font-size: 12px;')
        self.cards_host=QWidget();self.cards_host.i18n=self.i18n;self.cards_layout=QVBoxLayout(self.cards_host);self.cards_layout.setContentsMargins(0,0,0,0);self.cards_layout.setSpacing(12)
        for widget in (heading,intro,EggGlyph(self,self.i18n),self.empty,self.cards_host,self.claim,self.feedback):layout.addWidget(widget)
        layout.addStretch()
        self.timer=QTimer(self);self.timer.setInterval(5000);self.timer.timeout.connect(self.refresh)
        self.i18n.changed.connect(self.refresh)
        self.refresh()

    def refresh(self):
        if self.manager is None:
            self.claim.setEnabled(False);self.i18n.set_text(self.feedback,'nursery.offline')
            return
        try:
            now=self.manager.nursery.clock()
            eggs=self.manager.nursery.refresh(now)
            claimed=self.manager.nursery.starter_claimed
            for identifier in set(self.cards)-{egg.id for egg in eggs}:
                card=self.cards.pop(identifier);self.cards_layout.removeWidget(card);card.deleteLater()
            if self._refresh_failed:self.feedback.clear()
            self._refresh_failed=False
            self.claim.setVisible(not claimed);self.claim.setEnabled(not self.manager.store.read_only)
            self.empty.setVisible(not eggs)
            for egg in eggs:
                if egg.id not in self.cards:
                    self.cards[egg.id]=EggCard(egg,self.hatch,self.cards_host)
                    self.cards_layout.addWidget(self.cards[egg.id])
                pet=self.manager.get(egg.linked_pet_id) if egg.linked_pet_id else None
                self.cards[egg.id].update_egg(egg,now,self.manager.store.read_only,pet.name if pet else None)
            if self.manager.store.read_only:self.i18n.set_text(self.feedback,'nursery.readonly')
        except (OSError,ValueError,KeyError) as error:
            self._refresh_failed=True
            self.claim.setEnabled(False)
            for card in self.cards.values():card.button.setEnabled(False)
            self.i18n.set_text(self.feedback,'nursery.error')

    def claim_starter(self):
        self.claim.setEnabled(False)
        try:
            self.manager.claim_starter_egg()
            self.i18n.set_text(self.feedback,'egg.claimed')
        except (OSError,ValueError) as error:
            log.warning('Nursery action failed: %s',error)
            self.i18n.set_text(self.feedback,'error.save')
        self.refresh()

    def hatch(self,egg_id):
        if egg_id in self.cards:self.cards[egg_id].button.setEnabled(False)
        try:
            pet=self.manager.hatch_egg(egg_id)
            self.i18n.set_text(self.feedback,'egg.welcome',name=pet.name)
        except (OSError,ValueError,KeyError) as error:
            log.warning('Nursery action failed: %s',error)
            self.i18n.set_text(self.feedback,'error.save')
        self.refresh()

    def showEvent(self,event):
        super().showEvent(event);self.refresh();self.timer.start()

    def hideEvent(self,event):
        self.timer.stop();super().hideEvent(event)

    def stop(self):
        self.timer.stop()
