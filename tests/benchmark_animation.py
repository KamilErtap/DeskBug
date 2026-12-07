r"""Reproducible CPU microbenchmark; no desktop enumeration or save access.

Run: .venv\Scripts\python.exe tests/benchmark_animation.py
This measures offscreen drawing, not Windows compositor/Explorer latency.
"""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import time
import tracemalloc
from types import SimpleNamespace
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPainter
from animation import CharacterAnimation
from graphics import draw_spider, draw_webs, draw_home, draw_caterpillar, draw_cocoon, draw_butterfly
from species import SPECIES, definition_for_pet


def benchmark():
    controller=CharacterAnimation(10)
    tracemalloc.start()
    for _ in range(1000):controller.advance(.03,'walking',10)
    baseline=tracemalloc.get_traced_memory()[0]
    start=time.process_time()
    for _ in range(50000):controller.advance(.03,'walking',10)
    controller_seconds=time.process_time()-start
    retained=tracemalloc.get_traced_memory()[0]-baseline
    tracemalloc.stop()
    image=QImage(1536,864,QImage.Format.Format_ARGB32_Premultiplied)
    anchors=[{'x':80+(i%6)*240,'y':80+(i//6)*220} for i in range(12)]
    edges=[{'start':anchors[i%12],'end':anchors[(i+5)%12]} for i in range(25)]
    pet=SimpleNamespace(character=controller,x=700,y=400,heading=-90,settings=SimpleNamespace(web_visible=True),
                        web_edges=edges,last_anchor=anchors[0],current_icon=anchors[1],scared_frames=0,
                        sleeping=False,home_icon=anchors[0])
    start=time.process_time()
    for _ in range(300):
        image.fill(Qt.GlobalColor.transparent)
        painter=QPainter(image)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            draw_webs(pet,painter);draw_home(pet,painter);draw_spider(pet,painter)
        finally:painter.end()
    render_seconds=time.process_time()-start
    print(f'Controller (tracemalloc enabled): {controller_seconds/50000*1e6:.1f} us/tick; retained allocation change: {retained} bytes after 50,000 ticks')
    print(f'1536x864 offscreen surface, 25 silk edges + nest + Adult: {render_seconds/300*1000:.2f} ms/frame CPU average (300 frames)')

    caterpillar=CharacterAnimation(1,SPECIES['caterpillar'].animation_profile)
    pet.character=caterpillar;pet.heading=0
    start=time.process_time()
    for _ in range(50000):caterpillar.advance(.03,'walking')
    print(f'Caterpillar controller: {(time.process_time()-start)/50000*1e6:.1f} us/tick CPU average (50,000 ticks)')
    start=time.process_time()
    for _ in range(300):
        image.fill(Qt.GlobalColor.transparent)
        painter=QPainter(image)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            draw_caterpillar(pet,painter)
        finally:painter.end()
    print(f'Caterpillar, same 1536x864 surface, no silk: {(time.process_time()-start)/300*1000:.2f} ms/frame CPU average (300 frames)')

    for state,renderer in (('cocoon',draw_cocoon),('butterfly',draw_butterfly)):
        lineage=SimpleNamespace(species='caterpillar',evolution_state={'metamorphosis':{'state':state}})
        pet.character=CharacterAnimation(5,definition_for_pet(lineage).animation_profile)
        pet.character.advance(.3,'walking' if state=='butterfly' else 'idle',5)
        start=time.process_time()
        for _ in range(300):
            image.fill(Qt.GlobalColor.transparent)
            painter=QPainter(image)
            try:
                painter.setRenderHint(QPainter.RenderHint.Antialiasing)
                renderer(pet,painter)
            finally:painter.end()
        print(f'{state.title()}, same 1536x864 surface: {(time.process_time()-start)/300*1000:.2f} ms/frame CPU average (300 frames)')

if __name__=='__main__':benchmark()
