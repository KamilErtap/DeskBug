"""Lifecycle UI uses the existing panel refresh; no additional timer."""
import math
import time
from PySide6.QtWidgets import QFrame,QVBoxLayout,QLabel,QProgressBar,QDialog
from persistence import log

class LifecycleDialog(QDialog):
    def __init__(self,translator,action,name,seconds,parent=None):
        super().__init__(parent);self.setFixedWidth(344);self.i18n=translator
        translator.bind(self,'meta.'+action+'.title','setWindowTitle')
        layout=QVBoxLayout(self);layout.setContentsMargins(20,20,20,20);layout.setSpacing(12)
        self.description=translator.label('meta.'+action+'.explain',name=name,minutes=round(seconds/60,2))
        self.description.setWordWrap(True);layout.addWidget(self.description)
        self.cancel=translator.button('cancel');self.cancel.setDefault(True);self.cancel.clicked.connect(self.reject)
        self.confirm=translator.button('meta.start' if action=='start' else 'meta.emerge');self.confirm.clicked.connect(self.accept)
        layout.addWidget(self.cancel);layout.addWidget(self.confirm)
        translator.changed.connect(self.fit)
    def fit(self):
        self.ensurePolished();self.description.ensurePolished()
        self.description.setMinimumHeight(self.description.heightForWidth(304));self.adjustSize()
    def showEvent(self,event):super().showEvent(event);self.fit()

class MetamorphosisPanel(QFrame):
    def __init__(self,owner):
        super().__init__(owner);self.owner=owner;self.i18n=owner.i18n;self._last=0;self._busy=False
        self.setStyleSheet('MetamorphosisPanel { background: #282b26; border: 1px solid #45513e; border-radius: 8px; } MetamorphosisPanel QLabel { background: transparent; }')
        layout=QVBoxLayout(self);layout.setContentsMargins(12,12,12,12);layout.setSpacing(8)
        self.title=self.i18n.label('meta.title');self.title.setStyleSheet('font-size: 15px; color: #c6d2ad;')
        self.state_label=QLabel();self.state_label.setWordWrap(True)
        self.progress=QProgressBar();self.progress.setRange(0,1000);self.progress.setTextVisible(False);self.progress.setFixedHeight(7)
        self.remaining=QLabel();self.remaining.setWordWrap(True)
        self.button=self.i18n.button('meta.start');self.button.clicked.connect(self.request_transition)
        for widget in (self.title,self.state_label,self.progress,self.remaining,self.button):layout.addWidget(widget)
        self.i18n.changed.connect(lambda:self.refresh(force=True))
        self.refresh(force=True)

    def refresh(self, *, force=False):
        if not force and (not self.isVisible() or time.monotonic()-self._last<5):return
        self._last=time.monotonic()
        scene=self.owner.spider
        if scene is None:self.hide();return
        manager=scene.pet_manager
        try:
            state,cocoon=manager.metamorphosis.refresh(scene.pet.id)
            if state=='unavailable':self.hide();return
            self.show()
            self.i18n.set_text(self.state_label,'meta.'+state)
            self.progress.setVisible(cocoon is not None)
            if cocoon:
                self.progress.setValue(round(cocoon.observed_seconds/cocoon.duration_seconds*1000))
                seconds=math.ceil(max(0,cocoon.duration_seconds-cocoon.observed_seconds))
                minutes,seconds=divmod(seconds,60)
                self.i18n.set_text(self.remaining,'meta.remaining',minutes=minutes,seconds=seconds)
                if state=='ready_to_emerge':self.i18n.set_text(self.remaining,'meta.ready')
                if state=='butterfly':self.i18n.set_text(self.remaining,'meta.complete')
            else:self.i18n.set_text(self.remaining,'meta.requirement',level=manager.metamorphosis.minimum_level)
            self.button.setVisible(state!='butterfly')
            self.i18n.set_text(self.button,'meta.emerge' if state=='ready_to_emerge' else 'meta.developing' if state=='cocoon' else 'meta.start')
            self.button.setEnabled(state in ('ready_to_pupate','ready_to_emerge') and not self._busy and not manager.store.read_only)
            if manager.store.read_only:self.i18n.set_text(self.remaining,'meta.readonly')
        except (OSError,ValueError):
            self.i18n.set_text(self.remaining,'meta.error');self.button.setEnabled(False)

    def request_transition(self):
        if self._busy:return
        scene=self.owner.spider;service=scene.pet_manager.metamorphosis
        pet=scene.pet
        state,_=service.view(scene.pet.id)
        if state not in ('ready_to_pupate','ready_to_emerge'):return
        action='start' if state=='ready_to_pupate' else 'emerge'
        self._busy=True;self.button.setEnabled(False)
        dialog=LifecycleDialog(self.i18n,action,scene.pet.name,service.duration_seconds,self)
        try:
            if dialog.exec()==QDialog.DialogCode.Accepted:
                if scene.pet is not pet or scene.pet_manager.get(pet.id) is not pet:return
                try:
                    if action=='start':service.start(scene.pet.id,confirmed=True)
                    else:service.emerge(scene.pet.id,confirmed=True)
                    scene.refresh_form(emerging=action=='emerge')
                    self.owner.set_message('meta.started' if action=='start' else 'meta.emerged',name=scene.pet.name)
                except (OSError,ValueError):
                    log.exception('Metamorphosis transition failed');self.owner.set_message('meta.error')
        finally:
            dialog.deleteLater();self._busy=False;self.refresh(force=True)

    def showEvent(self,event):
        super().showEvent(event)
        # No recursive refresh/show calls; parent forces a refresh when binding.
