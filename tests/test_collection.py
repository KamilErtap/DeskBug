"""Read-only collection views, explicit activation and procedural portraits."""
import os
os.environ['QT_QPA_PLATFORM']='offscreen'
from datetime import datetime,timezone,timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import tempfile
import unittest
from PySide6.QtCore import Qt,QTimer,QCoreApplication,QEvent
from pet import WEBBY_ID
from pet_manager import PetManager
from localization import Translator
from collection_view import collection_query,lifecycle_state
from pets_panel import PetsPanel,OwnedPetCard,PetInspector
from pet_portrait import PetPortrait

START=datetime(2026,12,7,9,tzinfo=timezone.utc)

class CollectionFixtures:
    def populate(self,directory):
        self.now=START
        manager=PetManager(directory,clock=lambda:self.now)
        manager.nursery.incubation_seconds=1
        egg=manager.claim_starter_egg();self.now+=timedelta(seconds=1)
        self.cat=manager.hatch_egg(egg.id)
        self.butterfly=manager.create('caterpillar','İpek');manager.update(self.butterfly.id,level=7,xp=17,hunger=40,energy=33,happiness=77)
        manager.metamorphosis.duration_seconds=60
        manager.metamorphosis.start(self.butterfly.id,confirmed=True);self.now+=timedelta(seconds=60);manager.metamorphosis.emerge(self.butterfly.id,confirmed=True)
        self.cocoon=manager.create('caterpillar','Koza');manager.update(self.cocoon.id,level=5)
        manager.metamorphosis.start(self.cocoon.id,confirmed=True)
        manager.update(WEBBY_ID,level=10,xp=22,evolution_state={'specialization':'hunter'})
        self.manager=manager

class CollectionQueryTests(CollectionFixtures,unittest.TestCase):
    def setUp(self):self.temp=tempfile.TemporaryDirectory();self.populate(self.temp.name)
    def tearDown(self):self.temp.cleanup()
    def query(self,**options):return collection_query(self.manager.pets,now=self.now,minimum_level=5,**options)
    def test_contents_identity_and_acquisition_order(self):
        self.assertEqual([pet.id for pet in self.query()],[WEBBY_ID,self.cat.id,self.butterfly.id,self.cocoon.id])
        for pet in self.query():self.assertIs(pet,self.manager.get(pet.id))
    def test_all_sorts_are_stable_and_read_only(self):
        original=self.manager._payload();before=(Path(self.temp.name)/'pets.json').read_bytes()
        for mode,key in (('name',lambda p:p.name.casefold()),('species',lambda p:p.species),('level',lambda p:-p.level)):
            self.assertEqual(list(self.query(sort=mode)),sorted(self.manager.pets,key=key))
        self.assertEqual(self.manager._payload(),original)
        self.assertEqual([p.id for p in PetManager(self.temp.name).pets],[p.id for p in self.manager.pets])
        self.assertEqual((Path(self.temp.name)/'pets.json').read_bytes(),before)
    def test_species_and_lifecycle_filters(self):
        self.assertEqual([p.id for p in self.query(species='spider')],[WEBBY_ID])
        self.assertEqual(len(self.query(species='caterpillar')),3)
        self.assertEqual([p.id for p in self.query(stage='form:butterfly')],[self.butterfly.id])
        self.assertEqual([p.id for p in self.query(stage='form:cocoon')],[self.cocoon.id])
        self.assertEqual([p.id for p in self.query(stage='stage:Adult')],[WEBBY_ID])
        self.assertEqual(self.query(species='spider',stage='form:butterfly'),())
    def test_offline_readiness_filters_do_not_save_or_mutate(self):
        self.now+=timedelta(seconds=60)
        before=self.manager._payload()
        with patch.object(self.manager,'save') as save:
            self.assertEqual([p.id for p in self.query(stage='form:ready_to_emerge')],[self.cocoon.id])
            self.assertEqual(self.manager.get(self.cocoon.id).life_stage,'Cocoon')
        save.assert_not_called();self.assertEqual(self.manager._payload(),before)
    def test_invalid_query_options_and_empty_sequence(self):
        for arguments in ({'sort':'unknown'},{'species':'butterfly'},{'stage':'unknown'}):
            with self.assertRaises(ValueError):self.query(**arguments)
        self.assertEqual(collection_query((),now=self.now),())

