"""CPU reference implementation; RGB float32 in [0,1]."""
from dataclasses import dataclass
import numpy as np
import cv2

@dataclass(frozen=True)
class Settings:
    texture: float = 65
    radius: float = 4
    dewax: float = 25
    grain: float = 20
    preserve: float = 85
    highlights: float = 0
    fine: float = 0
    contrast: float = 0
    sheen: float = 0
    organic: float = 0
    skin_grain: float = 0
    adaptive: float = 0
    grain_size: float = 1
    roughness: float = 50
    texture_scale: float = 1
    variation: float = 50
    micro_detail: float = 0
    mid_detail: float = 0
    even_tone: float = 0
    adaptive_pores: float = 0
    gloss: float = 0
    rolloff: float = 0
    fill: float = 0
    glints: float = 85
    chroma: float = 50
    warmth: float = 50
    tint: float = 50
    softness: float = 0
    shoulder: float = 0
    film_grain: float = 0

PRESETS = {
    'Portrait Lens': Settings(0,4,0,0,100,softness=35),
    'Film Shoulder': Settings(0,4,0,0,100,shoulder=55),
    'Analog Portrait': Settings(0,4,0,0,100,softness=22,shoulder=38,film_grain=24),
    'Soft Chroma': Settings(0,4,0,0,100,chroma=34),
    'Warm Skin': Settings(0,4,0,0,100,warmth=68,tint=53),
    'Cool Skin': Settings(0,4,0,0,100,warmth=35),
    'Neutral': Settings(0,4,0,0,100),
    'V2 Ultra inspired': Settings(60,5.71,48,30,30,48),
    'Fine Texture': Settings(70,2.5,25,20,85,22),
    'Clear': Settings(60,5.71,12,15,95,12),
    'Realism Master': Settings(75,3.5,25,22,85,30),
    'Extreme': Settings(95,4,40,30,75,60),
    'Organic Natural': Settings(20,4,0,0,85,8,55,35,45),
    'Organic Ultra': Settings(35,4,8,0,80,18,80,55,75),
    'Matte Skin': Settings(15,4,0,0,85,10,35,20,90),
}

# Approximate translations, not calibrated Affinity equivalents. Grain mapping is provisional.
AFFINITY_ROWS = {
    'Original Anti-Plastic': (20.31,5.71,20,3.04),
    'V2 Soft': (20.31,5.71,20,3.04), 'V2 Medium': (30,5.71,36,4.3),
    'V2 Strong': (40,5.71,49,5.5), 'V2 Ultra': (48,5.71,60,7.5),
    'V3 Ultra Natural': (25,5.71,60,7.5), 'V3 Ultra Clean': (25,5.71,60,4.5),
    'V3 Organic Texture': (25,4,75,7.5), 'V3 Fine Texture': (25,2.5,70,5.5),
    'V3 Deep De-Plastic': (35,4.5,85,7.5), 'V3 Extreme Recovery': (40,4,95,9),
    'V3 Realism Master': (25,3.5,75,6),
    'V4 Clear': (12,5.71,60,0), 'V4 Ultra': (25,5.71,75,0),
    'V4 Micro': (0,2.5,75,0), 'V4 Dewax': (35,5.71,0,0),
    'V4 Grain': (0,5.71,0,4.5), 'V4 Analog': (0,5.71,0,7.5), 'V4 Batch': (15,4,65,5.5),
}
for name,(h,r,t,g) in AFFINITY_ROWS.items():
    PRESETS['Affinity '+name] = Settings(t,r,0,g*4,100,h)
PRESETS['Organic Pore Study'] = Settings(25,4,0,0,85,12,35,20,40,55)
PRESETS['Photographic Finish'] = Settings(0,4,0,18,100,adaptive=75,grain_size=1.5)

PRESETS['Frequency Natural'] = Settings(0,4,0,0,100,micro_detail=28,mid_detail=18,even_tone=14)
PRESETS['Frequency Soft Light'] = Settings(0,4,0,0,100,micro_detail=16,mid_detail=8,even_tone=42)
PRESETS['Adaptive Skin Detail'] = Settings(0,4,0,0,100,micro_detail=24,mid_detail=14,even_tone=20,adaptive_pores=32)


