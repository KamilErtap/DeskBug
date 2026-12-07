"""Pet collection ownership, migration and selection. No Qt or rendering."""
from copy import deepcopy
from pathlib import Path
from persistence import data_directory, read_json
from state import bounded, Settings
from eggs import utc_now, validate_incubation
from incubation import EggNursery
from metamorphosis import Metamorphosis
from pet import Pet, WEBBY_ID, WEBBY_ORIGIN
from pet_storage import PetCollectionStore, SCHEMA_VERSION

class PetManager:
    def __init__(self,directory=None, *, clock=utc_now, incubation_seconds=None):
        self.directory=Path(directory) if directory is not None else data_directory()
        from save_operations import recover_pending_reset
        recover_pending_reset(self.directory)
        self.reset_in_progress=False
        self.store=PetCollectionStore(self.directory/'pets.json')
        data=self.store.load()
        self.load_status=self.store.status
        if data is None:
            data=self._migrate_legacy()
        self._apply_collection(data)
        duration=Settings.load(self.directory/'settings.json').starter_incubation_seconds if incubation_seconds is None else incubation_seconds
        self.nursery=EggNursery(self,clock,duration)
        configuration=Settings.load(self.directory/'settings.json')
        self.metamorphosis=Metamorphosis(self,clock,configuration.pupation_level,configuration.cocoon_seconds)
        # Persist migration/recovery once, never re-import over a valid collection.
        if self.store.status not in ('loaded','future-schema'):
            self.save()

    def _apply_collection(self,data):
        self._root=data
        self._pets={record['id']:Pet.from_record(record) for record in data['pets']}
        self._selected_id=data['selected_pet_id']

    def _migrate_legacy(self):
        from save_operations import BASELINE, fresh_collection
        from pet_storage import validate_collection, FutureSchemaError
        baseline=self.directory/BASELINE
        if baseline.exists():
            try:
                return validate_collection(read_json(baseline))
            except FutureSchemaError:
                self.store.read_only=True;self.store.status='future-schema'
                return fresh_collection()
            except ValueError:
                # A completed fresh-game/restore operation must never re-import
                # stale legacy progression, even after collection corruption.
                return fresh_collection()
        needs=read_json(self.directory/'pet_data.json')
        progress=read_json(self.directory/'progress.json')
        home=read_json(self.directory/'home.json')
        pet=Pet(WEBBY_ID,'spider','Webby',
                hunger=100-bounded(needs.get('food'),85),
                energy=bounded(needs.get('energy'),75),
                happiness=bounded(needs.get('happiness'),90),
                level=bounded(progress.get('level'),1,1,1000000),
                xp=bounded(progress.get('xp'),0,0,1000000000),
                evolution_state={'specialization':deepcopy(progress.get('specialization'))},
                habitat=deepcopy(home),origin=WEBBY_ORIGIN)
        return {'schema_version':SCHEMA_VERSION,'default_pet_id':WEBBY_ID,
                'selected_pet_id':WEBBY_ID,'pets':[pet.to_record()],
                'migration':{'source':'legacy','snapshots':{'pet_data':needs,'progress':progress,'home':home}}}

    @property
    def pets(self):
        return tuple(self._pets.values())

    @property
    def default_pet(self):
        return self._pets[WEBBY_ID]

    @property
    def selected_pet(self):
        return self._pets[self._selected_id]

    def get(self,pet_id):
        return self._pets.get(pet_id)

    def _payload(self):
        data=deepcopy(self._root)
        data.update(schema_version=SCHEMA_VERSION,default_pet_id=WEBBY_ID,
                    selected_pet_id=self._selected_id,pets=[pet.to_record() for pet in self._pets.values()])
        return data

    def save(self):
        data=self._payload()
        if self.store.save(data):
            self._root=data
            return True
        return False

    def _commit_incubation(self, document, pet=None):
        previous=deepcopy(self._root)
        if pet is not None:
            if pet.id in self._pets:
                raise ValueError('Hatch pet identity already exists')
            self._pets[pet.id]=pet
        try:
            validate_incubation(document,self.pets)
            self._root['incubation']=deepcopy(document)
            if not self.save():
                raise OSError('Could not save incubation. Please try again.')
        except Exception:
            self._root=previous
            if pet is not None:self._pets.pop(pet.id,None)
            raise

    def claim_starter_egg(self):
        return self.nursery.claim_starter()

    def hatch_egg(self, egg_id):
        return self.nursery.hatch(egg_id)

    def create(self,species,name):
        pet=Pet.create(species,name)
        self._pets[pet.id]=pet
        if not self.save():
            del self._pets[pet.id]
            raise OSError('Could not persist new pet')
        return pet

    def select(self,pet_id):
        if pet_id not in self._pets:
            raise KeyError(pet_id)
        previous=self._selected_id
        self._selected_id=pet_id
        try:
            if not self.save():
                raise OSError('Could not persist selection')
        except Exception:
            self._selected_id=previous
            raise
        return self.selected_pet

    def update(self,pet_id,**changes):
        pet=self._pets[pet_id]
        allowed={'name','hunger','energy','happiness','level','xp','evolution_state','habitat'}
        if set(changes)-allowed:
            raise ValueError('Identity, species and origin cannot be changed')
        previous=pet.to_record()
        record=pet.to_record();record.update(deepcopy(changes))
        validated=Pet.from_record(record)
        for key in changes:
            setattr(pet,key,deepcopy(getattr(validated,key)))
        if not self.save():
            for key in changes:
                setattr(pet,key,deepcopy(previous[key]))
            raise OSError('Could not persist pet update')
        return pet

class PetNeeds:
    """Phase 1 fullness API backed by a generic pet's hunger (inverse scale)."""
    def __init__(self,pet,save_callback):
        self.pet=pet
        self._save=save_callback

    @property
    def food(self):return 100-self.pet.hunger
    @food.setter
    def food(self,value):self.pet.hunger=100-value
    @property
    def energy(self):return self.pet.energy
    @energy.setter
    def energy(self,value):self.pet.energy=value
    @property
    def happiness(self):return self.pet.happiness
    @happiness.setter
    def happiness(self,value):self.pet.happiness=value

    def save(self):
        return self._save()

    def decay(self):
        self.pet.hunger=min(100,self.pet.hunger+1)
        self.pet.energy=max(0,self.pet.energy-1)
        self.pet.happiness=max(0,self.pet.happiness-1)
