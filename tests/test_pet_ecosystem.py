"""Collection, migration and Phase 2.5 bridge regression tests (temporary saves)."""
import os
os.environ['QT_QPA_PLATFORM']='offscreen'
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from uuid import UUID
from pet import Pet, WEBBY_ID, WEBBY_ORIGIN
from pet_manager import PetManager, PetNeeds
from pet_storage import validate_collection
from persistence import read_json, write_json
from progression import Progression
from species import SPECIES, SpeciesDefinition, register_species

class ManagerTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
    def tearDown(self):self.temp.cleanup()
    def manager(self):return PetManager(self.folder)
    def legacy(self):
        data={'pet_data.json':{'food':42,'energy':31,'happiness':77,'future_need':True},
              'progress.json':{'level':10,'xp':123,'specialization':'night_weaver','extra':{'preserve':True}},
              'home.json':{'home_name':'a','future_home':True}}
        for name,record in data.items():
            (self.folder/name).write_text(json.dumps(record,indent=4),encoding='utf-8')
        return {name:(self.folder/name).read_bytes() for name in data}

    def test_new_collection_has_one_webby_and_no_legacy_writes(self):
        manager=self.manager();pet=manager.default_pet
        self.assertEqual((pet.id,pet.species,pet.name),(WEBBY_ID,'spider','Webby'))
        self.assertEqual((pet.hunger,pet.energy,pet.happiness,pet.level,pet.xp),(15,75,90,1,0))
        self.assertEqual(pet.life_stage,'Baby')
        self.assertEqual(manager.selected_pet.id,pet.id)
        self.assertEqual(len(manager.pets),1)
        self.assertFalse((self.folder/'pet_data.json').exists())
        self.assertFalse((self.folder/'progress.json').exists())
        self.assertFalse((self.folder/'home.json').exists())
        self.assertEqual(read_json(self.folder/'pets.json')['schema_version'],1)

    def test_migration_preserves_identity_stats_evolution_and_original_bytes(self):
        originals=self.legacy();manager=self.manager();pet=manager.default_pet
        self.assertEqual((pet.hunger,pet.energy,pet.happiness,pet.level,pet.xp),(58,31,77,10,123))
        self.assertEqual(pet.evolution_state['specialization'],'night_weaver')
        self.assertEqual(pet.habitat,{'home_name':'a','future_home':True})
        self.assertEqual(manager._root['migration']['snapshots']['progress']['extra'],{'preserve':True})
        manager.update(pet.id,energy=90)
        for name,before in originals.items():self.assertEqual((self.folder/name).read_bytes(),before)

    def test_repeated_migration_never_duplicates_or_reimports_webby(self):
        self.legacy();manager=self.manager()
        manager.update(WEBBY_ID,xp=200,hunger=20)
        for _ in range(5):
            manager=self.manager()
            self.assertEqual(len([pet for pet in manager.pets if pet.origin==WEBBY_ORIGIN]),1)
            self.assertEqual((manager.default_pet.id,manager.default_pet.xp,manager.default_pet.hunger),(WEBBY_ID,200,20))
        # Even deliberate removal of the collection (simulated in an isolated fixture)
        # produces the same stable default identity during a fresh import.
        other=Path(self.temp.name)/'other';other.mkdir()
        self.assertEqual(PetManager(other).default_pet.id,WEBBY_ID)

    def test_generic_identity_creation_lookup_and_selection_restart(self):
        manager=self.manager();second=manager.create('caterpillar','Moss')
        self.assertNotEqual(second.id,WEBBY_ID);self.assertEqual(str(UUID(second.id)),second.id)
        self.assertIs(manager.get(second.id),second)
        self.assertIsNone(manager.get('missing'))
        self.assertEqual(second.life_stage,'Young')
        manager.select(second.id)
        restored=self.manager()
        self.assertEqual(restored.selected_pet.id,second.id)
        self.assertEqual(restored.default_pet.id,WEBBY_ID)
        self.assertEqual(len(restored.pets),2)
        with self.assertRaises(AttributeError):second.id=WEBBY_ID
        with self.assertRaises(KeyError):manager.select('missing')

    def test_updates_validate_and_keep_object_identity(self):
        manager=self.manager();pet=manager.default_pet
        self.assertIs(manager.update(pet.id,name='Webby',hunger=100,energy=0,level=5),pet)
        self.assertEqual(pet.life_stage,'Juvenile')
        self.assertEqual(self.manager().default_pet.hunger,100)
        for changes in ({'energy':-1},{'hunger':True},{'level':0},{'name':''},{'id':'new'},{'species':'caterpillar'}):
            before=pet.to_record()
            with self.assertRaises(ValueError):manager.update(pet.id,**changes)
            self.assertEqual(pet.to_record(),before)
        with self.assertRaises(ValueError):manager.create('unregistered','Who?')

    def test_failed_crud_rolls_back_memory_and_disk(self):
        manager=self.manager();before=(self.folder/'pets.json').read_bytes();pet=manager.default_pet
        with patch.object(manager.store,'save',return_value=False):
            with self.assertRaises(OSError):manager.create('caterpillar','Moss')
            with self.assertRaises(OSError):manager.update(pet.id,energy=5)
        self.assertEqual(len(manager.pets),1);self.assertEqual(pet.energy,75)
        second=manager.create('caterpillar','Moss');before=(self.folder/'pets.json').read_bytes()
        with patch.object(manager.store,'save',return_value=False):
            with self.assertRaises(OSError):manager.select(second.id)
        self.assertEqual(manager.selected_pet.id,WEBBY_ID)
        self.assertEqual((self.folder/'pets.json').read_bytes(),before)

    def test_duplicate_ids_and_default_origins_rejected(self):
        manager=self.manager();payload=manager._payload()
        for variant in ('id','origin'):
            changed=deepcopy(payload);duplicate=deepcopy(changed['pets'][0])
            if variant=='origin':duplicate['id']=Pet.create('spider','Other').id
            changed['pets'].append(duplicate)
            with self.assertRaises(ValueError):validate_collection(changed)

    def test_corrupt_primary_recovers_backup_without_legacy_reimport(self):
        originals=self.legacy();manager=self.manager()
        manager.update(WEBBY_ID,xp=200);manager.update(WEBBY_ID,xp=210)
        corrupted=b'{broken collection';(self.folder/'pets.json').write_bytes(corrupted)
        with self.assertLogs('deskbug',level='WARNING'):restored=self.manager()
        self.assertEqual(restored.default_pet.xp,200)
        self.assertEqual(len(restored.pets),1)
        archives=list(self.folder.glob('pets.json.corrupt-*'))
        self.assertEqual(len(archives),1);self.assertEqual(archives[0].read_bytes(),corrupted)
        self.assertEqual(self.manager().default_pet.xp,200)
        for name,before in originals.items():self.assertEqual((self.folder/name).read_bytes(),before)

    def test_missing_primary_recovers_backup(self):
        manager=self.manager();manager.update(WEBBY_ID,xp=77)
        (self.folder/'pets.json').unlink()
        with self.assertLogs('deskbug',level='WARNING'):restored=self.manager()
        self.assertEqual(restored.default_pet.xp,0)  # backup is previous committed state
        self.assertEqual(restored.default_pet.id,WEBBY_ID)

    def test_unrecoverable_collection_falls_back_to_legacy_preserving_bad_primary(self):
        originals=self.legacy()
        (self.folder/'pets.json').write_bytes(b'\xffbad')
        (self.folder/'pets.json.bak').write_bytes(b'broken backup')
        restored=self.manager()
        self.assertEqual(restored.default_pet.xp,123)
        self.assertEqual(len(restored.pets),1)
        self.assertEqual(next(self.folder.glob('pets.json.corrupt-*')).read_bytes(),b'\xffbad')
        for name,before in originals.items():self.assertEqual((self.folder/name).read_bytes(),before)

    def test_future_schema_is_never_overwritten_or_downgraded(self):
        self.legacy();future=b'{"schema_version": 99, "future": [1, 2, 3]}'
        (self.folder/'pets.json').write_bytes(future)
        with self.assertLogs('deskbug',level='WARNING'):manager=self.manager()
        self.assertTrue(manager.store.read_only);self.assertFalse(manager.save())
        self.assertEqual((self.folder/'pets.json').read_bytes(),future)
        self.assertEqual(len(manager.pets),1)

    def test_unknown_fields_and_species_survive_roundtrip(self):
        manager=self.manager();record=manager._payload()
        record['future_root']={'keep':True};record['pets'][0]['future_field']=[1,2]
        future_pet=Pet.create('caterpillar','Moss').to_record();future_pet['species']='future_beetle'
        record['pets'].append(future_pet)
        (self.folder/'pets.json').write_text(json.dumps(record),encoding='utf-8')
        manager=self.manager();manager.save();restored=self.manager()
        self.assertEqual(restored.get(future_pet['id']).species,'future_beetle')
        self.assertEqual(restored.get(future_pet['id']).life_stage,'Unknown')
        saved=read_json(self.folder/'pets.json')
        self.assertEqual(saved['future_root'],{'keep':True});self.assertEqual(saved['pets'][0]['future_field'],[1,2])

    def test_atomic_collection_failure_preserves_valid_primary(self):
        manager=self.manager();before=(self.folder/'pets.json').read_bytes()
        manager.default_pet.xp=1
        with patch('pet_storage.Path.replace',side_effect=PermissionError('locked')),self.assertLogs('deskbug',level='ERROR'):
            self.assertFalse(manager.save())
        self.assertEqual((self.folder/'pets.json').read_bytes(),before)
        self.assertEqual(list(self.folder.glob('*.tmp')),[])

    def test_noop_saves_preserve_backup_and_skip_disk_writes(self):
        manager=self.manager();manager.update(WEBBY_ID,xp=77)
        backup=(self.folder/'pets.json.bak').read_bytes()
        with patch('pet_storage.atomic_collection_write') as writer:
            for _ in range(10):self.assertTrue(manager.save())
        writer.assert_not_called()
        self.assertEqual((self.folder/'pets.json.bak').read_bytes(),backup)

    def test_invalid_backup_is_preserved_before_replacement(self):
        manager=self.manager()
        bad=b'{bad backup';(self.folder/'pets.json.bak').write_bytes(bad)
        manager.update(WEBBY_ID,xp=77)
        archive=next(self.folder.glob('pets.json.bak.corrupt-*'))
        self.assertEqual(archive.read_bytes(),bad)
        validate_collection(read_json(self.folder/'pets.json.bak'))

    def test_invalid_records_and_duplicate_webby_recover_once(self):
        for variant in ('duplicate','missing-selected','invalid-stat'):
            with self.subTest(variant=variant),tempfile.TemporaryDirectory() as directory:
                folder=Path(directory);manager=PetManager(folder)
                manager.update(WEBBY_ID,xp=22)
                broken=manager._payload()
                if variant=='duplicate':broken['pets'].append(deepcopy(broken['pets'][0]))
                elif variant=='missing-selected':broken['selected_pet_id']='missing'
                else:broken['pets'][0]['hunger']=-1
                (folder/'pets.json').write_text(json.dumps(broken),encoding='utf-8')
                with self.assertLogs('deskbug',level='WARNING'):recovered=PetManager(folder)
                self.assertEqual(len(recovered.pets),1)
                self.assertEqual(recovered.default_pet.id,WEBBY_ID)
                self.assertEqual(len(list(folder.glob('pets.json.corrupt-*'))),1)
                self.assertEqual(len(PetManager(folder).pets),1)

    def test_corrupt_legacy_uses_defaults_without_touching_sources(self):
        files={'pet_data.json':b'{bad','progress.json':b'[]','home.json':b'\xff'}
        for name,payload in files.items():(self.folder/name).write_bytes(payload)
        with self.assertLogs('deskbug',level='WARNING'):manager=self.manager()
        self.assertEqual((manager.default_pet.hunger,manager.default_pet.level),(15,1))
        for name,payload in files.items():self.assertEqual((self.folder/name).read_bytes(),payload)

    def test_migration_save_failure_keeps_legacy_and_stable_identity(self):
        originals=self.legacy()
        with patch('pet_storage.atomic_collection_write',side_effect=PermissionError('locked')),self.assertLogs('deskbug',level='ERROR'):
            manager=self.manager()
        self.assertEqual(manager.default_pet.id,WEBBY_ID)
        self.assertEqual(manager.default_pet.xp,123)
        self.assertFalse((self.folder/'pets.json').exists())
        for name,payload in originals.items():self.assertEqual((self.folder/name).read_bytes(),payload)
        self.assertTrue(manager.save())
        self.assertEqual(len(self.manager().pets),1)

    def test_species_registry_is_data_only_and_extensible(self):
        definition=SpeciesDefinition('test_insect','Test insect',((1,'Small'),(8,'Large')))
        try:
            register_species(definition)
            pet=self.manager().create('test_insect','Tiny')
            self.assertEqual(pet.life_stage,'Small');pet.level=8;self.assertEqual(pet.life_stage,'Large')
            self.assertTrue(SPECIES['caterpillar'].desktop_ready)
            with self.assertRaises(ValueError):register_species(definition)
        finally:SPECIES.pop('test_insect',None)

    def test_bound_evolution_choice_persists_without_legacy_writes(self):
        (self.folder/'progress.json').write_bytes(b'{"level": 10, "xp": 25, "specialization": null}')
        original=(self.folder/'progress.json').read_bytes()
        manager=self.manager();progress=Progression(pet=manager.default_pet,save_callback=manager.save)
        with patch.object(manager.store,'save',return_value=False):
            self.assertFalse(progress.select_specialization('hunter'))
        self.assertIsNone(manager.default_pet.evolution_state['specialization'])
        self.assertTrue(progress.select_specialization('hunter'))
        self.assertEqual(self.manager().default_pet.evolution_state['specialization'],'hunter')
        self.assertFalse(progress.select_specialization('night_weaver'))
        self.assertEqual((self.folder/'progress.json').read_bytes(),original)

    def test_future_backup_blocks_replacement_on_update(self):
        manager=self.manager();future=b'{"schema_version": 99}'
        (self.folder/'pets.json.bak').write_bytes(future)
        original=(self.folder/'pets.json').read_bytes()
        with self.assertRaises(OSError):manager.update(WEBBY_ID,xp=5)
        self.assertTrue(manager.store.read_only)
        self.assertEqual(manager.default_pet.xp,0)
        self.assertEqual((self.folder/'pets.json').read_bytes(),original)
        self.assertEqual((self.folder/'pets.json.bak').read_bytes(),future)

    def test_needs_and_progression_adapters_share_one_model(self):
        self.legacy();manager=self.manager();pet=manager.default_pet
        needs=PetNeeds(pet,manager.save);progress=Progression(pet=pet,save_callback=manager.save)
        self.assertEqual(needs.food,42);needs.food=60;needs.decay()
        self.assertEqual((pet.hunger,pet.energy,pet.happiness),(41,30,76))
        self.assertEqual(progress.specialization,'night_weaver')
        progress.xp=progress.required_xp()-1
        self.assertTrue(progress.add_xp(1));self.assertEqual(pet.level,11)
        restored=self.manager().default_pet
        self.assertEqual((restored.level,restored.xp,restored.hunger),(11,0,41))
        self.assertEqual(restored.evolution_state['specialization'],'night_weaver')

class EcosystemQtTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app=QApplication.instance() or QApplication([])

    def test_webby_bridge_panel_evolution_home_and_layering_restart(self):
        from main import Spider
        from pet_panel import PetPanel
        from PySide6.QtCore import Qt
        with tempfile.TemporaryDirectory() as directory,patch.dict(os.environ,LOCALAPPDATA=directory),patch('main.get_desktop_icons',return_value=[{'name':'home','x':100,'y':100}]):
            folder=Path(directory)/'DeskBug';folder.mkdir()
            fixtures={'pet_data.json':{'food':42,'energy':30,'happiness':77},'progress.json':{'level':10,'xp':123,'specialization':'hunter'},'home.json':{'home_name':'home'}}
            for name,data in fixtures.items():write_json(folder/name,data)
            before={name:(folder/name).read_bytes() for name in fixtures}
            spider=Spider();spider.timer.stop();spider.desktop_layer.timer.stop()
            panel=PetPanel(spider);spider.pet_panel=panel;panel.set_progression(spider.progression)
            self.assertEqual(spider.pet.id,WEBBY_ID)
            self.assertEqual(spider.home_icon['name'],'home')
            self.assertEqual(spider.progression.specialization,'hunter')
            panel.feed();self.assertEqual((spider.pet.hunger,panel.food),(38,62))
            self.assertIn('Adult',panel.level_label.text());self.assertEqual(panel.specialization_button.text(),'Hunter')
            other=spider.pet_manager.create('caterpillar','Moss');spider.pet_manager.select(other.id)
            self.assertEqual(spider.pet.id,WEBBY_ID)
            self.assertEqual(spider.character.profile.name,'Adult')
            spider.settings.rendering_mode='overlay';spider.apply_settings()
            self.assertTrue(spider.windowFlags() & Qt.WindowType.WindowStaysOnTopHint)
            self.assertTrue(spider.windowFlags() & Qt.WindowType.WindowTransparentForInput)
            self.assertFalse(spider.grab().isNull())
            panel.stop_resources();spider.desktop_layer.stop();spider.close()
            restart=Spider();restart.timer.stop();restart.desktop_layer.stop()
            self.assertEqual(restart.pet_manager.selected_pet.id,other.id)
            self.assertEqual(restart.pet.id,other.id)
            restart.switch_pet(WEBBY_ID)
            self.assertEqual(restart.state.food,62)
            self.assertEqual(restart.progression.specialization,'hunter')
            for name,original in before.items():self.assertEqual((folder/name).read_bytes(),original)
            restart.close()

if __name__=='__main__':unittest.main()
