#!/usr/bin/env python3
"""A terminal particle swarm, ported from the ThreeJSParticleSwarm page."""
import argparse
import json
import math
import os
import re
import select
import shutil
import signal
import sys
import time

try:
    import termios
    import tty
except ImportError:
    termios = tty = None

# ================================ JS MATH ================================
# Python's libm is used for the page's GLSL transcendental operations. Scalar
# operations retain the GLSL expression order; no float sum() is used.
def js_exp(x): return math.exp(x)
def js_sin(x): return math.sin(x)
def js_cos(x): return math.cos(x)
def js_sqrt(x): return math.sqrt(x)
def js_floor(x): return math.floor(x)
def js_pow(x, y): return math.pow(x, y)
def js_hypot(x, y): return math.hypot(x, y)

M32 = 0xffffffff
SEED = 20261220

def imul(a, b): return (a * b) & M32

def mulberry32(seed):
    a = seed & M32
    def rng():
        nonlocal a
        a = (a + 0x6D2B79F5) & M32
        t = a
        t = imul(t ^ (t >> 15), t | 1)
        t = (t ^ (t + imul(t ^ (t >> 7), t | 61))) & M32
        return ((t ^ (t >> 14)) & M32) / 4294967296
    return rng

# ================================ PAGE (port of index.html) ================================
# Three.js camera and controls, index.html lines 160-166, 260-261, 294-345.
FOV = 45.0                                      # l.165 PerspectiveCamera(45, 1, 0.1, 100)
CAMERA_Z = 10.0                                 # l.166 camera.position.set(0, 0, 10)
PARTICLE_SIZES = (512, 1024)                    # l.128-129 data-size
DEFAULT_SIZE = 1024                             # l.129 aria-pressed=true
DEFAULT_WORD = "swarm"                          # l.116 value; maxlength 14
WORD_MAX = 14                                   # l.116 maxlength
DEFAULT_FLOW, DEFAULT_PULL = 1.0, 8.0           # l.132-133
DEFAULT_BRUSH, DEFAULT_POINT_SIZE = 1.2, 1.4    # l.134-135
COLORS = (0x4f6bff, 0xc06bff, 0x8ff5ff)          # l.261 uColA/B/C
POINT_ALPHA = 0.16                              # l.260; l.387 uses 0.45 for 512
BACKGROUND = (4, 5, 10)                         # l.161 clear color 0x04050a
CONTROL = False


