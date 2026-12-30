import cv2,glob,os,sys,numpy as np
from concurrent.futures import ProcessPoolExecutor
def one(f):
    n=os.path.basename(f)[:-4]; o=f"strips/{n}.jpg"
    if os.path.exists(o): return 1
    c=cv2.VideoCapture(f); fr=[]
    while True:
        ok,x=c.read()
        if not ok: break
        fr.append(x)
    if len(fr)<12: return 0
    pick=[fr[int(len(fr)*q)] for q in(.25,.4,.55,.7,.85)]; cv2.imwrite(o,np.hstack(pick),[cv2.IMWRITE_JPEG_QUALITY,93]); return 1
if __name__=='__main__':
    fs=sorted(glob.glob('flv/*.flv'))
    with ProcessPoolExecutor(8) as p: r=list(p.map(one,fs,chunksize=16))
    print(len(r),sum(r))
