"""Pure collection queries. Never reorder/mutate the authoritative pet sequence."""
from metamorphosis import Cocoon, DEFAULT_PUPATION_LEVEL

SORTS=('acquisition','name','species','level')
SPECIES_FILTERS=('all','spider','caterpillar')
STAGE_FILTERS=('all','stage:Baby','stage:Juvenile','stage:Adult','stage:Young','stage:Growing','stage:Mature',
               'form:caterpillar','form:ready_to_pupate','form:cocoon','form:ready_to_emerge','form:butterfly')


def lifecycle_state(pet,now,minimum_level=DEFAULT_PUPATION_LEVEL):
    if pet.species!='caterpillar':return 'unavailable',None
    data=pet.evolution_state.get('metamorphosis')
    if data is None:return ('ready_to_pupate' if pet.level>=minimum_level else 'caterpillar'),None
    cocoon=Cocoon.from_record(data).observe(now)
    return cocoon.state,cocoon


def collection_query(pets, *, species='all',stage='all',sort='acquisition',now,minimum_level=DEFAULT_PUPATION_LEVEL):
    if species not in SPECIES_FILTERS or stage not in STAGE_FILTERS or sort not in SORTS:
        raise ValueError('Invalid collection view option')
    owned=tuple(pets)
    visible=[]
    for pet in owned:
        if species!='all' and pet.species!=species:continue
        if stage!='all':
            kind,value=stage.split(':',1)
            state,_=lifecycle_state(pet,now,minimum_level)
            if kind=='stage' and pet.life_stage!=value:continue
            if kind=='form':
                group={'caterpillar':('caterpillar','ready_to_pupate'),'cocoon':('cocoon','ready_to_emerge')}.get(value,(value,))
                if state not in group:continue
        visible.append(pet)
    # Python's stable sort retains acquisition order for equal keys.
    if sort=='name':visible.sort(key=lambda pet:pet.name.casefold())
    elif sort=='species':visible.sort(key=lambda pet:pet.species)
    elif sort=='level':visible.sort(key=lambda pet:-pet.level)
    return tuple(visible)
