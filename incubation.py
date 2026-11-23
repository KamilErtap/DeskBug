"""Egg lifecycle over PetManager's single atomic collection transaction."""
from copy import deepcopy
from dataclasses import replace
from eggs import Egg, EGG_SCHEMA_VERSION, STARTER_EGG_ID, as_utc, utc_now, validate_incubation, DEFAULT_INCUBATION_SECONDS
from pet import Pet
from species import SPECIES

class EggNursery:
    def __init__(self, manager, clock=utc_now, incubation_seconds=DEFAULT_INCUBATION_SECONDS):
        self.manager=manager
        self.clock=clock
        if type(incubation_seconds) is not int or not 1 <= incubation_seconds <= 604800:
            raise ValueError('Invalid starter incubation duration')
        self.incubation_seconds=incubation_seconds

    def document(self):
        data=deepcopy(self.manager._root.get('incubation',{
            'schema_version':EGG_SCHEMA_VERSION,'starter_claimed':False,'eggs':[]}))
        validate_incubation(data,self.manager.pets)
        return data

    @property
    def eggs(self):
        return validate_incubation(self.document(),self.manager.pets)

    @property
    def starter_claimed(self):
        return self.document()['starter_claimed']

    def claim_starter(self):
        document=self.document()
        if document['starter_claimed']:
            return next(egg for egg in self.eggs if egg.id==STARTER_EGG_ID)
        egg=Egg(STARTER_EGG_ID,'caterpillar',as_utc(self.clock()),self.incubation_seconds,
                rarity='Common',visual_variant='moss')
        document['starter_claimed']=True
        document['eggs'].append(egg.to_record())
        self.manager._commit_incubation(document)
        return egg

    def refresh(self, now=None):
        document=self.document()
        now=as_utc(self.clock() if now is None else now)
        eggs=tuple(egg.observe(now) for egg in self.eggs)
        updated=[egg.to_record() for egg in eggs]
        if updated!=document['eggs']:
            document['eggs']=updated
            self.manager._commit_incubation(document)
        return eggs

    def hatch(self, egg_id):
        document=self.document()
        eggs=list(self.eggs)
        index=next((i for i,egg in enumerate(eggs) if egg.id==egg_id),None)
        if index is None:raise KeyError(egg_id)
        egg=eggs[index]
        if egg.status=='hatched':return self.manager.get(egg.linked_pet_id)
        egg=egg.observe(self.clock())
        if egg.status!='ready':raise ValueError('This egg is still incubating')
        pet=Pet(egg.hatch_pet_id,egg.species_id,
                'Moss' if egg.id==STARTER_EGG_ID else SPECIES[egg.species_id].display_name,
                origin=f'egg:{egg.id}',extra={'egg_rarity':egg.rarity,'egg_variant':egg.visual_variant})
        eggs[index]=replace(egg,status='hatched',linked_pet_id=pet.id)
        document['eggs']=[item.to_record() for item in eggs]
        # A single replacement commits the pet and egg link together. No second
        # file or intermediate "pet created, egg pending" state exists.
        self.manager._commit_incubation(document,pet)
        return pet
