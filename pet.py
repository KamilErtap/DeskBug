"""Generic pet identity/state, independent of Qt and persistence."""
from copy import deepcopy
from dataclasses import dataclass, field
from uuid import UUID, uuid4, uuid5, NAMESPACE_URL
from species import SPECIES
from metamorphosis import validate_metamorphosis

WEBBY_ID = str(uuid5(NAMESPACE_URL, 'deskbug:legacy:webby'))
WEBBY_ORIGIN = 'legacy:webby'

@dataclass
class Pet:
    id: str
    species: str
    name: str
    hunger: int = 15
    energy: int = 75
    happiness: int = 90
    level: int = 1
    xp: int = 0
    evolution_state: dict = field(default_factory=dict)
    habitat: dict = field(default_factory=dict)
    origin: str | None = None
    extra: dict = field(default_factory=dict, repr=False)

    def __setattr__(self, key, value):
        if key == 'id' and hasattr(self, 'id'):
            raise AttributeError('Pet identity is immutable')
        object.__setattr__(self, key, value)

    @property
    def life_stage(self):
        lifecycle=self.evolution_state.get('metamorphosis')
        if lifecycle:
            return {'cocoon':'Cocoon','ready_to_emerge':'Ready to emerge','butterfly':'Butterfly'}[lifecycle['state']]
        definition = SPECIES.get(self.species)
        return definition.life_stage(self.level) if definition else 'Unknown'

    def to_record(self):
        data = deepcopy(self.extra)
        for key in ('id','species','name','hunger','energy','happiness','level','xp','evolution_state','habitat','origin'):
            data[key] = deepcopy(getattr(self,key))
        return data

    @classmethod
    def from_record(cls, data):
        if not isinstance(data,dict):
            raise ValueError('Pet must be an object')
        try:
            identifier = str(UUID(data['id']))
            if identifier != data['id']:
                raise ValueError('Pet ID must be a canonical UUID')
            for key in ('species','name'):
                if not isinstance(data[key],str) or not data[key].strip() or len(data[key]) > 120:
                    raise ValueError(f'Invalid pet {key}')
            for key,low,high in (('hunger',0,100),('energy',0,100),('happiness',0,100),('level',1,1000000),('xp',0,1000000000)):
                if type(data[key]) is not int or not low <= data[key] <= high:
                    raise ValueError(f'Invalid pet {key}')
            if not isinstance(data.get('evolution_state'),dict) or not isinstance(data.get('habitat'),dict):
                raise ValueError('Invalid evolution or habitat')
            validate_metamorphosis(data['species'],data['evolution_state'])
            if data.get('origin') is not None and not isinstance(data['origin'],str):
                raise ValueError('Invalid origin')
            known = ('id','species','name','hunger','energy','happiness','level','xp','evolution_state','habitat','origin')
            return cls(**{key:deepcopy(data.get(key)) for key in known}, extra={key:deepcopy(value) for key,value in data.items() if key not in known})
        except (KeyError,TypeError,AttributeError) as error:
            raise ValueError('Invalid pet record') from error

    @classmethod
    def create(cls, species, name):
        if species not in SPECIES:
            raise ValueError('Species is not registered')
        return cls.from_record(cls(str(uuid4()),species,name).to_record())
