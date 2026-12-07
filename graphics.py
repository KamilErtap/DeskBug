"""Painter-only artwork; no simulation or filesystem side effects."""
import math
from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import QColor, QPen, QPainterPath, QRadialGradient

def silk(painter, start, end, alpha=85):
    path = QPainterPath(QPointF(start['x'], start['y']))
    dx, dy = end['x']-start['x'], end['y']-start['y']
    sag = min(22, math.hypot(dx,dy)*0.055)
    path.quadTo(QPointF((start['x']+end['x'])/2, (start['y']+end['y'])/2+sag), QPointF(end['x'],end['y']))
    painter.setPen(QPen(QColor(211,201,229,alpha),0.85))
    painter.drawPath(path)

def draw_webs(self, painter):
    if not self.settings.web_visible:
        return
    painter.save()
    painter.setBrush(Qt.BrushStyle.NoBrush)
    for edge in self.web_edges:
        silk(painter, edge['start'], edge['end'])
    if self.last_anchor is not None and self.current_icon is not None and self.last_anchor is not self.current_icon and not self.scared_frames:
        silk(painter,self.last_anchor,{'x':self.x,'y':self.y},55)
    painter.restore()

def draw_home(self, painter):
    if self.home_icon is None or not self.settings.web_visible:
        return
    painter.save()
    painter.translate(self.home_icon['x'],self.home_icon['y'])
    painter.setBrush(Qt.BrushStyle.NoBrush)
    for ring in range(5):
        path = QPainterPath()
        for i in range(49):
            a = i*math.tau/48
            radius = 14 + ring*3.7 + math.sin(a*5+ring)*1.2
            point = QPointF(math.cos(a)*radius,math.sin(a)*radius*0.78)
            if i == 0: path.moveTo(point)
            else: path.lineTo(point)
        painter.setPen(QPen(QColor(199,181,226,55+ring*9),0.7))
        painter.drawPath(path)
    for i in range(9):
        a = i*math.tau/9
        painter.drawLine(QPointF(math.cos(a)*11,math.sin(a)*9),QPointF(math.cos(a)*31,math.sin(a)*24))
    if self.sleeping:
        gradient = QRadialGradient(0,0,26)
        gradient.setColorAt(0,QColor(176,151,211,40))
        gradient.setColorAt(1,QColor(176,151,211,0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(gradient)
        painter.drawEllipse(QRectF(-28,-24,56,48))
    painter.restore()

def draw_spider(self, painter):
    character = self.character
    a, w, phase = character.appearance, character.weights, character.phase
    sleeping, walking = w['sleeping'], w['walking']
    fright, eating, celebration = w['frightened'], w['eating'], w['celebrating']
    waking = w['waking']
    breath = math.sin(phase * 0.24) * (0.018 + sleeping * 0.012)
    bounce = abs(math.sin(phase * 1.5)) * celebration * 3
    painter.save()
    painter.translate(self.x, self.y - bounce)
    painter.rotate(self.heading + 90 + math.sin(phase*5)*fright*2)
    painter.scale(1 + breath + fright * 0.04, 1 - breath)
    accent = QColor(*(round(value) for value in a['accent']))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    pen = QPen(accent.darker(135), 1.8 + fright * 0.4)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    painter.setPen(pen)
    for side in (-1, 1):
        for i in range(4):
            # Alternating diagonal pairs keep the gait coherent on both sides.
            wave = math.sin(phase + i * math.pi + (math.pi if side < 0 else 0))
            stride = wave * (walking * 3 + fright * 5)
            span = a['leg_span'] * (1 - sleeping * 0.55 + fright * 0.13)
            sweep = (-16 + i * 10) * a['leg_sweep']
            knee = QPointF(side * span * 0.68, sweep * 0.65 + stride - waking * 2)
            foot = QPointF(side * (span - abs(i-1.5)*1.5 - span*0.5*sleeping), sweep*(1-sleeping*0.45) + stride)
            if i < 2:
                foot += QPointF(-side * eating * (4 + math.sin(phase*2)*1.5), eating * 7)
            path = QPainterPath(QPointF(side*6, -5+i*3))
            path.quadTo(knee, foot)
            painter.drawPath(path)
    painter.setPen(QPen(accent, 0.65))
    gradient = QRadialGradient(-4, 3, a['abdomen_height'] * 1.4)
    gradient.setColorAt(0, accent.darker(155))
    gradient.setColorAt(1, QColor('#322e3c'))
    painter.setBrush(gradient)
    aw, ah = a['abdomen_width'], a['abdomen_height']
    painter.drawEllipse(QRectF(-aw, -1, aw*2, ah*2))
    # A restrained dorsal silk mark keeps the same identity at every age.
    painter.setPen(QPen(QColor(accent.red(),accent.green(),accent.blue(),100), 1))
    mark = QPainterPath(QPointF(-3, ah*0.65))
    mark.quadTo(QPointF(0, ah*0.35), QPointF(3, ah*0.65))
    painter.drawPath(mark)
    painter.setPen(QPen(accent, 0.6))
    painter.setBrush(QColor('#51465e'))
    hw, hh = a['head_width'], a['head_height']
    painter.drawEllipse(QRectF(-hw, -hh*1.5, hw*2, hh*2))
    painter.setPen(Qt.PenStyle.NoPen)
    eye = a['eye_size'] * (1 + fright*0.18)
    openness = max(0.05, 1 - sleeping*0.95)
    for x in (-a['eye_spacing'], a['eye_spacing']):
        painter.setBrush(QColor('#f0e9f5'))
        painter.drawEllipse(QRectF(x-eye, -5-eye*openness, eye*2, eye*2*openness))
        painter.setBrush(QColor('#292333'))
        painter.drawEllipse(QRectF(x-eye*0.45, -5-eye*0.7*openness, eye*0.9, eye*1.4*openness))
        painter.setBrush(QColor('#ffffff'))
        painter.drawEllipse(QRectF(x-0.5, -6.5*openness, 1.2, 1.2*openness))
    painter.setBrush(QColor(accent.red(),accent.green(),accent.blue(),round(180*a['extra_eyes'])))
    for x in (-2, 2):
        painter.drawEllipse(QRectF(x-0.8,-10,1.6,1.6))
    painter.setBrush(QColor(207,153,178,110))
    painter.drawEllipse(QRectF(-8,-2,4,2))
    painter.drawEllipse(QRectF(4,-2,4,2))
    if eating > 0.01:
        painter.setBrush(QColor(194,165,134,round(220*eating)))
        painter.drawEllipse(QRectF(-2,-15+math.sin(phase*2),4,3))
    if celebration > 0.01:
        painter.setPen(QPen(QColor(accent.red(),accent.green(),accent.blue(),round(170*celebration)),1))
        for i in range(5):
            angle = i*math.tau/5 + phase*0.15
            center = QPointF(math.cos(angle)*34,math.sin(angle)*34)
            painter.drawLine(center+QPointF(-1.5,0),center+QPointF(1.5,0))
            painter.drawLine(center+QPointF(0,-1.5),center+QPointF(0,1.5))
    painter.restore()


def draw_caterpillar(self,painter):
    from behavior import caterpillar_segments
    c=self.character;w=c.weights;phase=c.phase
    sleeping=w['sleeping'];eating=w['eating'];fright=w['frightened'];waking=w['waking']
    centers=caterpillar_segments(phase,w['walking']+fright*.65,sleeping,eating,fright)
    centers=tuple((x*(1+waking*.05),y-(waking*1.5 if i==6 else 0)) for i,(x,y) in enumerate(centers))
    painter.save()
    try:
        painter.translate(self.x,self.y-abs(math.sin(phase*1.5))*w['celebrating']*2)
        painter.rotate(self.heading)
        growth=c.appearance['abdomen_width']/10
        breath=math.sin(phase*.24)*.018
        painter.scale(growth*(1+breath),growth*(1-breath))
        pen=QPen(QColor('#52664a'),1.5);pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        for i,(x,y) in enumerate(centers[1:6]):
            stride=math.sin(phase*1.5-i*.85)*1.5*w['walking']
            for side in (-1,1):
                painter.drawLine(QPointF(x-1,y+side*4),QPointF(x-2+stride,y+side*(8-3*sleeping)))
        for i,(x,y) in enumerate(centers):
            radius=4.4 if i==0 else 6.8 if i==6 else 6.0+i*.10
            gradient=QRadialGradient(x-1.5,y-2,radius*1.5)
            gradient.setColorAt(0,QColor('#c0d9a0') if i==6 else QColor('#afcd8e'))
            gradient.setColorAt(1,QColor('#65864f'))
            painter.setBrush(gradient);painter.setPen(QPen(QColor('#8fac74'),.65))
            painter.drawEllipse(QRectF(x-radius,y-radius,radius*2,radius*2))
            if 0<i<6:
                painter.setPen(Qt.PenStyle.NoPen);painter.setBrush(QColor(218,235,184,110))
                painter.drawEllipse(QRectF(x-2,y-4,2,1.5))
        hx,hy=centers[-1]
        painter.setBrush(Qt.BrushStyle.NoBrush);painter.setPen(QPen(QColor('#78935e'),1))
        for side in (-1,1):
            antenna=QPainterPath(QPointF(hx+1,hy+side*4))
            antenna.quadTo(QPointF(hx+4,hy+side*10),QPointF(hx+7,hy+side*8))
            painter.drawPath(antenna)
        painter.setPen(Qt.PenStyle.NoPen)
        openness=max(.06,1-.94*sleeping)
        for side in (-1,1):
            ey=hy+side*2.9
            painter.setBrush(QColor('#f4f0de'))
            painter.drawEllipse(QRectF(hx+.7,ey-2.2*openness,3.8,4.4*openness))
            painter.setBrush(QColor('#303c28'))
            painter.drawEllipse(QRectF(hx+2.2,ey-1.5*openness,1.9,3*openness))
            painter.setBrush(QColor('#ffffff'))
            painter.drawEllipse(QRectF(hx+2.5,ey-1.2*openness,.8,.8*openness))
        painter.setBrush(QColor(191,155,125,100))
        painter.drawEllipse(QRectF(hx-1,hy-5,2,1.2))
        painter.drawEllipse(QRectF(hx-1,hy+3.8,2,1.2))
        if eating>.01:
            painter.setBrush(QColor(134,178,94,round(230*eating)))
            painter.drawEllipse(QRectF(hx+7,hy-2,7,4))
            painter.setPen(QPen(QColor(88,120,65,round(220*eating)),.7))
            painter.drawLine(QPointF(hx+7,hy),QPointF(hx+13,hy))
        if w['celebrating']>.01:
            painter.setPen(QPen(QColor(196,215,160,round(160*w['celebrating'])),1))
            for i in range(3):
                x=-12+i*15;y=-13-abs(math.sin(phase+i))*3
                painter.drawLine(QPointF(x-1.5,y),QPointF(x+1.5,y))
                painter.drawLine(QPointF(x,y-1.5),QPointF(x,y+1.5))
    finally:painter.restore()


RENDERERS={'spider':draw_spider,'caterpillar':draw_caterpillar}


def draw_cocoon(self,painter):
    painter.save()
    try:
        painter.translate(self.x,self.y)
        breath=math.sin(self.character.phase*.35)*.012
        painter.scale(1+breath,1-breath)
        painter.setPen(QPen(QColor(190,199,166,130),.8))
        painter.drawLine(QPointF(0,-25),QPointF(0,-15))
        gradient=QRadialGradient(-4,-6,27)
        gradient.setColorAt(0,QColor('#c5cf9d'));gradient.setColorAt(1,QColor('#657956'))
        painter.setBrush(gradient);painter.setPen(QPen(QColor('#a4b585'),.8))
        path=QPainterPath(QPointF(0,-16))
        path.cubicTo(-13,-10,-11,12,0,19)
        path.cubicTo(11,12,13,-10,0,-16)
        painter.drawPath(path)
        painter.setBrush(Qt.BrushStyle.NoBrush);painter.setPen(QPen(QColor(217,222,181,110),.75))
        for y in (-9,-3,3,9):
            seam=QPainterPath(QPointF(-7,y));seam.quadTo(QPointF(0,y+6),QPointF(7,y));painter.drawPath(seam)
    finally:painter.restore()


def draw_butterfly(self,painter):
    c=self.character;w=c.weights;phase=c.phase
    sleep=w['sleeping'];moving=w['walking']+w['frightened']*.5
    hover=math.sin(phase*.35)*(1-sleep)*(1+moving)
    flutter=(.45+.55*abs(math.sin(phase*1.5)))*(1-sleep)
    spread=3+18*flutter*(.45+.55*min(1,moving+w['waking']+.25))
    painter.save()
    try:
        painter.translate(self.x,self.y+hover)
        painter.rotate(self.heading+90)
        for side in (-1,1):
            painter.save();painter.scale(side,1)
            gradient=QRadialGradient(8,-8,25)
            gradient.setColorAt(0,QColor('#d6c3a3'));gradient.setColorAt(.65,QColor('#b49ac2'));gradient.setColorAt(1,QColor('#655678'))
            painter.setBrush(gradient);painter.setPen(QPen(QColor('#a994b4'),.7))
            wing=QPainterPath(QPointF(1,-3))
            wing.cubicTo(spread,-29,spread*1.4,-5,4,5)
            wing.cubicTo(spread*1.2,24,spread*.35,22,1,5)
            painter.drawPath(wing)
            painter.setPen(QPen(QColor(231,214,190,120),.6))
            painter.drawLine(QPointF(3,0),QPointF(spread*.8,-10))
            painter.drawLine(QPointF(3,4),QPointF(spread*.65,13))
            painter.setPen(Qt.PenStyle.NoPen);painter.setBrush(QColor('#dfd2af'))
            painter.drawEllipse(QRectF(spread*.7-1,-12,2.5,3))
            painter.restore()
        painter.setPen(QPen(QColor('#84936c'),.7));painter.setBrush(QColor('#91a87b'))
        painter.drawEllipse(QRectF(-2.5,-7,5,20));painter.drawEllipse(QRectF(-4,-11,8,8))
        painter.setPen(QPen(QColor('#c9c9ab'),.8))
        for side in (-1,1):
            painter.drawLine(QPointF(side*1.5,-9),QPointF(side*5,-16))
        painter.setPen(Qt.PenStyle.NoPen)
        for x in (-2,2):
            painter.setBrush(QColor('#f1e9d8'));painter.drawEllipse(QRectF(x-1.2,-8,2.4,max(.35,3*(1-sleep))))
            painter.setBrush(QColor('#353340'));painter.drawEllipse(QRectF(x-.55,-7.5,1.1,max(.2,1.8*(1-sleep))))
        if w['eating']>.05:
            painter.setPen(QPen(QColor(180,161,134,round(230*w['eating'])),1))
            painter.drawArc(QRectF(-3,-18,6,7),0,240*16)
    finally:painter.restore()

RENDERERS.update(cocoon=draw_cocoon,butterfly=draw_butterfly)
