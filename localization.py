"""Stable UI keys; model/save identifiers and player names are never translated."""
import weakref
from PySide6.QtCore import QObject, Signal

MESSAGES={
 'subtitle':('YOUR LITTLE DESKTOP COMPANION','KÜÇÜK MASAÜSTÜ ARKADAŞIN'),
 'level':('Level {level}  ·  {stage}','Seviye {level}  ·  {stage}'),
 'xp':('{xp} / {required} XP','{xp} / {required} XP'),
 'progress':('{goal}  ·  {percent}%','{goal}  ·  %{percent}'),
 'food':('Nourishment','Tokluk'),'energy':('Energy','Enerji'),'happiness':('Happiness','Mutluluk'),
 'feed':('Feed','Besle'),'rest':('Rest','Dinlendir'),'pet':('Pet','Sev'),
 'quiet':('A quiet little life among your icons.','Simgelerinin arasında sakin, küçük bir yaşam.'),
 'settings':('Settings','Ayarlar'),'atmosphere':('DESKTOP ATMOSPHERE','MASAÜSTÜ ATMOSFERİ'),
 'mode.desktop':('Desktop · behind applications','Masaüstü · uygulamaların arkasında'),
 'mode.overlay':('Overlay · always on top','Üst katman · her zaman üstte'),
 'mode.label':('Rendering mode','Görüntüleme modu'),
 'layer.wait':('Desktop unavailable · waiting for Explorer. Overlay is optional.','Masaüstü kullanılamıyor · Explorer bekleniyor. Üst katman isteğe bağlıdır.'),
 'layer.hidden':('Your pet is hidden. Simulation continues.','Dostun gizli. Simülasyon devam ediyor.'),
 'layer.desktop':('Desktop · application windows cover your pet.','Masaüstü · uygulama pencereleri dostunun önünde görünür.'),
 'layer.overlay':('Overlay · visible above application windows.','Üst katman · uygulama pencerelerinin önünde görünür.'),
 'show.pet':('Show {name}','{name} göster'),
 'silk':('Silk and nest','İpek ve yuva'),
 'silk.tip':('Silk and nest data are preserved, but hidden while another species is active.','İpek ve yuva korunur; başka bir tür etkinken gizlenir.'),
 'speed':('Animation pace · {speed}%','Animasyon hızı · %{speed}'),
 'speed.label':('Animation speed','Animasyon hızı'),
 'language':('Language','Dil'),'eggs':('Eggs','Yumurtalar'),'pets':('Pets','Dostlar'),
 'exploring':('{name} is exploring your desktop.','{name} masaüstünü keşfediyor.'),
 'fed':('A small meal, happily received.','Küçük bir öğün, büyük bir mutluluk.'),
 'loved':('A little more loved.','Biraz daha sevildi.'),
 'resting':('Resting quietly right here.','Tam burada sessizce dinleniyor.'),
 'returning':('Returning to the nest for a little rest.','Biraz dinlenmek için yuvasına dönüyor.'),
 'sleeping':('{name} is sleeping peacefully…','{name} huzurla uyuyor…'),
 'awake':('Rested and ready to explore.','Dinlendi ve keşfe hazır.'),
 'nest.sleep':('Tucked into the nest. Sweet dreams!','Yuvasına yerleşti. Tatlı rüyalar!'),
 'level.up':('Level {level} reached · {stage}','Seviye {level} oldu · {stage}'),
 'paths.unlocked':(' · Evolution paths unlocked!',' · Gelişim yolları açıldı!'),
 'older':('A little older, a little more wonderful.','Biraz büyüdü, biraz daha harika oldu.'),
 'visit':('Visit {name}','{name} ziyaret et'),'quit':('Quit DeskBug','DeskBug’dan çık'),
 'species.spider':('Spider','Örümcek'),'species.caterpillar':('Caterpillar','Tırtıl'),
 'stage.baby':('Baby','Yavru'),'stage.juvenile':('Juvenile','Genç'),'stage.adult':('Adult','Yetişkin'),
 'stage.young':('Young','Küçük'),'stage.growing':('Growing','Büyüyen'),'stage.mature':('Mature','Olgun'),'stage.unknown':('Unknown','Bilinmiyor'),
 'growth.target':('{stage} at level {level}','{level}. seviyede {stage}'),
 'growth.adult':('Adult form reached','Yetişkin biçime ulaşıldı'),
 'growth.mature':('Mature growth reached','Olgunluğa ulaşıldı'),
 'path.choose':('Choose an evolution path','Bir gelişim yolu seç'),
 'path.locked':('Explore paths · unlock at level 10','Yolları keşfet · 10. seviyede açılır'),
 'path.unknown':('Saved path · unavailable in this version','Kayıtlı yol · bu sürümde kullanılamıyor'),
 'evo.window':("{name}'s next chapter",'{name} için yeni bir bölüm'),
 'evo.title':('A path of your own','Kendine özgü bir yol'),
 'evo.intro':("Choose {name}'s lifelong identity. Selection is permanent; special abilities are planned for a future phase.",'{name} için kalıcı bir kimlik seç. Seçim kalıcıdır; özel yetenekler sonraki bir aşama için planlanıyor.'),
 'evo.base':('Implemented: saved path identity.\nPlanned: specialization abilities.','Mevcut: kaydedilen yol kimliği.\nPlanlanan: uzmanlık yetenekleri.'),
 'evo.detail':('Implemented: {path} identity, saved across restarts.\nPlanned: {planned}','Mevcut: {path} kimliği yeniden başlatmalarda korunur.\nPlanlanan: {planned}'),
 'evo.level':('Available at level 10.','10. seviyede açılır.'),
 'evo.saved':('Your path is already saved.','Yolun zaten kayıtlı.'),
 'evo.review':('Select a path to review its future direction.','Gelecekteki yönünü incelemek için bir yol seç.'),
 'evo.no.effect':('Abilities have no gameplay effect yet.','Yetenekler henüz oynanışı etkilemez.'),
 'evo.confirm':('Choose this path permanently','Bu yolu kalıcı olarak seç'),
 'close':('Close','Kapat'),'later':('Decide later','Daha sonra karar ver'),
 'error.save':('Could not save. Check the local log and try again.','Kaydedilemedi. Yerel günlüğü kontrol edip yeniden dene.'),
 'path.web_architect':('Web Architect','Ağ Mimarı'),'path.hunter':('Hunter','Avcı'),'path.night_weaver':('Night Weaver','Gece Dokumacısı'),
 'path.web_architect.description':('A patient artist of delicate silk.','İnce ipeğin sabırlı sanatçısı.'),
 'path.hunter.description':('A curious explorer with a watchful gaze.','Dikkatli bakışlı, meraklı bir kâşif.'),
 'path.night_weaver.description':('A gentle guardian of the twilight.','Alacakaranlığın nazik koruyucusu.'),
 'path.web_architect.planned':('Intricate web patterns and stronger silk.','Karmaşık ağ desenleri ve daha güçlü ipek.'),
 'path.hunter.planned':('Tracking and hunting behaviors.','İz sürme ve avlanma davranışları.'),
 'path.night_weaver.planned':('Moonlit silk and nighttime routines.','Ay ışığında ipek ve gece alışkanlıkları.'),
 'path.card':('{path}\n{description}','{path}\n{description}'),
 'nursery.title':('A little life, waiting','Küçük bir yaşam bekliyor'),
 'nursery.intro':('A quiet nursery for future companions. Eggs keep growing while you’re away.','Gelecekteki dostların için sakin bir yuva. Sen yokken de yumurtalar gelişir.'),
 'nursery.empty':('Your nursery is quiet.\nClaim one starter caterpillar egg to begin.','Yumurtalığın şimdilik sessiz.\nBaşlamak için ilk tırtıl yumurtanı al.'),
 'egg.claim':('Claim Starter Egg','İlk Yumurtanı Al'),
 'egg.claim.tip':('One complimentary caterpillar egg per saved collection.','Her oyun için bir ücretsiz başlangıç tırtıl yumurtası.'),
 'egg.art':('A speckled moss-green egg','Benekli, yosun yeşili bir yumurta'),
 'egg.hatch':('Hatch','Yumurtayı Aç'),'egg.hatch.label':('Hatch {species}','{species} yumurtasını aç'),
 'egg.title':('{species} egg','{species} yumurtası'),
 'egg.beginning':('A new little beginning','Küçük, yeni bir başlangıç'),
 'egg.hatched':('Hatched','Yumurtadan çıktı'),'egg.incubating':('Incubating','Gelişiyor'),
 'egg.ready':('Ready to meet you. Hatch whenever you’re ready.','Seninle tanışmaya hazır. Hazır olduğunda yumurtayı aç.'),
 'egg.remaining':('{minutes}m {seconds:02d}s remaining · grows while DeskBug is closed','{minutes} dk {seconds:02d} sn kaldı · DeskBug kapalıyken de gelişir'),
 'egg.done':('{name} has hatched! Safely stored in your pet collection. Choose your active companion in the Pets tab.','{name} yumurtadan çıktı! Dostlar koleksiyonuna kaydedildi. Etkin dostunu Dostlar sekmesinden seç.'),
 'egg.claimed':('A caterpillar egg is nestled in. You’ll choose when to hatch it.','Tırtıl yumurtası yuvasında. Ne zaman açılacağına sen karar vereceksin.'),
 'egg.welcome':('Welcome, {name}. Your new companion is saved; choose it in the Pets tab when you’re ready.','Hoş geldin, {name}. Yeni dostun kaydedildi; hazır olduğunda Dostlar sekmesinden seç.'),
 'nursery.offline':('Open this panel with the desktop companion to use the nursery.','Yumurtalığı kullanmak için paneli masaüstü dostunla birlikte aç.'),
 'nursery.readonly':('This collection is read-only. Egg actions are unavailable.','Bu koleksiyon salt okunur. Yumurta işlemleri kullanılamıyor.'),
 'nursery.error':('Nursery unavailable. Existing pets are preserved; check the log.','Yumurtalık kullanılamıyor. Mevcut dostlar korunuyor; günlüğü kontrol et.'),
 'rarity.common':('Common','Yaygın'),'variant.moss':('moss','yosun'),
 'owned.title':('Your little companions','Küçük dostların'),
 'owned.intro':('One companion on your desktop at a time. Others rest safely in your collection.','Masaüstünde aynı anda tek bir dost bulunur. Diğerleri koleksiyonunda güvenle dinlenir.'),
 'owned.details':('{species} · Level {level} · {stage}','{species} · Seviye {level} · {stage}'),
 'owned.needs':('Nourishment {food} · Energy {energy} · Happiness {happiness}','Tokluk {food} · Enerji {energy} · Mutluluk {happiness}'),
 'owned.active':('On your desktop','Masaüstünde'),'owned.activate':('Bring to desktop','Masaüstüne getir'),
 'owned.unavailable':('Not yet available','Henüz kullanılamıyor'),
 'owned.ready':('Your companion is ready on the desktop.','Dostun masaüstünde hazır.'),
 'owned.error':('Could not switch. Your previous companion is preserved; check the log.','Geçiş yapılamadı. Önceki dostun korunuyor; günlüğü kontrol et.'),
 'newgame':('New Game','Yeni Oyun'),
 'newgame.tip':('Back up current saves and begin a fresh playthrough. Preferences are kept.','Mevcut kayıtları yedekleyip yeniden başla. Tercihlerin korunur.'),
 'newgame.title':('Start a new game?','Yeni oyun başlatılsın mı?'),
 'newgame.explain':('This resets all gameplay: pets, levels, XP, specializations, eggs, claims, webs and nests. You will start with Webby at level 1 and may claim one starter egg again. Language, rendering mode and visual preferences stay unchanged. A verified timestamped backup is required before any progress is replaced.','Tüm ilerleme sıfırlanır: dostlar, seviyeler, XP, uzmanlıklar, yumurtalar, ödül hakları, ağlar ve yuvalar. Webby ile 1. seviyeden başlarsın ve başlangıç yumurtasını yeniden alabilirsin. Dil, görüntüleme modu ve görsel tercihler değişmez. İlerleme değiştirilmeden önce zaman damgalı yedek oluşturulup doğrulanır.'),
 'newgame.confirm':('Back up and start new game','Yedekle ve yeni oyun başlat'),
 'cancel':('Cancel','İptal'),
 'newgame.success':('New game ready. Verified backup: {path}','Yeni oyun hazır. Doğrulanmış yedek: {path}'),
 'newgame.error':('New Game could not complete. Progress is preserved or protected for recovery on restart. Check the log before retrying.','Yeni Oyun tamamlanamadı. İlerleme korundu veya yeniden başlatmada kurtarılmak üzere güvenceye alındı. Yeniden denemeden önce günlüğü kontrol et.'),
}
MESSAGES.update({
 'meta.developing':('Developing in the cocoon','Kozada gelişiyor'),
 'meta.title':('Metamorphosis','Dönüşüm'),
 'meta.caterpillar':('Caterpillar','Tırtıl'),
 'meta.ready_to_pupate':('Ready to pupate','Kozaya girmeye hazır'),
 'meta.cocoon':('Cocoon','Koza'),
 'meta.ready_to_emerge':('Ready to emerge','Çıkmaya hazır'),
 'meta.butterfly':('Butterfly','Kelebek'),
 'meta.requirement':('Pupation unlocks at level {level}.','Kozaya girme {level}. seviyede açılır.'),
 'meta.start':('Begin cocoon','Kozaya gir'),
 'meta.emerge':('Emerge as a butterfly','Kelebek olarak çık'),
 'meta.remaining':('{minutes}m {seconds:02d}s remaining · develops while closed','{minutes} dk {seconds:02d} sn kaldı · kapalıyken de gelişir'),
 'meta.ready':('Development is complete. Emerge when you choose.','Gelişim tamamlandı. Hazır olduğunda çıkmayı seç.'),
 'meta.complete':('Same companion, a new form. Identity and progress are preserved.','Aynı dost, yeni bir biçim. Kimliği ve ilerlemesi korunur.'),
 'meta.goal':('Cocoon development','Koza gelişimi'),
 'meta.finished':('Butterfly form reached','Kelebek biçimine ulaşıldı'),
 'meta.start.title':('Begin metamorphosis?','Dönüşüm başlasın mı?'),
 'meta.start.explain':('{name} will become a stationary cocoon. Development takes {minutes} minutes and continues while DeskBug is closed. Needs are paused. Identity, name and progression stay unchanged. You will explicitly choose when to emerge.','{name} hareketsiz bir kozaya girecek. Gelişim {minutes} dakika sürer ve DeskBug kapalıyken de devam eder. İhtiyaçlar duraklatılır. Kimliği, adı ve ilerlemesi korunur. Ne zaman çıkacağına sen karar vereceksin.'),
 'meta.emerge.title':('Let your butterfly emerge?','Kelebeğin çıksın mı?'),
 'meta.emerge.explain':('{name} will emerge as a butterfly, keeping the same ID, name, level, XP and needs. This is a permanent lifecycle transition, not a new pet.','{name} aynı kimliği, adı, seviyesi, XP ve ihtiyaçları korunarak kelebeğe dönüşecek. Bu, yeni bir dost değil, kalıcı bir yaşam döngüsü geçişidir.'),
 'meta.started':('{name} is safe in a cocoon. Development continues while you’re away.','{name} kozasında güvende. Sen yokken de gelişimi sürer.'),
 'meta.emerged':('{name} has emerged as a butterfly!','{name} bir kelebek olarak çıktı!'),
 'meta.error':('Transition could not be saved. Your companion is preserved; check the log and retry.','Geçiş kaydedilemedi. Dostun korunuyor; günlüğü kontrol edip yeniden dene.'),
 'meta.readonly':('This collection is read-only; lifecycle actions are unavailable.','Bu koleksiyon salt okunur; dönüşüm işlemleri kullanılamıyor.'),
})
MESSAGES.update({'stage.cocoon':MESSAGES['meta.cocoon'],'stage.ready_to_emerge':MESSAGES['meta.ready_to_emerge'],'stage.butterfly':MESSAGES['meta.butterfly']})
MESSAGES.update({
 'collection.controls':('Filter and sort','Filtrele ve sırala'),
 'collection.controls.active':('Filter and sort · applied','Filtrele ve sırala · uygulandı'),
 'collection.title':('Pet Collection','Dost Koleksiyonu'),
 'collection.intro':('Inspect a companion or choose who explores your desktop.','Bir dostunu incele veya masaüstünü kimin keşfedeceğini seç.'),
 'collection.species':('Lineage','Köken'),
 'collection.stage':('Life stage / form','Yaşam evresi / biçim'),
 'collection.all':('All','Tümü'),
 'collection.sort':('Sort by','Sıralama'),
 'collection.sort.acquisition':('Acquisition order','Edinilme sırası'),
 'collection.sort.name':('Name','Ad'),
 'collection.sort.species':('Species / lineage','Tür / köken'),
 'collection.sort.level':('Level · highest first','Seviye · yüksekten düşüğe'),
 'collection.inspect':('Inspect','İncele'),
 'collection.back':('Back to collection','Koleksiyona dön'),
 'collection.active':('ACTIVE','ETKİN'),
 'collection.empty':('No companions in this collection.','Bu koleksiyonda henüz dost yok.'),
 'collection.no_match':('No companions match these filters. Try All to see your collection.','Bu filtrelere uyan dost yok. Koleksiyonunu görmek için Tümü seçeneğini dene.'),
 'collection.count':('{visible} of {total} companions','{total} dosttan {visible} tanesi'),
 'collection.portrait.empty':('Pet portrait','Dost portresi'),
 'collection.portrait':('{name} · {form} portrait','{name} · {form} portresi'),
 'collection.hunger':('Hunger','Açlık'),
 'collection.need':('{label} · {value}/100','{label} · {value}/100'),
 'collection.lineage':('Lineage: {species}','Köken: {species}'),
 'collection.specialization':('Path: {path}','Yol: {path}'),
 'collection.no_path':('No specialization selected.','Henüz uzmanlık seçilmedi.'),
 'collection.path_level':('Specialization available at level 10.','Uzmanlık 10. seviyede açılır.'),
 'collection.larvae':('Crawling caterpillars','Sürünen tırtıllar'),
 'collection.cocoons':('Cocoons · including ready','Kozalar · hazır olanlar dahil'),
})
STAGES={'Baby':'baby','Juvenile':'juvenile','Adult':'adult','Young':'young','Growing':'growing','Mature':'mature','Unknown':'unknown','Cocoon':'cocoon','Ready to emerge':'ready_to_emerge','Butterfly':'butterfly'}

