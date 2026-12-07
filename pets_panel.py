"""One collection list and one reusable inspector, with no timers or save writes."""
import math
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QFrame,QScrollArea,QComboBox,QStackedWidget,QProgressBar,QSizePolicy
from localization import Translator
from persistence import log
from species import definition_for_pet
from evolution import SPECIALIZATION_BY_KEY
from progression import Progression
from graphics import RENDERERS
from pet_portrait import PetPortrait
from collection_view import collection_query,lifecycle_state,STAGE_FILTERS


def available(pet):
    definition=definition_for_pet(pet)
    return bool(definition and definition.desktop_ready and definition.capabilities.renderer in RENDERERS)


def stage_text(translator,pet,state):
    return translator.text('meta.'+state) if state in ('ready_to_pupate','cocoon','ready_to_emerge','butterfly') else translator.stage(pet.life_stage)


class OwnedPetCard(QFrame):
    def __init__(self,pet,activate,parent,inspect=None):
        super().__init__(parent);self.i18n=parent.i18n
        self.setStyleSheet('OwnedPetCard { background: #28232f; border: 1px solid #44394e; border-radius: 10px; } OwnedPetCard QLabel { background: transparent; }')
        layout=QVBoxLayout(self);layout.setContentsMargins(12,12,12,12);layout.setSpacing(8)
        heading=QHBoxLayout();heading.setSpacing(12)
        self.portrait=PetPortrait(self.i18n,parent=self);heading.addWidget(self.portrait)
        text=QVBoxLayout();text.setSpacing(4)
        self.name=QLabel();self.name.setTextFormat(Qt.TextFormat.PlainText);self.name.setWordWrap(True)
        self.name.setStyleSheet('font-size: 16px; color: #d5c2e4; font-weight: bold;')
        self.details=QLabel();self.details.setWordWrap(True);self.details.setStyleSheet('font-size: 11px;')
        self.active_tag=self.i18n.label('collection.active');self.active_tag.setStyleSheet('font-size: 10px; color: #b8c9a5;')
        for widget in (self.name,self.details,self.active_tag):text.addWidget(widget)
        heading.addLayout(text,1);layout.addLayout(heading)
        self.needs=QLabel();self.needs.setWordWrap(True);self.needs.setStyleSheet('font-size: 10px; color: #b5a7bf;');layout.addWidget(self.needs)
        actions=QHBoxLayout();actions.setSpacing(8)
        self.inspect_button=self.i18n.button('collection.inspect');self.inspect_button.clicked.connect(lambda:inspect(pet.id) if inspect else None)
        self.button=QPushButton();self.button.clicked.connect(lambda:activate(pet.id))
        actions.addWidget(self.inspect_button);actions.addWidget(self.button,1);layout.addLayout(actions)

    def refresh(self,pet,active,read_only,state='unavailable'):
        self.name.setText(pet.name);self.portrait.set_pet(pet);self.active_tag.setVisible(active)
        self.i18n.set_text(self.details,'owned.details',species=self.i18n.pet_species(pet),level=pet.level,stage=stage_text(self.i18n,pet,state))
        self.i18n.set_text(self.needs,'owned.needs',food=100-pet.hunger,energy=pet.energy,happiness=pet.happiness)
        self.i18n.set_text(self.button,'owned.active' if active else 'owned.activate' if available(pet) else 'owned.unavailable')
        self.button.setEnabled(available(pet) and not active and not read_only)


