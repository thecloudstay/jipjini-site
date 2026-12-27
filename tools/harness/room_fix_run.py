# 바꾼 결과를 작업 공간에만 만든다: run_fix.py 조각 전체 도구폴더 snap.pkl 글자.json 나올폴더 [목록.json]
import sys,json,pickle,os,time
i,n=int(sys.argv[1]),int(sys.argv[2]);sys.path.insert(0,sys.argv[3])
import numpy as np,cv2;cv2.setNumThreads(1)
try:
    import ctypes;ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(),0x4000)
except Exception: pass
import room_fix as r
S=pickle.load(open(sys.argv[4],'rb'));T=json.load(open(sys.argv[5],encoding='utf-8'));L=json.load(open(sys.argv[7],encoding='utf-8')) if len(sys.argv)>7 else sorted(S)
o={};t0=time.time()
for j,k in enumerate(L[i::n]):
    v=S[k]
    try:
        im=cv2.imdecode(np.fromfile(v['img'],np.uint8),1);K=[];w=T.get(k);w=w if isinstance(w,list) else None
        d,log=r.fix(im,v['plan'],w,K);s,at=K if K else (None,None)
        o[k]={'plan':d,'log':log,'a':v['area'],'전':r.measure(im,v['plan'],s,at),'후':r.measure(im,d,s,at),'글자':w is not None}
    except Exception as e:
        import traceback;o[k]={'오류':traceback.format_exc()[-600:]}
    if j%100==0: print(j,round(time.time()-t0),flush=True)
pickle.dump(o,open(os.path.join(sys.argv[6],'fix_%d.pkl'%i),'wb'));print('끝',len(o),round(time.time()-t0))
