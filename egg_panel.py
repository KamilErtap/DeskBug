"""Compact, low-frequency nursery UI. It never allocates a desktop renderer."""
import math
from PySide6.QtCore import Qt, QTimer, QRectF
from PySide6.QtGui import QPainter, QColor, QPen, QRadialGradient
from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel, QPushButton, QProgressBar, QFrame, QScrollArea
from species import SPECIES


class EggGlyph(QWidget):
    def __init__(self,parent=None):
        super().__init__(parent)
        self.setFixedHeight(92)
        self.setAccessibleName('A speckled moss-green egg')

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
        self.setStyleSheet('EggCard { background: #28232f; border: 1px solid #44394e; border-radius: 10px; } EggCard QLabel { background: transparent; }')
        layout=QVBoxLayout(self);layout.setContentsMargins(14,14,14,14);layout.setSpacing(9)
        self.title=QLabel();self.title.setStyleSheet('font-size: 16px; color: #d5c2e4; font-weight: bold;')
        self.detail=QLabel();self.detail.setStyleSheet('font-size: 11px; color: #b4a6bd;');self.detail.setWordWrap(True)
        self.progress=QProgressBar();self.progress.setRange(0,1000);self.progress.setTextVisible(False);self.progress.setFixedHeight(7)
        self.remaining=QLabel();self.remaining.setWordWrap(True)
        self.button=QPushButton('Hatch')
        self.button.setAccessibleName('Hatch '+SPECIES[egg.species_id].display_name)
        self.button.clicked.connect(lambda: hatch(egg.id))
        for widget in (self.title,self.detail,self.progress,self.remaining,self.button):layout.addWidget(widget)

    def update_egg(self,egg,now,read_only,pet_name=None):
        self.title.setText(SPECIES[egg.species_id].display_name+' egg')
        self.detail.setText(' · '.join(value for value in (egg.rarity,egg.visual_variant) if value) or 'A new little beginning')
        self.progress.setValue(round(egg.progress(now)*1000))
        if egg.status=='hatched':
            self.remaining.setText(f'{pet_name or "Your companion"} has hatched! Safely stored in your pet collection. Webby remains on the desktop.')
            self.button.setText('Hatched');self.button.setEnabled(False)
        elif egg.status=='ready':
            self.remaining.setText('Ready to meet you. Hatch whenever you’re ready.')
            self.button.setText('Hatch');self.button.setEnabled(not read_only)
        else:
            seconds=math.ceil(egg.remaining(now));minutes,seconds=divmod(seconds,60)
            self.remaining.setText(f'{minutes}m {seconds:02d}s remaining · grows while DeskBug is closed')
            self.button.setText('Incubating');self.button.setEnabled(False)


class EggsPanel(QWidget):
    def __init__(self,manager=None,parent=None):
        super().__init__(parent)
        self.manager=manager
        self.cards={}
        self._refresh_failed=False
        outer=QVBoxLayout(self);outer.setContentsMargins(0,0,0,0)
        scroll=QScrollArea();scroll.setWidgetResizable(True);scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content=QWidget();scroll.setWidget(content);outer.addWidget(scroll)
        layout=QVBoxLayout(content);layout.setContentsMargins(20,18,20,18);layout.setSpacing(12)
        heading=QLabel('A little life, waiting');heading.setStyleSheet('font-size: 21px; color: #c4aedb; font-weight: bold;');heading.setWordWrap(True)
        intro=QLabel('A quiet nursery for future companions. Eggs keep growing while you’re away.');intro.setWordWrap(True);intro.setStyleSheet('color: #b5a7bf; font-size: 12px;')
        self.empty=QLabel('Your nursery is quiet.\nClaim one starter caterpillar egg to begin.');self.empty.setWordWrap(True);self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.claim=QPushButton('Claim Starter Egg');self.claim.clicked.connect(self.claim_starter)
        self.claim.setToolTip('One complimentary caterpillar egg per saved collection.')
        self.feedback=QLabel();self.feedback.setWordWrap(True);self.feedback.setStyleSheet('color: #c4aedb; font-size: 12px;')
        self.cards_host=QWidget();self.cards_layout=QVBoxLayout(self.cards_host);self.cards_layout.setContentsMargins(0,0,0,0);self.cards_layout.setSpacing(12)
        for widget in (heading,intro,EggGlyph(self),self.empty,self.cards_host,self.claim,self.feedback):layout.addWidget(widget)
        layout.addStretch()
        self.timer=QTimer(self);self.timer.setInterval(5000);self.timer.timeout.connect(self.refresh)
        self.refresh()

    def refresh(self):
        if self.manager is None:
            self.claim.setEnabled(False);self.feedback.setText('Open this panel with the desktop companion to use the nursery.')
            return
        try:
            now=self.manager.nursery.clock()
            eggs=self.manager.nursery.refresh(now)
            claimed=self.manager.nursery.starter_claimed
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
            if self.manager.store.read_only:self.feedback.setText('This collection is read-only. Egg actions are unavailable.')
        except (OSError,ValueError,KeyError) as error:
            self._refresh_failed=True
            self.claim.setEnabled(False)
            for card in self.cards.values():card.button.setEnabled(False)
            self.feedback.setText('Nursery unavailable: '+str(error)+'. Existing pets are preserved.')

    def claim_starter(self):
        self.claim.setEnabled(False)
        try:
            self.manager.claim_starter_egg()
            self.feedback.setText('A caterpillar egg is nestled in. You’ll choose when to hatch it.')
        except (OSError,ValueError) as error:
            self.feedback.setText(str(error))
        self.refresh()

    def hatch(self,egg_id):
        if egg_id in self.cards:self.cards[egg_id].button.setEnabled(False)
        try:
            pet=self.manager.hatch_egg(egg_id)
            self.feedback.setText(f'Welcome, {pet.name}. Your new companion is saved; Webby stays on the desktop.')
        except (OSError,ValueError,KeyError) as error:
            self.feedback.setText(str(error))
        self.refresh()

    def showEvent(self,event):
        super().showEvent(event);self.refresh();self.timer.start()

    def hideEvent(self,event):
        self.timer.stop();super().hideEvent(event)

    def stop(self):
        self.timer.stop()