class PetInspector(QWidget):
    def __init__(self,owner):
        super().__init__(owner);self.owner=owner;self.i18n=owner.i18n;self.pet_id=None
        outer=QVBoxLayout(self);outer.setContentsMargins(0,0,0,0)
        scroll=QScrollArea();scroll.setWidgetResizable(True);scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content=QWidget();scroll.setWidget(content);outer.addWidget(scroll)
        layout=QVBoxLayout(content);layout.setContentsMargins(20,16,20,18);layout.setSpacing(10)
        self.back=self.i18n.button('collection.back');self.back.clicked.connect(owner.show_list);layout.addWidget(self.back)
        self.feedback=QLabel();self.feedback.setWordWrap(True);layout.addWidget(self.feedback)
        self.portrait=PetPortrait(self.i18n,88,self);layout.addWidget(self.portrait,0,Qt.AlignmentFlag.AlignHCenter)
        self.name=QLabel();self.name.setTextFormat(Qt.TextFormat.PlainText);self.name.setWordWrap(True);self.name.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.name.setStyleSheet('font-size: 23px; color: #d5c2e4; font-weight: bold;');layout.addWidget(self.name)
        self.details=QLabel();self.details.setWordWrap(True);self.details.setAlignment(Qt.AlignmentFlag.AlignCenter);layout.addWidget(self.details)
        self.active_tag=self.i18n.label('collection.active');self.active_tag.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.active_tag.setStyleSheet('font-size: 10px; color: #b8c9a5;');layout.addWidget(self.active_tag)
        self.xp=QProgressBar();layout.addWidget(self.xp)
        self.needs={}
        for field in ('hunger','energy','happiness'):
            label=QLabel();bar=QProgressBar();bar.setRange(0,100);bar.setTextVisible(False);bar.setFixedHeight(7)
            if field=='hunger':bar.setStyleSheet('QProgressBar::chunk { background: #b78b9c; border-radius: 3px; }')
            layout.addWidget(label);layout.addWidget(bar);self.needs[field]=(label,bar)
        self.status=QLabel();self.status.setWordWrap(True);self.status.setStyleSheet('font-size: 12px; color: #b5a7bf;');layout.addWidget(self.status)
        self.button=QPushButton();self.button.clicked.connect(lambda:owner.choose(self.pet_id));layout.addWidget(self.button)
        layout.addStretch()

    def clear(self):
        self.pet_id=None;self.portrait.set_pet(None);self.name.clear();self.details.clear();self.status.clear();self.button.setEnabled(False)
        self.xp.setValue(0);self.active_tag.hide()
        for label,bar in self.needs.values():label.clear();bar.setValue(0)

    def refresh(self,pet,active,read_only,state,cocoon):
        self.pet_id=pet.id;self.name.setText(pet.name);self.portrait.set_pet(pet);self.active_tag.setVisible(active)
        self.i18n.set_text(self.details,'owned.details',species=self.i18n.pet_species(pet),level=pet.level,stage=stage_text(self.i18n,pet,state))
        progression=Progression(pet=pet)
        required=progression.required_xp();self.xp.setRange(0,required);self.xp.setValue(min(pet.xp,required))
        self.i18n.bind(self.xp,'xp','setFormat',xp=pet.xp,required=required)
        for field,(label,bar) in self.needs.items():
            value=getattr(pet,field);key='collection.hunger' if field=='hunger' else field
            self.i18n.set_text(label,'collection.need',label=self.i18n.text(key),value=value);bar.setValue(value)
        definition=definition_for_pet(pet)
        if state in ('caterpillar','ready_to_pupate'):
            self.i18n.set_text(self.status,'meta.requirement' if state=='caterpillar' else 'meta.ready_to_pupate',level=self.owner.manager.metamorphosis.minimum_level)
        elif state=='cocoon':
            seconds=math.ceil(cocoon.duration_seconds-cocoon.observed_seconds);minutes,seconds=divmod(seconds,60)
            self.i18n.set_text(self.status,'meta.remaining',minutes=minutes,seconds=seconds)
        elif state=='ready_to_emerge':self.i18n.set_text(self.status,'meta.ready')
        elif state=='butterfly':self.i18n.set_text(self.status,'meta.complete')
        elif definition and definition.capabilities.specialization:
            path=pet.evolution_state.get('specialization')
            known=SPECIALIZATION_BY_KEY.get(path) if isinstance(path,str) else None
            if known:self.i18n.set_text(self.status,'collection.specialization',path=self.i18n.text('path.'+path))
            elif path is not None:self.i18n.set_text(self.status,'path.unknown')
            else:self.i18n.set_text(self.status,'collection.no_path' if pet.level>=10 else 'collection.path_level')
        else:self.i18n.set_text(self.status,'owned.unavailable')
        self.i18n.set_text(self.button,'owned.active' if active else 'owned.activate' if available(pet) else 'owned.unavailable')
        self.button.setEnabled(available(pet) and not active and not read_only)


