"""Ten-band equalizer for the finished sound. The preview and the export both use apply().

Settings: dict(on, gains), one whole number from -12 to +12 dB per frequency in BANDS.
Without changes the sound is returned as it is.
"""
import numpy as np
import tune
from music import RATE

BANDS=(31,62,125,250,500,1000,2000,4000,8000,16000)
MOST=12        # dB up or down
TOP=.98        # loudest peak after the equalizer
WIDTH=1.41     # one octave per band
PRESETS={'평평하게':(0,)*10,
         '저음 강조':(6,6,5,2,0,0,0,0,0,0),
         '보컬 또렷하게':(-3,-3,-2,-1,1,3,4,3,1,0),
         '스마트폰용':(-8,-6,-1,3,2,1,2,3,2,0),   # small speakers cannot play deep bass, so its upper part is raised instead
         '고음 선명하게':(0,0,0,0,0,0,1,3,5,5),
         '신나게':(5,4,2,0,-2,-2,0,2,4,4),
         '엔진음 묵직하게':(1,4,5,4,2,0,-1,0,0,0)}

def clean(d):
    """Safe copy of saved settings. Older projects have none, which means no change."""
    d=d if isinstance(d,dict) else {};g=d.get('gains')
    good=isinstance(g,(list,tuple)) and len(g)==len(BANDS) and all(type(v)==int and abs(v)<=MOST for v in g)
    return dict(on=d.get('on') is not False,gains=list(g) if good else [0]*len(BANDS))

def active(eq):return bool(eq and eq['on'] and any(eq['gains']))
def label(eq):return '이퀄라이저  ON' if active(eq) else '이퀄라이저  OFF'
def named(gains):return next((k for k,v in PRESETS.items() if list(v)==list(gains)),None)

def response(gains,freqs):
    """Complex response of ten peak filters in a row at these frequencies."""
    z=np.exp(-2j*np.pi*np.asarray(freqs)/RATE);out=np.ones(len(z),complex)
    for f,g in zip(BANDS,gains):
        a=10**(g/40);w=2*np.pi*f/RATE;k=np.sin(w)/(2*WIDTH);c=-2*np.cos(w)
        out*=(1+k*a+c*z+(1-k*a)*z*z)/(1+k/a+c*z+(1-k/a)*z*z)
    return out

def solve(gains):
    """Filter gains that give exactly the chosen dB at every band. Neighbouring filters overlap, so the plain values would add up."""
    want=np.array(gains,float);level=lambda g:20*np.log10(np.abs(response(g,BANDS)))
    share=np.array([level(row) for row in np.eye(len(BANDS))]).T;g=np.zeros(len(BANDS))
    for _ in range(12):g=g+np.linalg.solve(share,want-level(g))
    return g

def apply(x,eq):
    """Sound (samples x 2) through the equalizer, without peaks that would break up."""
    if not active(eq) or not len(x):return x
    part=1<<15;h=np.fft.irfft(response(solve(eq['gains']),np.fft.rfftfreq(part,1/RATE)),part)
    size=-(-(len(x)+part)//(1<<14))*(1<<14);h=np.fft.rfft(h,size);y=np.empty((len(x),x.shape[1]),np.float32)
    for c in range(x.shape[1]):y[:,c]=np.fft.irfft(np.fft.rfft(x[:,c],size)*h,size)[:len(x)]
    # Turn the whole sound down first, so that the peaks need at most 3 dB of limiting.
    peak=float(np.abs(y).max())
    if peak<=TOP:return y
    y*=min(1,TOP*1.41/peak);return tune.limit(y,TOP) if np.abs(y).max()>TOP else y