PRESETS['Natural Light'] = Settings(0,4,0,0,100,gloss=38,rolloff=22,fill=16)
PRESETS['Soft Highlights'] = Settings(0,4,0,0,100,gloss=58,rolloff=46,glints=95)
PRESETS['Backlit Portrait'] = Settings(0,4,0,0,100,gloss=18,rolloff=15,fill=50)


def light_gain(fields, s):
    """Fractional RGB gain shared by NumPy and Torch. Fields are bounded."""
    gloss, shoulder, fill, glints = fields
    reduction = gloss*(s.gloss*.01) + shoulder*(s.rolloff*.01)
    return fill*(s.fill*.01) - reduction*(1-glints*(s.glints*.01))


def grain_mix(s):
    """Fade from the original noise at default settings, without changing skin grain."""
    return min(1., abs(s.roughness-50)/25 + abs(s.grain_size-1)*2 + s.adaptive/50)


def luma(x):
    return x[...,0]*.2126 + x[...,1]*.7152 + x[...,2]*.0722

def chromatics(x, s, mask, xp=np):
    """Adjust display RGB chroma at fixed Rec.709 luma on NumPy or Torch."""
    if s.chroma == s.warmth == s.tint == 50:
        return x
    y = luma(x)[..., None]
    delta = (x-y)*((s.chroma-50)*.012)
    if s.warmth != 50 or s.tint != 50:
        warm = (s.warmth-50)*.0012
        pink = (s.tint-50)*.0008
        red, blue = warm+pink, pink-warm
        green = -(.2126*red+.0722*blue)/.7152
        axis = (red, green, blue)
        vector = np.asarray(axis, dtype=x.dtype) if xp is np else x.new_tensor(axis)
        delta = delta + (4*y*(1-y))*vector
    # Shorten the entire correction at the first channel boundary.
    room = xp.where(delta > 0, 1-x, x)
    room = xp.where(delta == 0, 1.0, room)
    limit = xp.amin(room / xp.clip(abs(delta), 1e-12, 1), axis=-1)
    scale = xp.clip(limit, 0, 1)
    if mask is not None:
        scale = scale*xp.clip(mask, 0, 1)
    return xp.clip(x + delta*scale[..., None], 0, 1)


def blur(x,sigma):
    return cv2.GaussianBlur(x,(0,0),max(.15,float(sigma)),borderType=cv2.BORDER_REFLECT101)

def film_response(x, s, mask, noise, xp=np):
    """Continuous shoulder above 65% luma, then midtone-weighted grain."""
    if not (s.shoulder or s.film_grain):
        return x
    y = luma(x)
    weight = 1.0 if mask is None else xp.clip(mask, 0, 1)
    if s.shoulder:
        excess = xp.clip(y-.65, 0, 1)
        compressed = excess/(1 + .02*s.shoulder*excess)
        gain = 1 - weight*(excess-compressed)/xp.clip(y, .65, 1)
        x = x*gain[..., None]
        y = y*gain
    if s.film_grain:
        amplitude = weight*(.00032*s.film_grain)*4*y*(1-y)
        x = xp.clip(x + (noise*amplitude)[..., None], 0, 1)
    return x