class PetsPanel(QWidget):
    def __init__(self,manager,activate,active_id,parent=None, *, translator=None):
        super().__init__(parent);self.i18n=translator or Translator(parent=self)
        self.manager=manager;self.activate=activate;self.active_id=active_id;self.cards={}
        self.inspected_id=None;self.visible_ids=();self._layout_order=();self._refreshing=False
        outer=QVBoxLayout(self);outer.setContentsMargins(0,0,0,0)
        self.stack=QStackedWidget();outer.addWidget(self.stack)
        self.list_page=QWidget();self.stack.addWidget(self.list_page)
        page=QVBoxLayout(self.list_page);page.setContentsMargins(0,0,0,0)
        scroll=QScrollArea();scroll.setWidgetResizable(True);scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content=QWidget();scroll.setWidget(content);page.addWidget(scroll)
        layout=QVBoxLayout(content);layout.setContentsMargins(20,16,20,18);layout.setSpacing(10)
        title=self.i18n.label('collection.title');title.setWordWrap(True);title.setStyleSheet('font-size: 21px; color: #c4aedb; font-weight: bold;')
        intro=self.i18n.label('collection.intro');intro.setWordWrap(True);intro.setStyleSheet('font-size: 12px; color: #b5a7bf;')
        layout.addWidget(title);layout.addWidget(intro)
        self.filter_toggle=self.i18n.button('collection.controls')
        self.filter_toggle.setCheckable(True);layout.addWidget(self.filter_toggle)
        self.filter_box=QWidget();filters=QVBoxLayout(self.filter_box);filters.setContentsMargins(0,0,0,0);filters.setSpacing(6)
        self.filter_toggle.toggled.connect(self.filter_box.setVisible)
        layout.addWidget(self.filter_box);self.filter_box.hide()
        self.species_filter=QComboBox();self.stage_filter=QComboBox();self.sort_combo=QComboBox()
        self.species_filter.setMinimumWidth(0);self.stage_filter.setMinimumWidth(0)
        self.species_filter.addItem('', 'all');self.i18n.bind(self.species_filter,'collection.all',('item',0))
        for value in ('spider','caterpillar'):
            self.species_filter.addItem('',value);self.i18n.bind(self.species_filter,'species.'+value,('item',self.species_filter.count()-1))
        for value in STAGE_FILTERS:
            if value=='all':key='collection.all'
            else:
                kind,name=value.split(':',1)
                if kind=='stage':key='stage.'+{'Baby':'baby','Juvenile':'juvenile','Adult':'adult','Young':'young','Growing':'growing','Mature':'mature'}[name]
                else:key={'caterpillar':'collection.larvae','cocoon':'collection.cocoons'}.get(name,'meta.'+name)
            self.stage_filter.addItem('',value);self.i18n.bind(self.stage_filter,key,('item',self.stage_filter.count()-1))
        for value in ('acquisition','name','species','level'):
            self.sort_combo.addItem('',value);self.i18n.bind(self.sort_combo,'collection.sort.'+value,('item',self.sort_combo.count()-1))
        for combo,key in ((self.species_filter,'collection.species'),(self.stage_filter,'collection.stage'),(self.sort_combo,'collection.sort')):
            self.i18n.bind(combo,key,'setAccessibleName');combo.setStyleSheet('QComboBox { background: #302a3b; padding: 6px; border: 1px solid #494051; border-radius: 6px; }')
            combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            combo.setMinimumContentsLength(4)
            combo.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Fixed)
            combo.currentIndexChanged.connect(self.refresh)
        for key,combo in (('collection.species',self.species_filter),('collection.stage',self.stage_filter),('collection.sort',self.sort_combo)):
            label=self.i18n.label(key);label.setWordWrap(True);filters.addWidget(label);filters.addWidget(combo)
        self.count=QLabel();self.count.setStyleSheet('font-size: 11px; color: #b5a7bf;');layout.addWidget(self.count)
        self.empty=QLabel();self.empty.setWordWrap(True);layout.addWidget(self.empty)
        self.feedback=QLabel();self.feedback.setWordWrap(True)
        self.cards_host=QWidget();self.cards_host.i18n=self.i18n;self.cards_layout=QVBoxLayout(self.cards_host);self.cards_layout.setContentsMargins(0,0,0,0);self.cards_layout.setSpacing(10)
        layout.addWidget(self.cards_host);layout.addWidget(self.feedback);layout.addStretch()
        self.inspector=PetInspector(self);self.stack.addWidget(self.inspector)
        self.i18n.changed.connect(self.refresh);self.refresh()

    def refresh(self):
        if self._refreshing:return
        self._refreshing=True
        try:
            pets=tuple(self.manager.pets) if self.manager is not None else ()
            owned={pet.id:pet for pet in pets}
            for identifier in set(self.cards)-set(owned):
                card=self.cards.pop(identifier);self.cards_layout.removeWidget(card);card.hide();card.deleteLater()
            if self.manager is not None:
                now=self.manager.metamorphosis.clock();minimum=self.manager.metamorphosis.minimum_level
                visible=collection_query(pets,species=self.species_filter.currentData(),stage=self.stage_filter.currentData(),sort=self.sort_combo.currentData(),now=now,minimum_level=minimum)
            else:visible=();now=None;minimum=5
            self.visible_ids=tuple(pet.id for pet in visible)
            self.i18n.set_text(self.filter_toggle,'collection.controls.active' if self.species_filter.currentData()!='all' or self.stage_filter.currentData()!='all' or self.sort_combo.currentData()!='acquisition' else 'collection.controls')
            for combo in (self.species_filter,self.stage_filter,self.sort_combo):combo.setToolTip(combo.currentText())
            active=self.active_id()
            states={pet.id:lifecycle_state(pet,now,minimum) for pet in pets}
            for pet in pets:
                if pet.id not in self.cards:self.cards[pet.id]=OwnedPetCard(pet,self.choose,self.cards_host,self.inspect)
                self.cards[pet.id].refresh(pet,pet.id==active,self.manager.store.read_only,states[pet.id][0])
                self.cards[pet.id].setVisible(pet.id in self.visible_ids)
            if self._layout_order!=self.visible_ids:
                for card in self.cards.values():self.cards_layout.removeWidget(card)
                for identifier in self.visible_ids:self.cards_layout.addWidget(self.cards[identifier])
                self._layout_order=self.visible_ids
            if self.inspected_id not in self.visible_ids:self.inspected_id=active if active in self.visible_ids else self.visible_ids[0] if self.visible_ids else None
            self.empty.setVisible(not visible)
            self.i18n.set_text(self.empty,'collection.empty' if not pets else 'collection.no_match')
            self.i18n.set_text(self.count,'collection.count',visible=len(visible),total=len(pets))
            if self.inspected_id is None:
                self.inspector.clear();self.show_list()
            else:
                pet=owned[self.inspected_id]
                self.inspector.refresh(pet,pet.id==active,self.manager.store.read_only,*states[pet.id])
        except (ValueError,KeyError) as error:
            log.warning('Collection view unavailable: %s',error)
            self.i18n.set_text(self.feedback,'owned.error')
        finally:self._refreshing=False

    def inspect(self,pet_id):
        if self.manager is None or self.manager.get(pet_id) is None or pet_id not in self.visible_ids:return False
        self.inspected_id=pet_id;self.refresh();self.stack.setCurrentWidget(self.inspector);return True

    def show_list(self):self.stack.setCurrentWidget(self.list_page)

    def choose(self,pet_id):
        try:
            if self.manager is None or self.manager.get(pet_id) is None:raise KeyError(pet_id)
            self.activate(pet_id)
            for feedback in (self.feedback,self.inspector.feedback):self.i18n.set_text(feedback,'owned.ready')
        except (OSError,ValueError,KeyError) as error:
            log.warning('Pet selection failed: %s',error)
            for feedback in (self.feedback,self.inspector.feedback):self.i18n.set_text(feedback,'owned.error')
        self.refresh()

    def showEvent(self,event):super().showEvent(event);self.refresh()
