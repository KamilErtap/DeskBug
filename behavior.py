"""Small deterministic movement and web helpers, independent of Qt."""
import math

def turn_towards(angle, target, blend=0.16):
    return angle + ((target - angle + 180) % 360 - 180) * blend

def step_towards(x, y, tx, ty, speed):
    distance = math.hypot(tx-x, ty-y)
    if distance == 0:
        return x, y
    step = min(speed, distance)
    return x + (tx-x)/distance*step, y + (ty-y)/distance*step

def edge_key(start, end):
    return frozenset((start['name'], end['name']))


def movement_speed(food,energy,base_speed,profile_speed):
    """Logical pixels per 30 ms tick, before animation-pace scaling."""
    return max(.45,base_speed*(.55+food/200)*(.55+energy/200))*profile_speed


def pause_probability(energy,bonus=0):
    return min(.95,max(0,.15+(100-energy)*.007+bonus))


def exploration_reward(previous,distance,threshold=200):
    """Return whole exploration units and carry; never award for zero motion."""
    if not all(math.isfinite(value) and value>=0 for value in (previous,distance)) or threshold<=0:
        raise ValueError('Exploration distance must be finite and nonnegative')
    units=int((previous+distance)//threshold)
    return units,(previous+distance)%threshold


def caterpillar_segments(phase,walking=0,sleeping=0,eating=0,frightened=0):
    """Head-last segment centers; drawing and tests share this pure gait."""
    spacing=6.1*(1-.30*sleeping-.12*frightened)
    return tuple(((index-3)*spacing,
                  math.sin(phase*1.5-index*.85)*2.1*walking
                  +math.sin(index*.7)*5*sleeping
                  +(math.sin(phase*3)*1.5*eating if index==6 else 0))
                 for index in range(7))


def advance_motion(x,y,tx,ty,speed,motion='crawl',phase=0):
    """Flight follows the same target with a small continuous lateral sway."""
    nx,ny=step_towards(x,y,tx,ty,speed)
    distance=math.hypot(tx-x,ty-y)
    if motion=='flight' and distance>4:
        sway=math.sin(phase*.65)*min(.28,distance/80,speed*.25)
        nx-=(ty-y)/distance*sway;ny+=(tx-x)/distance*sway
    return nx,ny