class Translator(QObject):
    changed=Signal()
    def __init__(self,language='en',parent=None):
        super().__init__(parent);self.language=language if language in ('en','tr') else 'en';self._bindings={}
    def text(self,key,**params):
        pair=MESSAGES[key]
        return pair[0 if self.language=='en' else 1].format(**params)
    def stage(self,value):return self.text('stage.'+STAGES.get(value,'unknown'))
    def species(self,value):return self.text('species.'+value) if 'species.'+value in MESSAGES else value
    def goal(self,progression):
        key,stage,level=progression.evolution_target()
        return self.text(key,stage=self.stage(stage),level=level) if stage is not None else self.text(key)
    def pet_species(self,pet):
        return self.text('meta.butterfly') if pet.evolution_state.get('metamorphosis',{}).get('state')=='butterfly' else self.species(pet.species)
    def set_language(self,language):
        if language not in ('en','tr'):raise ValueError('Unsupported language')
        if language==self.language:return
        self.language=language
        for identifier,binding in list(self._bindings.items()):
            widget=binding[0]()
            if widget is None:self._bindings.pop(identifier,None);continue
            try:self._apply(widget,*binding[1:])
            except RuntimeError:self._bindings.pop(identifier,None)
        self.changed.emit()
    def _apply(self,widget,key,params,setter):
        value=self.text(key,**params)
        if isinstance(setter,tuple):
            getattr(widget,'setTabText' if setter[0]=='tab' else 'setItemText')(setter[1],value)
        else:getattr(widget,setter)(value)
    def bind(self,widget,key,setter='setText',**params):
        identifier=(id(widget),setter)
        owner=weakref.ref(self)
        def expired(reference):
            translator=owner()
            if translator is not None and translator._bindings.get(identifier,(None,))[0] is reference:
                translator._bindings.pop(identifier,None)
        self._bindings[identifier]=(weakref.ref(widget,expired),key,params,setter)
        self._apply(widget,key,params,setter)
        return widget
    def set_text(self,widget,key,**params):return self.bind(widget,key,**params)
    def label(self,key,**params):
        from PySide6.QtWidgets import QLabel
        return self.bind(QLabel(),key,**params)
    def button(self,key,**params):
        from PySide6.QtWidgets import QPushButton
        return self.bind(QPushButton(),key,**params)