class Engine:
    def __init__(self, rgb, seed=42, scale=1.):
        self.rgb=np.ascontiguousarray(rgb,dtype=np.float32)
        if self.rgb.ndim!=3 or self.rgb.shape[2]!=3: raise ValueError('Expected RGB image')
        self.y=luma(self.rgb); self.scale=scale; self.details={}; self.bands=None
        self.seed = seed
        self._frequency = None
        self._lighting = None
        self._noise = None
        self._pores = self._grain = None
        self._pore_key = self._grain_key = None

    @property
    def noise(self):
        if self._noise is None:
            noise = np.random.default_rng(self.seed).standard_normal(self.y.shape,dtype=np.float32)
            self._noise = np.clip(noise,-3,3,out=noise)
        return self._noise

    def advanced_bands(self):
        """Fixed original-pixel scales, computed only on first advanced render."""
        if self.bands is None:
            y=self.y
            b1=blur(y,.9*self.scale)
            b2=blur(y,3.2*self.scale)
            b3=blur(y,12*self.scale)
            fine=y-b1
            medium=b1-b2
            # Suppress sharpening around strong edges rather than amplifying halos.
            edge=np.abs(y-b2)
            guard=1/(1+(edge/.055)**2)
            # Positive local luminance deviations (not a physical specular separation).
            peak=np.maximum(b2-b3-.008,0)
            weight=np.clip((y-.12)/.40,0,1)
            sheen=np.minimum(peak*1.6,.18)*weight*guard
            self.bands=(fine*guard,medium*guard,sheen)
        return self.bands

    def light_fields(self):
        """Estimate broad bright patches separately from sharp glints and edges."""
        if self._lighting is None:
            y = self.y
            local = blur(y,2.4*self.scale)
            surround = blur(y,18*self.scale)
            excess = np.maximum(local-surround-.008,0)
            # Suppress halos along abrupt changes of surface or background.
            edge = cv2.magnitude(cv2.Sobel(local,cv2.CV_32F,1,0,scale=.125),
                                 cv2.Sobel(local,cv2.CV_32F,0,1,scale=.125))
            guard = 1/(1+(cv2.dilate(edge,np.ones((7,7),np.uint8))/.045)**4)
            # Brighter, less saturated patches receive more attenuation.
            chroma = self.rgb.max(axis=2)-self.rgb.min(axis=2)
            gloss = (.48*excess/(.12+local))*guard/(1+(chroma/.45)**2)
            gloss *= np.clip((local-.10)/.32,0,1)
            shoulder = .16*np.clip((y-.55)/.45,0,1)**2
            fill = .24*np.clip((.55-surround)/.45,0,1)**2
            fill *= np.clip(1-2*np.maximum(y-local,0),0,1)
            fill = np.minimum(fill,1-self.rgb.max(axis=2))
            glints = np.clip((y-local-.025)/.12,0,1)
            self._lighting = (np.minimum(gloss,.18),shoulder,fill,glints)
        return self._lighting

    def frequency_bands(self):
        """Guard luminance bands at high-contrast boundaries and busy texture."""
        if self._frequency is None:
            y = self.y
            fine = blur(y,1.15*self.scale)
            middle = blur(y,4.5*self.scale)
            base = blur(y,16*self.scale)
            high = y-fine
            detail = fine-middle
            tone = middle-base
            activity = blur(np.abs(high),2*self.scale)
            edge = cv2.magnitude(cv2.Sobel(fine,cv2.CV_32F,1,0,scale=.125),
                                 cv2.Sobel(fine,cv2.CV_32F,0,1,scale=.125))
            edge = cv2.dilate(edge,np.ones((5,5),np.uint8))
            guard = 1/(1+(edge/.035)**2+(activity/.04)**2)
            # Suppress broad changes across strong luminance transitions.
            wide = guard/(1+(tone/.055)**2+(blur(edge,5*self.scale)/.018)**2)
            self._frequency = (high*guard,detail*guard,-tone*wide,
                               guard/(1+(activity/.012)**2))
        return self._frequency

    def pores(self,s):
        key = (round(s.texture_scale,2),round(s.variation,2))
        if key != self._pore_key:
            rng=np.random.default_rng(self.seed+1701)
            n=rng.standard_normal(self.y.shape,dtype=np.float32)
            k=max(.3,key[0]*self.scale)
            # Irregular dark micro-pits with subtle bright rims; spatially varying amplitude.
            a=blur(n,.65*k); pits=np.maximum(a-.15,0)**2
            pores=blur(pits,1.3*k)-pits
            envelope=blur(rng.standard_normal(self.y.shape,dtype=np.float32),max(2,12*k))
            envelope=np.clip(1+envelope*8*key[1]/100,.25,1.75)
            pores=np.clip(pores*3,-1,1)*envelope
            tone=np.clip(4*self.y*(1-self.y),0,1)
            guard=1/(1+(np.abs(self.y-blur(self.y,2*k))/.07)**2)
            self._pores = (pores*tone*guard).astype(np.float32,copy=False)
            self._pore_key = key
        return self._pores

    def shaped_grain(self,s):
        key = (round(s.grain_size,2),round(s.roughness,2))
        if key != self._grain_key:
            g=blur(self.noise,max(.15,(key[0]-1)*.65*self.scale))
            g=g/max(float(g.std()),.01)
            g=(1-key[1]/100)*g+key[1]/100*np.sign(g)*np.abs(g)**1.35
            self._grain = np.clip(g,-3,3,out=g)
            self._grain_key = key
        return self._grain

    def lens_delta(self, mask):
        """Normalize the lens kernel over selected pixels to avoid color bleed."""
        sigma = 1.25*self.scale
        if mask is None:
            return blur(self.rgb, sigma)-self.rgb
        m = np.clip(np.asarray(mask, dtype=np.float32), 0, 1)
        support = blur(m, sigma)
        soft = blur(self.rgb*m[..., None], sigma)
        soft /= np.maximum(support, 1e-8)[..., None]
        return (soft-self.rgb)*m[..., None]

    def render(self,s:Settings,mask=None):
        x=self.rgb; y=self.y
        if s.softness:
            x = x + (.006*s.softness)*self.lens_delta(mask)
        r=round(max(.25,s.radius*self.scale),2)
        if s.texture:
            if r not in self.details:
                if len(self.details)>=5: self.details.clear()
                self.details[r]=y-blur(y,r)
            d=self.details[r]
            # Limit sharpening of strong edges; no invented pores.
            detail=d*(1.15*s.texture/100)/(1+np.abs(d)*12)
        else: detail=0.
        t=np.clip((y-.35)/.65,0,1)
        reduction=.20*(s.dewax/100)*t*t
        # Preserve brightest whites and reduce global luminance loss.
        reduction*=1-(s.preserve/100)*np.clip((y-.55)/.45,0,1)
        # Separate highlight compression; independent of De-wax protection.
        # Smooth tonal weighting starts in upper midtones, including darker skin.
        h=np.clip((y-.18)/.72,0,1)
        h=h*h*(3-2*h)
        highlight=.32*(s.highlights/100)*h*y
        delta=detail-reduction-highlight
        if s.fine or s.contrast or s.sheen:
            fine,medium,sheen=self.advanced_bands()
            delta=delta+fine*(1.8*s.fine/100)+medium*(1.1*s.contrast/100)-sheen*(s.sheen/100)
        if s.micro_detail or s.mid_detail or s.even_tone or s.adaptive_pores:
            high,mid,tone,quiet = self.frequency_bands()
            delta = delta + high*(s.micro_detail*.010) + mid*(s.mid_detail*.006) + tone*(s.even_tone*.006)
            if s.adaptive_pores:
                delta = delta + self.pores(s)*quiet*(s.adaptive_pores*.00055)
        if s.organic:
            delta = delta + self.pores(s)*(.055*s.organic/100)
        if s.skin_grain:
            delta = delta + self.shaped_grain(s)*(.035*s.skin_grain/100)*np.sqrt(np.clip(4*y*(1-y),0,1))
        if s.gloss or s.rolloff or s.fill:
            gain = light_gain(self.light_fields(),s)
            if mask is not None:
                gain = gain*np.clip(mask,0,1)
            x = x*(1+gain[...,None])
        if mask is not None: delta=delta*np.clip(mask,0,1)
        out=np.clip(x+delta[...,None] if np.ndim(delta) else x+delta,0,1)
        out = chromatics(out, s, mask)
        out = film_response(out, s, mask, self.noise if s.film_grain else None)
        if s.grain:
            # Stable, tone-dependent monochrome noise, applied globally.
            yy=luma(out); weight=.35+.65*np.sqrt(np.maximum(0,4*yy*(1-yy)))
            noise=self.noise
            if s.adaptive or s.grain_size!=1 or s.roughness!=50:
                shaped = self.shaped_grain(s)
                mix = grain_mix(s)
                noise = shaped if mix == 1 else self.noise + mix*(shaped-self.noise)
                a=s.adaptive/100
                weight=weight*(1-a)+a*(.15+.85*np.sqrt(np.clip(4*yy*(1-yy),0,1)))*(1-.45*yy)
            out=np.clip(out+(noise*weight*(s.grain/100)*.065)[...,None],0,1)
        return out.astype(np.float32,copy=False)