class CollectionUiTests(CollectionFixtures,unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app=QApplication.instance() or QApplication([])
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.populate(self.temp.name);self.active=WEBBY_ID
        self.translator=Translator('en')
        def activate(identifier):self.manager.select(identifier);self.active=identifier
        self.panel=PetsPanel(self.manager,activate,lambda:self.active,translator=self.translator)
        self.panel.resize(344,520);self.panel.show();self.app.processEvents()
    def tearDown(self):
        self.panel.close();self.panel.deleteLater();QCoreApplication.sendPostedEvents(None,QEvent.Type.DeferredDelete);self.temp.cleanup()
    def select_combo(self,combo,value):combo.setCurrentIndex(combo.findData(value));self.app.processEvents()
    def test_inspection_is_separate_from_active_selection(self):
        before=(Path(self.temp.name)/'pets.json').read_bytes()
        self.assertTrue(self.panel.inspect(self.butterfly.id))
        self.assertEqual(self.panel.inspector.pet_id,self.butterfly.id)
        self.assertEqual(self.manager.selected_pet.id,WEBBY_ID)
        self.assertEqual(self.panel.inspector.name.text(),'İpek')
        self.assertIn('Butterfly',self.panel.inspector.details.text())
        self.assertEqual(self.panel.inspector.xp.value(),17)
        self.assertEqual(self.panel.inspector.needs['hunger'][1].value(),40)
        self.assertEqual((Path(self.temp.name)/'pets.json').read_bytes(),before)
        self.assertFalse(self.panel.inspect('missing'))
        self.assertEqual(self.panel.inspected_id,self.butterfly.id)
    def test_explicit_activation_persists_without_duplicates_or_changing_inspection(self):
        self.panel.inspect(self.cat.id);self.panel.inspector.button.click()
        self.assertEqual(self.active,self.cat.id);self.assertEqual(PetManager(self.temp.name).selected_pet.id,self.cat.id)
        self.assertEqual(len(self.manager.pets),4)
        self.panel.inspect(WEBBY_ID)
        self.assertEqual(self.active,self.cat.id)
        self.assertIn('Hunter',self.panel.inspector.status.text())
    def test_filter_sort_refresh_order_and_inspector_references(self):
        self.panel.inspect(self.cat.id)
        self.select_combo(self.panel.stage_filter,'form:butterfly')
        self.assertEqual(self.panel.visible_ids,(self.butterfly.id,))
        self.assertEqual(self.panel.inspector.pet_id,self.butterfly.id)
        self.select_combo(self.panel.species_filter,'spider')
        self.assertEqual(self.panel.visible_ids,());self.assertIsNone(self.panel.inspected_id)
        self.assertIsNone(self.panel.inspector.pet_id);self.assertTrue(self.panel.empty.isVisible())
        self.assertIn('No companions match',self.panel.empty.text())
        self.assertEqual(self.manager.selected_pet.id,WEBBY_ID)
        self.select_combo(self.panel.stage_filter,'all');self.select_combo(self.panel.species_filter,'all');self.select_combo(self.panel.sort_combo,'level')
        self.assertEqual(self.panel.visible_ids[0],WEBBY_ID)
        self.assertEqual(tuple(p.id for p in self.manager.pets),(WEBBY_ID,self.cat.id,self.butterfly.id,self.cocoon.id))
    def test_refresh_has_one_inspector_no_timers_and_no_new_cards(self):
        inspector=self.panel.inspector;cards={key:id(value) for key,value in self.panel.cards.items()}
        before=(Path(self.temp.name)/'pets.json').read_bytes()
        with patch.object(self.manager,'save') as save:
            for _ in range(30):self.panel.refresh();self.panel.inspect(self.cat.id);self.panel.show_list()
        save.assert_not_called()
        self.assertEqual(self.panel.findChildren(QTimer),[])
        self.assertEqual(len(self.panel.findChildren(PetInspector)),1)
        self.assertEqual(len(self.panel.findChildren(OwnedPetCard)),4)
        self.assertEqual(len(self.panel.findChildren(PetPortrait)),5)
        self.assertIs(self.panel.inspector,inspector)
        self.assertEqual({key:id(value) for key,value in self.panel.cards.items()},cards)
        self.assertEqual((Path(self.temp.name)/'pets.json').read_bytes(),before)
    def test_form_change_and_growth_update_portrait_and_details_in_place(self):
        self.panel.inspect(self.cocoon.id);portrait=self.panel.inspector.portrait;actor=portrait.actor
        self.now+=timedelta(seconds=60);self.panel.refresh()
        self.assertIn('Ready to emerge',self.panel.inspector.details.text())
        self.manager.metamorphosis.emerge(self.cocoon.id,confirmed=True);self.panel.refresh()
        self.assertIs(self.panel.inspector.portrait,portrait);self.assertIsNot(portrait.actor,actor)
        self.assertIn('Butterfly',self.panel.inspector.details.text())
        self.manager.update(self.cocoon.id,level=8,xp=29);self.panel.refresh()
        self.assertEqual(self.panel.inspector.xp.value(),29)
        self.assertEqual(len(self.manager.pets),4)
    def test_hatch_and_removed_records_update_without_duplicate_widgets(self):
        # A separate new profile has an unclaimed starter; exercising it does not
        # add an extra reward to the fixture's already-claimed collection.
        with tempfile.TemporaryDirectory() as directory:
            now=[START];manager=PetManager(directory,clock=lambda:now[0],incubation_seconds=1)
            panel=PetsPanel(manager,lambda _:None,lambda:WEBBY_ID)
            egg=manager.claim_starter_egg();now[0]+=timedelta(seconds=1);pet=manager.hatch_egg(egg.id)
            panel.refresh();panel.refresh();self.assertEqual(set(panel.cards),{WEBBY_ID,pet.id})
            from save_operations import SaveOperations
            panel.inspect(pet.id);SaveOperations(manager).new_game(confirmed=True);panel.refresh()
            QCoreApplication.sendPostedEvents(None,QEvent.Type.DeferredDelete)
            self.assertEqual(set(panel.cards),{WEBBY_ID});self.assertEqual(panel.inspector.pet_id,WEBBY_ID)
            panel.close();panel.deleteLater();QCoreApplication.sendPostedEvents(None,QEvent.Type.DeferredDelete)
    def test_empty_unbound_collection_is_localized(self):
        panel=PetsPanel(None,lambda _:None,lambda:None,translator=self.translator);panel.show();self.app.processEvents()
        self.assertTrue(panel.empty.isVisible());self.assertIn('No companions',panel.empty.text())
        self.translator.set_language('tr');self.assertIn('henüz dost yok',panel.empty.text())
        self.assertEqual(panel.visible_ids,());panel.close();panel.deleteLater()
    def test_unicode_runtime_localization_keeps_ids_names_and_query_values(self):
        self.panel.inspect(self.butterfly.id);self.select_combo(self.panel.sort_combo,'name')
        ids=self.panel.visible_ids;self.translator.set_language('tr');self.app.processEvents()
        self.assertEqual(self.panel.inspector.name.text(),'İpek');self.assertIn('Kelebek',self.panel.inspector.details.text())
        self.assertIn('Açlık',self.panel.inspector.needs['hunger'][0].text())
        self.assertEqual(self.panel.sort_combo.currentData(),'name');self.assertEqual(self.panel.visible_ids,ids)
        self.assertEqual(self.panel.inspector.back.text(),'Koleksiyona dön')
        self.assertEqual(self.manager.selected_pet.id,WEBBY_ID)
        self.panel.show_list();self.panel.filter_toggle.click();self.app.processEvents()
        self.assertGreater(self.panel.stage_filter.width(),250)
    def test_every_supported_form_has_a_distinct_nonempty_procedural_portrait(self):
        signatures=[]
        for identifier in (WEBBY_ID,self.cat.id,self.cocoon.id,self.butterfly.id):
            widget=self.panel.cards[identifier].portrait
            image=widget.grab().toImage();self.assertFalse(image.isNull());signatures.append(bytes(image.bits()))
        self.assertEqual(len(set(signatures)),4)
    def test_failed_activation_preserves_current_selection_and_detail_identity(self):
        self.panel.inspect(self.cat.id)
        with patch.object(self.manager.store,'save',return_value=False):self.panel.inspector.button.click()
        self.assertEqual(self.active,WEBBY_ID);self.assertEqual(self.manager.selected_pet.id,WEBBY_ID)
        self.assertEqual(self.panel.inspector.pet_id,self.cat.id)
        self.assertEqual(self.panel.inspector.feedback.text(),self.translator.text('owned.error'))

class CollectionDesktopIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app=QApplication.instance() or QApplication([])
    def test_inspection_preserves_actor_and_activation_reuses_native_window(self):
        from main import Spider
        from pet_panel import PetPanel
        with tempfile.TemporaryDirectory() as directory,patch.dict(os.environ,LOCALAPPDATA=directory),patch('main.get_desktop_icons',return_value=[]):
            scene=Spider();scene.timer.stop();scene.desktop_layer.stop();panel=PetPanel(scene);scene.pet_panel=panel
            cat=scene.pet_manager.create('caterpillar','Moss');panel.pets_panel.refresh()
            hwnd=int(scene.winId());timer_count=len(scene.findChildren(QTimer));scene.connect_web({'name':'a','x':20,'y':20});scene.connect_web({'name':'b','x':100,'y':100})
            panel.pets_panel.inspect(cat.id);self.assertEqual(scene.pet.id,WEBBY_ID)
            panel.pets_panel.inspector.button.click();self.assertEqual(scene.pet.id,cat.id)
            self.assertEqual(scene.web_edges,[])
            self.assertEqual(int(scene.winId()),hwnd)
            scene.desktop_layer.backend=SimpleNamespace(place_desktop=lambda _:True)
            for mode in ('desktop','overlay'):
                scene.settings.rendering_mode=mode;scene.apply_settings()
                self.assertTrue(scene.windowFlags() & Qt.WindowType.WindowTransparentForInput)
                self.assertEqual(bool(scene.windowFlags() & Qt.WindowType.WindowStaysOnTopHint),mode=='overlay')
            hwnd=int(scene.winId())
            panel.pets_panel.choose(WEBBY_ID)
            self.assertEqual(int(scene.winId()),hwnd)
            self.assertEqual(len(scene.findChildren(QTimer)),timer_count)
            self.assertEqual(scene.pet.id,WEBBY_ID)
            panel.stop_resources();scene.timer.stop();scene.desktop_layer.stop();panel.close();scene.close()

if __name__=='__main__':unittest.main()
