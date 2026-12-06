"""Bilingual UI coverage with temporary profiles and mocked desktop integration."""
import os
os.environ['QT_QPA_PLATFORM']='offscreen'
from datetime import datetime,timezone,timedelta
from pathlib import Path
from string import Formatter
import tempfile
import unittest
from unittest.mock import patch
from localization import Translator,MESSAGES
from state import Settings
from pet import WEBBY_ID

class TranslationTests(unittest.TestCase):
    def test_every_key_has_both_languages_and_matching_placeholders(self):
        formatter=Formatter()
        for key,pair in MESSAGES.items():
            with self.subTest(key=key):
                self.assertEqual(len(pair),2);self.assertTrue(all(isinstance(text,str) and text for text in pair))
                placeholders=[{field for _,field,_,_ in formatter.parse(text) if field} for text in pair]
                self.assertEqual(placeholders[0],placeholders[1])
    def test_turkish_unicode_and_key_stability(self):
        translator=Translator('tr')
        self.assertEqual(translator.text('species.spider'),'Örümcek')
        self.assertEqual(translator.text('egg.hatch'),'Yumurtayı Aç')
        self.assertEqual(translator.text('show.pet',name='Çınar & Lily'),'Çınar & Lily göster')
        self.assertEqual(translator.stage('Juvenile'),'Genç')
        translator.set_language('en');self.assertEqual(translator.text('species.spider'),'Spider')
        with self.assertRaises(ValueError):translator.set_language('invalid')
    def test_language_preference_persists_and_invalid_defaults_to_english(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'settings.json'
            settings=Settings(language='tr',rendering_mode='overlay',animation_speed=70)
            self.assertTrue(settings.save(path));self.assertEqual(Settings.load(path),settings)
            path.write_text('{"language": "invalid"}',encoding='utf-8')
            self.assertEqual(Settings.load(path).language,'en')

class LocalizedPanelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app=QApplication.instance() or QApplication([])
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.env=patch.dict(os.environ,LOCALAPPDATA=self.temp.name);self.env.start()
        self.icons=patch('main.get_desktop_icons',return_value=[]);self.icons.start()
        from main import Spider
        from pet_panel import PetPanel
        self.pet=Spider();self.pet.timer.stop();self.pet.desktop_layer.stop()
        self.panel=PetPanel(self.pet);self.pet.pet_panel=self.panel
    def tearDown(self):
        self.panel.stop_resources();self.pet.timer.stop();self.pet.desktop_layer.stop();self.panel.close();self.pet.close()
        self.icons.stop();self.env.stop();self.temp.cleanup()
    def turkish(self):self.panel.language_combo.setCurrentIndex(self.panel.language_combo.findData('tr'))
    def test_runtime_switch_updates_all_tabs_modes_and_messages_without_names(self):
        self.pet.pet.name='Çınar'
        self.panel.bind_active_pet();self.panel.feed()
        self.turkish()
        self.assertEqual(self.panel.tabs.tabText(1),'Yumurtalar')
        self.assertEqual(self.panel.tabs.tabText(2),'Dostlar')
        self.assertEqual(self.panel.tabs.tabText(3),'Ayarlar')
        self.assertEqual(self.panel.title.text(),'Çınar')
        self.assertIn('Masaüstü',self.panel.mode_combo.itemText(0))
        self.assertEqual(self.panel.message.text(),self.panel.i18n.text('fed'))
        self.assertIn('Seviye',self.panel.level_label.text())
        self.assertEqual(Settings.load().language,'tr')
        self.panel.language_combo.setCurrentIndex(self.panel.language_combo.findData('en'))
        self.assertEqual(self.panel.tabs.tabText(2),'Pets');self.assertEqual(self.pet.pet.name,'Çınar')
    def test_eggs_pets_and_evolution_dialog_switch_together(self):
        from pet_panel import EvolutionDialog
        self.pet.progression.level=10
        dialog=EvolutionDialog(self.pet.progression,self.panel)
        dialog.choose('hunter');self.turkish()
        self.assertIn('Avcı',dialog.cards['hunter'].text())
        self.assertIn('Planlanan',dialog.detail.text())
        self.assertEqual(dialog.confirm.text(),'Bu yolu kalıcı olarak seç')
        now=[datetime(2026,12,6,tzinfo=timezone.utc)]
        self.pet.pet_manager.nursery.clock=lambda:now[0]
        self.panel.eggs_panel.claim_starter()
        card=next(iter(self.panel.eggs_panel.cards.values()))
        self.assertIn('Tırtıl',card.title.text());self.assertEqual(card.button.text(),'Gelişiyor')
        now[0]+=timedelta(seconds=120);self.panel.eggs_panel.refresh()
        self.assertEqual(card.button.text(),'Yumurtayı Aç')
        self.panel.pets_panel.refresh()
        self.assertIn('Örümcek',self.panel.pets_panel.cards[WEBBY_ID].details.text())
        dialog.close();dialog.deleteLater()
    def test_failed_preference_write_does_not_change_language(self):
        with patch.object(self.panel.settings,'save',return_value=False):self.turkish()
        self.assertEqual(self.panel.i18n.language,'en')
        self.assertEqual(self.panel.settings.language,'en')
    def test_cancelled_reset_does_not_touch_progress_or_make_backup(self):
        from pet_panel import NewGameDialog
        before=(self.pet.pet_manager.directory/'pets.json').read_bytes()
        with patch.object(NewGameDialog,'exec',return_value=0):self.panel.confirm_new_game()
        self.assertEqual((self.pet.pet_manager.directory/'pets.json').read_bytes(),before)
        self.assertFalse((self.pet.pet_manager.directory/'backups').exists())
        self.assertTrue(self.panel.new_game_button.isEnabled())
    def test_confirmed_reset_clears_live_state_cards_and_preserves_preferences(self):
        from pet_panel import NewGameDialog
        now=[datetime(2026,12,6,tzinfo=timezone.utc)]
        self.pet.pet_manager.nursery.clock=lambda:now[0]
        egg=self.pet.pet_manager.claim_starter_egg();now[0]+=timedelta(seconds=120)
        cat=self.pet.pet_manager.hatch_egg(egg.id);self.pet.switch_pet(cat.id)
        self.panel.eggs_panel.refresh();self.panel.pets_panel.refresh()
        self.turkish();self.panel.settings.rendering_mode='overlay';self.panel.settings.save()
        preferences=(self.pet.pet_manager.directory/'settings.json').read_bytes()
        self.pet.web_edges=[{'old':'silk'}];self.pet.sleeping=True
        with patch.object(NewGameDialog,'exec',return_value=1):self.panel.confirm_new_game()
        self.assertEqual(self.pet.pet.id,WEBBY_ID);self.assertEqual(self.pet.progression.level,1)
        self.assertEqual(self.pet.progression.xp,0);self.assertEqual(self.pet.web_edges,[])
        self.assertIsNone(self.pet.home_icon);self.assertFalse(self.pet.sleeping)
        self.assertEqual(self.pet._pet_sessions,{})
        self.assertEqual(self.panel.i18n.language,'tr')
        self.assertEqual(self.panel.pets_panel.cards.keys(),{WEBBY_ID})
        self.assertEqual(self.panel.eggs_panel.cards,{})
        self.assertEqual((self.pet.pet_manager.directory/'settings.json').read_bytes(),preferences)
        self.assertIn('Yeni oyun hazır',self.panel.message.text())
        self.assertTrue(self.panel.new_game_button.isEnabled())
    def test_reset_dialog_is_translated_and_cancel_is_default(self):
        from pet_panel import NewGameDialog
        self.turkish();dialog=NewGameDialog(self.panel.i18n,self.panel)
        self.assertEqual(dialog.windowTitle(),'Yeni oyun başlatılsın mı?')
        self.assertTrue(dialog.cancel.isDefault())
        self.assertIn('Yedekle',dialog.confirm.text())
        dialog.show();self.app.processEvents()
        self.assertGreaterEqual(dialog.explanation.height(),dialog.explanation.heightForWidth(dialog.explanation.width()))
        dialog.close();dialog.deleteLater()
    def test_level_up_feedback_translates_when_care_tab_is_hidden(self):
        self.pet.progression.level=2;self.panel.show_level_up()
        self.panel.tabs.setCurrentIndex(3);self.turkish()
        self.assertIn('Seviye 2',self.panel.level_feedback.text())

    def test_failed_ui_reset_reenables_controls_without_rebinding(self):
        from pet_panel import NewGameDialog
        old=self.pet.pet;self.turkish()
        with patch.object(NewGameDialog,'exec',return_value=1),patch('save_operations.SaveOperations.new_game',side_effect=OSError('disk error')),self.assertLogs('deskbug',level='ERROR'):
            self.panel.confirm_new_game()
        self.assertIs(self.pet.pet,old)
        self.assertTrue(self.panel.new_game_button.isEnabled())
        self.assertFalse(self.panel._reset_busy)
        self.assertIn('tamamlanamadı',self.panel.message.text())

    def test_reset_busy_prevents_reentrant_dialog(self):
        from pet_panel import NewGameDialog
        self.panel._reset_busy=True
        with patch.object(NewGameDialog,'exec') as execute:self.panel.confirm_new_game()
        execute.assert_not_called();self.panel._reset_busy=False

if __name__=='__main__':unittest.main()
