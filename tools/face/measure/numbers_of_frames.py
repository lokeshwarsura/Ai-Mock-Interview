"""Both face models' inner numbers for each video frame, for a given crop margin. fx.py <margin> <out>"""
import sys,glob,os,numpy as np,cv2,onnx,onnxruntime as ort
from multiprocessing import Pool
W='../work/frontend/public/models/'; MEAN=np.array([.485,.456,.406],np.float32)[:,None,None]; SC=np.array([.229,.224,.225],np.float32)[:,None,None]
def init(m):
    global S,M; M=float(m); o=ort.SessionOptions(); o.intra_op_num_threads=1; S=[]
    for n in('face','face2'):
        g=onnx.load(W+n+'.onnx'); f=[x for x in g.graph.node if x.op_type=='MatMul' and 'last_w' in x.input][0].input[0]; g.graph.output.append(onnx.helper.make_tensor_value_info(f,onnx.TensorProto.FLOAT,None)); S.append((ort.InferenceSession(g.SerializeToString(),o),f))
def one(p):
    b=open(p,'rb').read(); n=54*4+128*128*3; R=[]
    for k in range(len(b)//n):
        c=b[k*n:(k+1)*n]; bl=np.frombuffer(c[:216],np.float32); im=np.frombuffer(c[216:],np.uint8).reshape(128,128,3).astype(np.float32)
        s=int(round(128*M/1.6)); o=(128-s)//2; g=(im@np.array([.299,.587,.114],np.float32))[o:o+s,o:o+s]; g=cv2.resize(g,(48,48),interpolation=cv2.INTER_AREA)
        a=cv2.resize(g,(64,64),interpolation=cv2.INTER_LINEAR); w=cv2.resize(g,(224,224),interpolation=cv2.INTER_LINEAR)
        r=[ss.run(None,{ss.get_inputs()[0].name:x.astype(np.float32)}) for (ss,f),x in zip(S,(a[None,None],((w/255)[None]-MEAN)/SC)) for x in [x if x.ndim==4 else x[None]]]
        R.append((r[0][0][0],r[1][0][0],r[0][1][0],r[1][1][0],bl))
    return os.path.basename(p)[:-4],[np.stack(v) for v in zip(*R)] if R else None
if __name__=='__main__':
    ps=sorted(glob.glob('crops/*.bin'))
    with Pool(4,init,(sys.argv[1],)) as q: r=[x for x in q.imap(one,ps,chunksize=16) if x[1] and len(x[1][0])==5]
    np.savez(sys.argv[2],N=np.array([x[0] for x in r]),**{k:np.stack([x[1][i] for x in r]).astype(np.float32) for i,k in enumerate('zf zh F H B'.split())}); print(len(r))
