from persistence import data_directory, read_json, write_json, log
from state import bounded
from evolution import stage_for_level, SPECIALIZATION_BY_KEY
from species import SPECIES

class Progression:
    def __init__(self, save_file=None, *, pet=None, save_callback=None):
        self._pet = pet
        self._save_callback = save_callback
        self.save_file = save_file or data_directory() / 'progress.json'
        self._level = 1
        self._xp = 0
        self._specialization = None
        self._saved_data = {}
        if self._pet is None:
            self.load()

    @property
    def level(self):
        return self._pet.level if self._pet is not None else self._level
    @level.setter
    def level(self,value):
        if self._pet is not None:
            self._pet.level=value
        else:
            self._level=value

    @property
    def xp(self):
        return self._pet.xp if self._pet is not None else self._xp
    @xp.setter
    def xp(self,value):
        if self._pet is not None:
            self._pet.xp=value
        else:
            self._xp=value

    @property
    def specialization(self):
        return self._pet.evolution_state.get('specialization') if self._pet is not None else self._specialization
    @specialization.setter
    def specialization(self,value):
        if self._pet is not None:
            self._pet.evolution_state['specialization']=value
        else:
            self._specialization=value

    def required_xp(self):
        return 50 + (self.level - 1) * 25

    def stage(self):
        return self._pet.life_stage if self._pet is not None else stage_for_level(self.level).name

    def add_xp(self, amount):
        if amount <= 0:
            return False
        self.xp += amount
        leveled = False
        while self.xp >= self.required_xp():
            self.xp -= self.required_xp()
            self.level += 1
            leveled = True
            log.info('%s reached level %s', self._pet.name if self._pet is not None else 'Webby', self.level)
        self.save()
        return leveled

    def save(self):
        if self._pet is not None:
            return self._save_callback() if self._save_callback is not None else False
        data = dict(self._saved_data)
        data.update(level=self.level, xp=self.xp)
        if self.specialization is not None:
            data['specialization'] = self.specialization
        if write_json(self.save_file, data):
            self._saved_data = data
            return True
        return False

    def load(self):
        if self._pet is not None:
            return
        data = read_json(self.save_file)
        self._saved_data = dict(data)
        self.specialization = data.get("specialization")
        self.level = bounded(data.get('level'), 1, 1, 1000000)
        self.xp = bounded(data.get('xp'), 0, 0, 1000000000)

    @property
    def specialization_unlocked(self):
        definition=SPECIES.get(self._pet.species) if self._pet is not None else SPECIES['spider']
        return bool(definition and definition.capabilities.specialization and self.level >= 10)

    def select_specialization(self, key):
        """Selection is permanent; commit in memory only after a successful save."""
        if not self.specialization_unlocked or self.specialization is not None or not isinstance(key, str) or key not in SPECIALIZATION_BY_KEY:
            return False
        self.specialization = key
        if self.save():
            return True
        self.specialization = None
        return False

    def evolution_target(self):
        if self._pet is not None and 'metamorphosis' in self._pet.evolution_state:
            return ('meta.finished' if self._pet.life_stage=='Butterfly' else 'meta.goal'),None,None
        if self._pet is not None and not SPECIES[self._pet.species].capabilities.specialization:
            target=next(((threshold,name) for threshold,name in SPECIES[self._pet.species].stages if threshold>self.level),None)
            return ('growth.target',target[1],target[0]) if target else ('growth.mature',None,None)
        if self.level>=10:return 'growth.adult',None,None
        return 'growth.target',('Juvenile' if self.level<5 else 'Adult'),(5 if self.level<5 else 10)

    def evolution_progress(self):
        """XP-based progress to the next stage, without changing the XP curve."""
        if self._pet is not None and 'metamorphosis' in self._pet.evolution_state:
            data=self._pet.evolution_state['metamorphosis']
            return (1 if data['state']=='butterfly' else data['observed_seconds']/data['duration_seconds']),'Metamorphosis'
        if self._pet is not None and not SPECIES[self._pet.species].capabilities.specialization:
            stages=SPECIES[self._pet.species].stages
            target=next(((threshold,name) for threshold,name in stages if threshold>self.level),None)
            if target is None:return 1.0,'Mature growth reached'
            end,name=target
            start=max(threshold for threshold,_ in stages if threshold<=self.level)
            total=sum(50+(level-1)*25 for level in range(start,end))
            earned=sum(50+(level-1)*25 for level in range(start,self.level))+self.xp
            return min(1,max(0,earned/total)),f'{name} at level {end}'
        if self.level >= 10:
            return 1.0, 'Adult form reached'
        start, end, name = (1, 5, 'Juvenile') if self.level < 5 else (5, 10, 'Adult')
        total = sum(50 + (level-1)*25 for level in range(start,end))
        earned = sum(50 + (level-1)*25 for level in range(start,self.level)) + self.xp
        return min(1.0, max(0.0, earned / total)), f'{name} at level {end}'
