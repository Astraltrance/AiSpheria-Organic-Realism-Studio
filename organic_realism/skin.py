"""Experimental face-guided skin mask. No neural segmentation or model download."""
import cv2
import numpy as np


def detect_skin(rgb):
    """Return float32 mask at input resolution and number of accepted faces.

    Conservative frontal-face heuristic: geometry and adaptive cheek chroma.
    No detected face means an empty mask, never global treatment.
    """
    rgb = np.asarray(rgb, dtype=np.uint8)
    h, w = rgb.shape[:2]
    scale = min(1., 1000 / max(h, w))
    small = cv2.resize(rgb, (max(1, round(w*scale)), max(1, round(h*scale))), interpolation=cv2.INTER_AREA) if scale < 1 else rgb
    sh, sw = small.shape[:2]
    gray = cv2.cvtColor(small, cv2.COLOR_RGB2GRAY)
    if not hasattr(cv2, "CascadeClassifier"):
        raise RuntimeError("OpenCV 4.x required for auto mask. Run INSTALL.bat to repair dependencies.")
    detector = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
    if detector.empty():
        raise RuntimeError('OpenCV face detector unavailable')
    faces = detector.detectMultiScale(cv2.equalizeHist(gray), 1.1, 6, minSize=(35,35))
    result = np.zeros((sh,sw), np.float32)
    if len(faces):
        largest = max(int(fw)*int(fh) for _,_,fw,fh in faces)
        # Prefer the principal portrait; suppress small spurious detections.
        faces = [f for f in faces if int(f[2])*int(f[3]) >= .5*largest]
    chroma = cv2.cvtColor(small,cv2.COLOR_RGB2YCrCb).astype(np.float32)
    yy,xx=np.ogrid[:sh,:sw]
    for x,y,fw,fh in faces:
        u=(xx-x)/fw; v=(yy-y)/fh
        ellipse=((u-.5)/.43)**2+((v-.52)/.51)**2
        shape=np.clip((1-ellipse)/.24,0,1).astype(np.float32)
        cheek=(((u-.29)/.11)**2+((v-.63)/.10)**2<1)|(((u-.71)/.11)**2+((v-.63)/.10)**2<1)
        samples=chroma[cheek,1:]
        if len(samples)<8: continue
        center=np.median(samples,axis=0)
        dist=np.linalg.norm(chroma[:,:,1:]-center,axis=2)
        spread=float(np.median(np.linalg.norm(samples-center,axis=1)))
        color=np.clip(1-(dist-max(6,spread*1.5))/max(12,spread*2),0,1)
        # Conservative geometric protection of brows, eyes and mouth.
        protect=np.ones_like(result)
        for cx,cy,rx,ry in ((.30,.40,.18,.13),(.70,.40,.18,.13),(.50,.80,.24,.13)):
            q=((u-cx)/rx)**2+((v-cy)/ry)**2
            protect*=np.clip((q-.65)/.55,0,1)
        m=(shape*color*protect).astype(np.float32)
        m=cv2.GaussianBlur(m,(0,0),max(1,fw*.012))
        result=np.maximum(result,m)
    if (sh,sw)!=(h,w): result=cv2.resize(result,(w,h),interpolation=cv2.INTER_LINEAR)
    return np.clip(result,0,1),len(faces)