def smoothstep(edge0, edge1, x):
    # GLSL smoothstep from velShader, l.238. Defined for edge0 < edge1.
    t = min(1.0, max(0.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def fill_targets(data, count, px, vis_w, vis_h, rand):
    """Port of fillTargets(), index.html lines 329-341; preserve random draw order."""
    bw = px["maxX"] - px["minX"] + 1
    bh = px["maxY"] - px["minY"] + 1
    s = min((vis_w * 0.82) / bw, (vis_h * 0.5) / bh)
    cx = (px["minX"] + px["maxX"] + 1) / 2
    cy = (px["minY"] + px["maxY"] + 1) / 2
    for i in range(count):
        k = px["filled"][math.floor(rand() * len(px["filled"]))]
        x = (k % px["W"]) + rand()
        y = math.floor(k / px["W"]) + rand()
        data[i * 4] = (x - cx) * s
        data[i * 4 + 1] = -(y - cy) * s
        data[i * 4 + 2] = (rand() - 0.5) * 0.16
        data[i * 4 + 3] = 1.0


def word_pixels(text, width=2048, height=512):
    """Small bitmap substitute for canvas pixels; page canvas/font rasterization is platform-specific."""
    # A compact 5x7 face keeps the terminal word legible without a font dependency.
    glyphs = {
        'a':('01110','10001','11111','10001','10001','10001','10001'), 'b':('11110','10001','10001','11110','10001','10001','11110'),
        'c':('01111','10000','10000','10000','10000','10000','01111'), 'd':('11110','10001','10001','10001','10001','10001','11110'),
        'e':('11111','10000','10000','11110','10000','10000','11111'), 'f':('11111','10000','10000','11110','10000','10000','10000'),
        'g':('01111','10000','10000','10111','10001','10001','01110'), 'h':('10001','10001','10001','11111','10001','10001','10001'),
        'i':('111','010','010','010','010','010','111'), 'j':('001','000','001','001','001','101','010'),
        'k':('10001','10010','10100','11000','10100','10010','10001'), 'l':('100','100','100','100','100','100','111'),
        'm':('10001','11011','10101','10101','10001','10001','10001'), 'n':('10001','11001','10101','10011','10001','10001','10001'),
        'o':('01110','10001','10001','10001','10001','10001','01110'), 'p':('11110','10001','10001','11110','10000','10000','10000'),
        'q':('01110','10001','10001','10001','10101','10010','01101'), 'r':('11110','10001','10001','11110','10100','10010','10001'),
        's':('01111','10000','10000','01110','00001','00001','11110'), 't':('11111','00100','00100','00100','00100','00100','00100'),
        'u':('10001','10001','10001','10001','10001','10001','01110'), 'v':('10001','10001','10001','10001','10001','01010','00100'),
        'w':('10001','10001','10001','10101','10101','10101','01010'), 'x':('10001','10001','01010','00100','01010','10001','10001'),
        'y':('10001','10001','01010','00100','00100','00100','00100'), 'z':('11111','00001','00010','00100','01000','10000','11111'),
        '0':('01110','10001','10011','10101','11001','10001','01110'), '1':('00100','01100','00100','00100','00100','00100','01110'),
        '2':('01110','10001','00001','00010','00100','01000','11111'), '3':('11110','00001','00001','01110','00001','00001','11110'),
        '4':('00010','00110','01010','10010','11111','00010','00010'), '5':('11111','10000','10000','11110','00001','00001','11110'),
        '6':('01110','10000','10000','11110','10001','10001','01110'), '7':('11111','00001','00010','00100','01000','01000','01000'),
        '8':('01110','10001','10001','01110','10001','10001','01110'), '9':('01110','10001','10001','01111','00001','00010','11100'),
    }
    text = text[:WORD_MAX].lower()
    filled = []
    min_x, min_y, max_x, max_y = width, height, -1, -1
    stride = 6
    ox = max(0, (width - max(1, len(text) * stride - 1)) // 2)
    oy = (height - 7) // 2
    for ci, ch in enumerate(text):
        rows = glyphs.get(ch)
        if not rows:
            continue
        for yy, row in enumerate(rows):
            for xx, bit in enumerate(row):
                if bit == '1':
                    x, y = ox + ci * stride + xx, oy + yy
                    filled.append(y * width + x)
                    min_x, min_y = min(min_x, x), min(min_y, y)
                    max_x, max_y = max(max_x, x), max(max_y, y)
    if not filled:
        return None
    return {"filled": filled, "W": width, "minX": min_x, "maxX": max_x, "minY": min_y, "maxY": max_y}


def simplex3(x, y, z):
    """Ashima/Gustavson 3D simplex noise, scalar GLSL port from index.html lines 177-215."""
    c1, c2 = 1 / 6, 1 / 3
    s = (x + y + z) * c2
    ix, iy, iz = math.floor(x + s), math.floor(y + s), math.floor(z + s)
    x0, y0, z0 = x - ix + (ix + iy + iz) * c1, y - iy + (ix + iy + iz) * c1, z - iz + (ix + iy + iz) * c1
    # GLSL step(x0.yzx, x0.xyz), then min/max select the simplex corners.
    gx, gy, gz = (1.0 if x0 >= y0 else 0.0), (1.0 if y0 >= z0 else 0.0), (1.0 if z0 >= x0 else 0.0)
    # Standard simplex rank ordering, ties use GLSL's step behavior.
    i1x, i1y, i1z = (1,0,0) if x0 >= y0 and x0 >= z0 else ((0,1,0) if y0 > x0 and y0 >= z0 else (0,0,1))
    i2x, i2y, i2z = (1,1,0) if z0 <= x0 and z0 <= y0 else ((1,0,1) if y0 <= x0 else (0,1,1))
    x1,y1,z1=x0-i1x+c1,y0-i1y+c1,z0-i1z+c1
    x2,y2,z2=x0-i2x+2*c1,y0-i2y+2*c1,z0-i2z+2*c1
    x3,y3,z3=x0-0.5,y0-0.5,z0-0.5
    def mod289(v): return v - math.floor(v * (1.0 / 289.0)) * 289.0
    def permute(v): return mod289(((v * 34.0) + 10.0) * v)
    ix,iy,iz=mod289(ix),mod289(iy),mod289(iz)
    p=[permute(permute(permute(iz+qz)+iy+qy)+ix+qx) for qx,qy,qz in ((0,0,0),(i1x,i1y,i1z),(i2x,i2y,i2z),(1,1,1))]
    # Vector GLSL gradient reconstruction, evaluated independently at four corners.
    accum = 0.0
    for j,(xx,yy,zz) in enumerate(((x0,y0,z0),(x1,y1,z1),(x2,y2,z2),(x3,y3,z3))):
        ji=p[j]-49.0*math.floor(p[j]*(1/7)*(1/7))
        x_=math.floor(ji*(1/7)); y_=math.floor(ji-7*x_)
        gx_=x_*(2/7)-13/14; gy_=y_*(2/7)-13/14
        h=1.0-abs(gx_)-abs(gy_)
        if h < 0:
            gx_ -= (1 if gx_ >= 0 else -1) * (1 if h <= 0 else 0)
            gy_ -= (1 if gy_ >= 0 else -1) * (1 if h <= 0 else 0)
        n=1.79284291400159-0.85373472095314*(gx_*gx_+gy_*gy_+h*h)
        dot=(gx_*xx+gy_*yy+h*zz)*n
        m=max(0.5-(xx*xx+yy*yy+zz*zz),0.0)
        accum += (m*m)*(m*m)*dot
    return 105.0*accum


def curl_noise(x, y, z):
    """Page noiseGrad/curl construction, index.html lines 216-222."""
    e=0.1
    n=simplex3(x,y,z)
    a=(simplex3(x+e,y,z)-n, simplex3(x,y+e,z)-n, simplex3(x,y,z+e)-n)
    n2=simplex3(x+31.4,y+17.2,z+5.9)
    b=(simplex3(x+31.4+e,y+17.2,z+5.9)-n2, simplex3(x+31.4,y+17.2+e,z+5.9)-n2, simplex3(x+31.4,y+17.2,z+5.9+e)-n2)
    ax,ay,az=a[0]/e,a[1]/e,a[2]/e
    bx,by,bz=b[0]/e,b[1]/e,b[2]/e
    return ay*bz-az*by, az*bx-ax*bz, ax*by-ay*bx


class Sim:
    """CPU sample of the page's per-particle GPU update; arrays carry state through every frame."""
    def __init__(self, seed=SEED, size=1024, count=128, word=DEFAULT_WORD):
        self.rng=mulberry32(seed); self.size=size; self.count=count
        self.pos=[]; self.vel=[]; self.target=[]
        for _ in range(count):
            self.pos.append([(self.rng()-0.5)*12,(self.rng()-0.5)*7,(self.rng()-0.5)*4])
            self.vel.append([0.0,0.0,0.0])
        self.form=0.0; self.flow=DEFAULT_FLOW; self.pull=DEFAULT_PULL; self.brush=DEFAULT_BRUSH
        self.point_size=DEFAULT_POINT_SIZE; self.mouse=[99.0,99.0]; self.mouse_on=0.0; self.time=0.0
        self.word=word; self.has_word=False; self.paused=False; self.typing=False
        self.vis_w=2*CAMERA_Z*math.tan(math.radians(FOV/2))*1.5
        self.vis_h=2*CAMERA_Z*math.tan(math.radians(FOV/2))
        self.apply_word()

    def apply_word(self):
        px=word_pixels(self.word)
        self.has_word=px is not None
        self.target=[[0.0,0.0,0.0] for _ in range(self.count)]
        if px:
            data=[0.0]*(self.count*4)
            fill_targets(data,self.count,px,self.vis_w,self.vis_h,self.rng)
            self.target=[[data[i*4],data[i*4+1],data[i*4+2]] for i in range(self.count)]

    def step(self, dt, reduced=False):
        if self.paused: return
        dt=min(dt,1/30)
        if not reduced: self.time += dt
        self.form += ((1.0 if self.has_word else 0.0)-self.form)*(1.0-js_exp(-dt*1.5))
        self.mouse_on *= js_exp(-dt*3.0)
        for i in range(self.count):
            p=self.pos[i]; v=self.vel[i]; tgt=self.target[i]
            cx,cy,cz=curl_noise(p[0]*0.3,p[1]*0.3,p[2]*0.3+self.time*0.04)
            flow=0.0 if reduced else self.flow
            acc=[cx*0.15*flow*(1.0-0.9*self.form)-p[0]*0.05*(1.0-self.form),
                 cy*0.15*flow*(1.0-0.9*self.form)-p[1]*0.05*(1.0-self.form),
                 cz*0.15*flow*(1.0-0.9*self.form)-p[2]*0.05*(1.0-self.form)]
            acc[0] += (tgt[0]-p[0])*self.pull*self.form
            acc[1] += (tgt[1]-p[1])*self.pull*self.form
            acc[2] += (tgt[2]-p[2])*self.pull*self.form
            dx,dy=p[0]-self.mouse[0],p[1]-self.mouse[1]
            r=js_hypot(dx,dy)
            k=(1.0-smoothstep(0.0,self.brush,r))*self.mouse_on
            inv=1.0/(r+1e-3); ux,uy=dx*inv,dy*inv
            acc[0] += (ux*60.0-uy*20.0)*k
            acc[1] += (uy*60.0+ux*20.0)*k
            v[0] += acc[0]*dt; v[1] += acc[1]*dt; v[2] += acc[2]*dt
            damp=js_exp(-dt*(0.8+4.0*self.form))
            v[0] *= damp; v[1] *= damp; v[2] *= damp
            p[0] += v[0]*dt; p[1] += v[1]*dt; p[2] += v[2]*dt

    def state(self):
        return {"form":self.form,"flow":self.flow,"pull":self.pull,"brush":self.brush,"mouse_on":self.mouse_on,"time":self.time,
                "pos":self.pos,"vel":self.vel,"targets":self.target}

# ================================ END PAGE ================================

# ================================ RENDER ================================
RAMP = " .,:-~=+*vxo%#&W@"
CSI_RE = re.compile(rb"\x1b\[([0-?]*)([ -/]*)([@-~])")
ESC_PREFIX_RE = re.compile(rb"^\x1b(?:\[|O)")
KEY_SEQUENCES = {b"\x1b[A":"UP",b"\x1b[B":"DOWN",b"\x1b[C":"RIGHT",b"\x1b[D":"LEFT",
                 b"\x1b[H":"HOME",b"\x1bOH":"HOME",b"\x1b[F":"END",b"\x1bOF":"END",
                 b"\x1bOP":"F1",b"\x1b[11~":"F1",b"\x1b[15~":"F5"}

ESC_WAIT=0.25
MIN_W,MIN_H=40,16

class View:
    def __init__(self,w,h): self.resize(w,h)
    def resize(self,w,h):
        self.w=max(1,w); self.h=max(1,h); self.pw=self.w; self.ph=max(1,(self.h-2)*2)
        self.aspect=self.pw/max(1,self.ph); self.table=[(x+0.5)/self.pw for x in range(self.pw)]


def clamp(x,a=0.0,b=1.0): return min(b,max(a,x))
def hexrgb(c): return ((c>>16)&255,(c>>8)&255,c&255)


def render_rgb(sim, view):
    w,h=view.pw,view.ph; n=w*h
    # Base night sky uses the page's exact clear colour with a subtle depth gradient.
    pixels=[list(BACKGROUND) for _ in range(n)]
    aspect=view.aspect; tan=math.tan(math.radians(FOV/2)); z=CAMERA_Z
    col_a,col_b,col_c=map(hexrgb,COLORS)
    count=sim.count
    for i in range(count):
        x,y,zp=sim.pos[i]
        depth=CAMERA_Z-zp
        if depth <= 0.1: continue
        nx=x/(depth*tan*aspect); ny=y/(depth*tan)
        if nx < -1 or nx > 1 or ny < -1 or ny > 1: continue
        sx=int((nx+1)*0.5*w); sy=int((1-ny)*0.5*h)
        if sx<0 or sx>=w or sy<0 or sy>=h: continue
        v=sim.vel[i]; speed=math.sqrt(v[0]*v[0]+v[1]*v[1]+v[2]*v[2])
        ref_x=((i % sim.size)+0.5)/sim.size; ref_y=(i//sim.size+0.5)/sim.size
        tint=(ref_x*7.13+ref_y*31.7)%1.0
        a=clamp(speed*0.3)
        c0=tuple((1-tint)*col_a[k]+tint*col_b[k] for k in range(3))
        c=tuple(c0[k]*(1-a)+col_c[k]*a for k in range(3))
        # Page point size is uSize * pixelRatio * (10 / -viewZ); terminal radius is capped for speed.
        radius=max(0.5,min(2.2,sim.point_size*10.0/depth*0.5))
        reach=max(1,math.ceil(radius))
        # Soft point glow approximates the circular fragment and additive blending.
        point_alpha = POINT_ALPHA if sim.size >= 1024 else 0.45
        for oy in range(-reach,reach+1):
            for ox in range(-reach,reach+1):
                rr=(ox*ox+oy*oy)/(4*radius*radius)
                if rr>0.25: continue
                xx,yy=sx+ox,sy+oy
                if 0<=xx<w and 0<=yy<h:
                    weight=max(0.0,1.0-rr*4)*point_alpha
                    px=pixels[yy*w+xx]
                    px[0]=min(255,px[0]+int(c[0]*weight)); px[1]=min(255,px[1]+int(c[1]*weight)); px[2]=min(255,px[2]+int(c[2]*weight))
    return pixels


def status(sim,fps):
    return [f"particle swarm · {'forming' if sim.has_word else 'smoke'} · {sim.count:,} samples · word {sim.word or '(none)'} · flow {sim.flow:.2f} pull {sim.pull:.1f}",
            f"brush {sim.brush:.2f} size {sim.point_size:.1f} · t {sim.time:.2f}s · {fps:.1f} fps · {'PAUSED' if sim.paused else 'Space pause'} · Q quit"]


def ansi_frame(sim,view,fps=30):
    pix=render_rgb(sim,view); out=[]
    out.extend(line[:view.pw] for line in status(sim,fps))
    for y in range(0,view.ph,2):
        row=[]
        for x in range(view.pw):
            a=pix[y*view.pw+x]; b=pix[min(y+1,view.ph-1)*view.pw+x]
            row.append(f"\x1b[38;2;{a[0]};{a[1]};{a[2]}m\x1b[48;2;{b[0]};{b[1]};{b[2]}m▀")
        out.append(''.join(row)+'\x1b[0m')
    return '\n'.join(out)


def plain_frame(sim,view):
    pix=render_rgb(sim,view); out=[line[:view.pw] for line in status(sim,30)]
    for y in range(0,view.ph,2):
        row=[]
        for x in range(view.pw):
            a=pix[y*view.pw+x]; b=pix[min(y+1,view.ph-1)*view.pw+x]
            lum=(max(a)+max(b))*0.5/255
            row.append(RAMP[min(len(RAMP)-1,int(lum*(len(RAMP)-1)))])
        out.append(''.join(row))
    return '\n'.join(out)


def read_keys(fd, timeout=0.0):
    ready,_,_=select.select([fd],[],[],timeout)
    if not ready:return []
    data=bytearray(os.read(fd,128)); keys=[]; i=0
    while i<len(data):
        if data[i]!=27:
            c=data[i]; keys.append('ENTER' if c in (10,13) else 'BACKSPACE' if c in (8,127) else 'TAB' if c==9 else chr(c)); i+=1; continue
        remain=bytes(data[i:])
        if len(remain)==1:
            ready,_,_=select.select([fd],[],[],ESC_WAIT)
            if ready:data.extend(os.read(fd,128)); continue
            keys.append('ESC'); i+=1; continue
        if remain.startswith(b"\x1b[<"):
            m=re.match(rb"\x1b\[<([0-9;]+)([Mm])",remain)
            if not m:
                ready,_,_=select.select([fd],[],[],ESC_WAIT)
                if ready:data.extend(os.read(fd,128)); continue
                i+=1; continue
            vals=list(map(int,m.group(1).split(b';'))); keys.append(('mouse',vals)); i+=len(m.group(0)); continue
        if ESC_PREFIX_RE.match(remain):
            m=CSI_RE.match(remain)
            if m:
                seq=m.group(0); keys.append(KEY_SEQUENCES.get(seq,'KEY')); i+=len(seq); continue
            if remain.startswith(b"\x1bO") and len(remain)>=3:
                seq=remain[:3]; keys.append(KEY_SEQUENCES.get(seq,'KEY')); i+=3; continue
            ready,_,_=select.select([fd],[],[],ESC_WAIT)
            if ready:data.extend(os.read(fd,128)); continue
            # Unknown or truncated escape sequences are consumed as one key event.
            i+=len(remain); continue
        keys.append('ESC'); i+=1
    return keys


def enter():
    if termios is None or not sys.stdin.isatty(): return None
    fd=sys.stdin.fileno(); old=termios.tcgetattr(fd); tty.setcbreak(fd)
    sys.stdout.write('\x1b[?1049h\x1b[?25l\x1b[?1000h\x1b[?1006h'); sys.stdout.flush()
    return fd,old

def leave(state):
    if state is None:return
    fd,old=state
    try: sys.stdout.write('\x1b[?1006l\x1b[?1000l\x1b[?25h\x1b[?1049l'); sys.stdout.flush(); termios.tcsetattr(fd,termios.TCSADRAIN,old)
    except Exception: pass

_SUSPEND=False
def on_tstp(_sig,_frame):
    global _SUSPEND
    _SUSPEND=True

def mouse_world(vals,view,sim):
    if len(vals)<3:return
    button,x,y=vals[:3]
    if button & 64:return
    nx=(x-1)/max(1,view.w)*2-1; ny=1-(y-1)/max(1,view.h)*2
    sim.mouse=[nx*sim.vis_w/2,ny*sim.vis_h/2]; sim.mouse_on=1.0


def controls(sim,keys,view):
    for k in keys:
        if isinstance(k,tuple): mouse_world(k[1],view,sim); continue
        if k in ('q','Q','ESC','\x03'): return False
        if sim.typing:
            if k=='ESC':sim.typing=False
            elif k=='ENTER':sim.typing=False;sim.apply_word()
            elif k=='BACKSPACE':sim.word=sim.word[:-1]
            elif len(k)==1 and k.isprintable() and len(sim.word)<WORD_MAX:sim.word+=k
            continue
        if k==' ': sim.paused=not sim.paused
        elif k in ('i','I'):sim.typing=True
        elif k=='UP':sim.flow=min(2,sim.flow+0.05)
        elif k=='DOWN':sim.flow=max(0,sim.flow-0.05)
        elif k=='RIGHT':sim.pull=min(20,sim.pull+0.5)
        elif k=='LEFT':sim.pull=max(1,sim.pull-0.5)
        elif k=='[':sim.brush=max(.3,sim.brush-.05)
        elif k==']':sim.brush=min(3,sim.brush+.05)
        elif k in ('+','='):sim.point_size=min(3,sim.point_size+.1)
        elif k in ('-','_'):sim.point_size=max(.5,sim.point_size-.1)
        elif k in ('1','2'):sim.size=512 if k=='1' else 1024;sim.count=min(sim.count,256)
    return True


def run_live(sim):
    global _SUSPEND
    for sig in (signal.SIGTERM, signal.SIGHUP): signal.signal(sig, lambda n, _: sys.exit(128 + n))
    state=enter(); old_handler=signal.signal(signal.SIGTSTP,on_tstp) if hasattr(signal,'SIGTSTP') else None
    last=time.monotonic(); frames=0; fps=30; view=View(shutil.get_terminal_size((80,24)).columns,shutil.get_terminal_size((80,24)).lines)
    try:
        while True:
            now=time.monotonic(); dt=min(now-last,1/30); last=now
            if _SUSPEND:
                _SUSPEND=False; leave(state); os.kill(os.getpid(),signal.SIGSTOP); state=enter()
            sz=shutil.get_terminal_size((80,24))
            if (sz.columns,sz.lines)!=(view.w,view.h): view.resize(sz.columns,sz.lines)
            if view.w<MIN_W or view.h<MIN_H:
                sys.stdout.write('\x1b[HMake the terminal at least 40x16.'); sys.stdout.flush()
            else:
                sim.step(dt); sys.stdout.write('\x1b[H'+ansi_frame(sim,view,fps)); sys.stdout.flush()
            frames+=1
            if frames%15==0: fps=15/max(1e-9,time.monotonic()-now+dt)
            if not controls(sim,read_keys(sys.stdin.fileno(),0.0),view):break
            spent=time.monotonic()-now
            if spent<1/30:time.sleep(1/30-spent)
    finally:
        leave(state)
        if old_handler is not None: signal.signal(signal.SIGTSTP,old_handler)


def selftest(control=False):
    r=mulberry32(1); known=[r() for _ in range(3)]
    expected=[0.6270739405881613,0.002735721180215478,0.5274470399599522]
    if any(abs(a-b)>1e-15 for a,b in zip(known,expected)):
        print('FAIL seeded random'); return 1
    curl=curl_noise(.17,-.28,.43)
    curl_expected=(1.6461855775527905,1.433490974024613,.9006631230105735)
    if any(abs(a-b)>1e-12 for a,b in zip(curl,curl_expected)):
        print('FAIL curl field'); return 1
    sim=Sim(seed=7,count=2)
    for _ in range(3):sim.step(1/60)
    expected_pos=[-5.855949029271895,-3.064195886585512,1.9073579999311592]
    if control:expected_pos[0]+=1e-4
    if any(abs(a-b)>1e-12 for a,b in zip(sim.pos[0],expected_pos)):
        print('FAIL physics known answer'); return 1
    px=word_pixels('a')
    if px is None or px['minX']>=px['maxX'] or px['minY']>=px['maxY']:
        print('FAIL word geometry'); return 1
    print('PASS seeded random, curl field, particle physics and word geometry')
    return 0


def dump_targets(seed=SEED):
    sample=Sim(seed=seed,size=512,count=24,word='')
    rng=sample.rng; count=sample.count
    px={"filled":[11,12,19,20,27,28,35,36],"W":16,"minX":3,"maxX":12,"minY":1,"maxY":8}
    data=[0.0]*(count*4)
    fill_targets(data,count,px,sample.vis_w,sample.vis_h,rng)
    print(json.dumps([data[i*4:i*4+4] for i in range(count)],separators=(',',':')))


def dump_frames(frames,control=False):
    sim=Sim(seed=SEED,size=512,count=24,word='')
    px={"filled":[11,12,19,20,27,28,35,36],"W":16,"minX":3,"maxX":12,"minY":1,"maxY":8}
    target_data=[0.0]*(sim.count*4)
    fill_targets(target_data,sim.count,px,sim.vis_w,sim.vis_h,sim.rng)
    sim.target=[[target_data[i*4],target_data[i*4+1],target_data[i*4+2]] for i in range(sim.count)]
    sim.has_word=True
    out=[]
    for n in range(1,frames+1):
        dt=(0.02 if n%17==0 else 1/30)
        if n==12:sim.mouse=[0.35,-0.2];sim.mouse_on=1.0
        sim.step(dt,reduced=n>=37 and n<48)
        d=sim.state()
        if control and n==9:d['form']+=1e-6
        out.append({"n":n,"form":d["form"],"flow":(0.0 if n>=37 and n<48 else d["flow"]),"pull":d["pull"],"brush":d["brush"],"mouse_on":d["mouse_on"],"time":d["time"],"pos":[p.copy() for p in d["pos"]],"vel":[v.copy() for v in d["vel"]]})
    print('\n'.join(json.dumps(x,separators=(',',':'),allow_nan=True) for x in out))


def bench(n):
    sim=Sim(count=128); view=View(120,40); t=time.perf_counter()
    for _ in range(n):sim.step(1/30)
    elapsed=time.perf_counter()-t
    t2=time.perf_counter()
    for _ in range(n):render_rgb(sim,view)
    render_elapsed=time.perf_counter()-t2
    print(f'frame rate: {n/elapsed:.1f} simulation fps, {n/render_elapsed:.1f} render fps (128 particles)')


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--at',type=float); ap.add_argument('--seed',type=int,default=SEED)
    ap.add_argument('--selftest',action='store_true'); ap.add_argument('--selftest-control',action='store_true')
    ap.add_argument('--dump-frames',type=int); ap.add_argument('--dump-control',action='store_true'); ap.add_argument('--dump-targets',action='store_true')
    ap.add_argument('--bench',type=int); ap.add_argument('--size',type=int,choices=PARTICLE_SIZES,default=DEFAULT_SIZE)
    ap.add_argument('--word',default=DEFAULT_WORD); ap.add_argument('--flow',type=float,default=DEFAULT_FLOW)
    ap.add_argument('--pull',type=float,default=DEFAULT_PULL); ap.add_argument('--brush',type=float,default=DEFAULT_BRUSH)
    ap.add_argument('--point-size',type=float,default=DEFAULT_POINT_SIZE); ap.add_argument('--count',type=int,default=128,help=argparse.SUPPRESS)
    a=ap.parse_args()
    if a.selftest:return selftest()
    if a.selftest_control:return selftest(True) or 1
    if a.dump_targets:dump_targets(a.seed);return 0
    if a.dump_frames is not None:dump_frames(a.dump_frames,a.dump_control);return 0
    if a.bench is not None:bench(a.bench);return 0
    sim=Sim(a.seed,a.size,a.count,a.word[:WORD_MAX]);sim.flow=a.flow;sim.pull=a.pull;sim.brush=a.brush;sim.point_size=a.point_size
    if a.at is not None:
        w=int(os.environ.get('COLUMNS','80')); h=int(os.environ.get('LINES','24')); view=View(w,h)
        if w<MIN_W or h<MIN_H: print('Make the terminal at least 40x16.');return 0
        frames=max(0,math.ceil(a.at*60))
        for _ in range(frames):sim.step(1/60)
        print(plain_frame(sim,view));return 0
    run_live(sim);return 0

if __name__=='__main__':
    try: raise SystemExit(main())
    except KeyboardInterrupt: raise SystemExit(0)
