#!/usr/bin/env python3
import os, sys, subprocess, concurrent.futures, time
ROOT='/var/www/neuralbox-catalog/media'
MAN='/var/www/neuralbox-catalog/media_manifest.txt'
items=[]
for line in open(MAN, encoding='utf-8'):
    if '\t' not in line: continue
    u,p=line.rstrip('\n').split('\t',1)
    items.append((u,p))
os.makedirs(ROOT,exist_ok=True)
done=[0]
def dl(item):
    u,rel=item
    dst=os.path.join(ROOT,rel)
    if os.path.exists(dst) and os.path.getsize(dst)>0:
        return ('skip',rel,0)
    os.makedirs(os.path.dirname(dst),exist_ok=True)
    for attempt in range(4):
        r=subprocess.run(['curl','-fLsS','--retry','2','--max-time','90','-o',dst+'.part',u],
                         stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
        if r.returncode==0 and os.path.getsize(dst+'.part')>0:
            os.replace(dst+'.part',dst)
            done[0]+=1
            if done[0]%200==0: print('downloaded',done[0],flush=True)
            return ('ok',rel,os.path.getsize(dst))
        time.sleep(1+attempt)
    return ('fail',rel,r.stderr.decode('utf-8','replace')[:200])
with concurrent.futures.ThreadPoolExecutor(max_workers=14) as ex:
    res=list(ex.map(dl,items))
fails=[x for x in res if x[0]=='fail']
print('RESULT total',len(items),'downloaded',done[0],'failed',len(fails),flush=True)
for f in fails[:40]: print('FAIL',f)
if fails:
    open('/var/www/neuralbox-catalog/media_failed.txt','w').write('\n'.join(f[1] for f in fails))
