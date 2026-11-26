import base64,json,os,shutil,datetime,subprocess
BASE='/root/apimedia-deploy'
P=json.load(open(BASE+'/payload.json',encoding='utf-8'))
stamp=datetime.datetime.now().strftime('%Y%m%d%H%M%S')
backup='/var/backups/apimedia-live/lang-likes-repeat-'+stamp
os.makedirs(backup,exist_ok=True)
roots=['/var/www/apimedia-live','/var/www/neuralbox-catalog']
for root in roots:
    sub=os.path.join(backup,os.path.basename(root));os.makedirs(sub,exist_ok=True)
    for f in ['index.html','app.js','styles.css']:
        shutil.copy2(os.path.join(root,f),os.path.join(sub,f))
    print('BACKED',sub)
for root in roots:
    open(root+'/index.html','w',encoding='utf-8').write(P['index.html'])
    open(root+'/app.js','w',encoding='utf-8').write(P['app.js'])
    c=open(root+'/styles.css',errors='ignore').read()
    if '/* language dropdown, likes and repeat */' not in c:
        c+=P['styles.css.append']
    open(root+'/styles.css','w',encoding='utf-8').write(c)
    os.makedirs(root+'/register',exist_ok=True)
    open(root+'/register/index.html','w',encoding='utf-8').write(P['register.html'])
    print('WROTE',root)
lp='/var/lib/apimedia-admin/likes.json'
try:
    d=json.load(open(lp))
    if isinstance(d,dict):
        for k,v in list(d.items()):
            voters=(v or {}).get('voters') or []
            voters=[x for x in voters if x!='test1']
            if voters: d[k]={'voters':voters}
            else: d.pop(k,None)
        json.dump(d,open(lp,'w'),ensure_ascii=False)
        print('LIKES_CLEANED',d)
except Exception as e:
    print('LIKES_CLEAN_SKIP',e)
rp='/var/lib/apimedia-admin/registrations.jsonl'
try:
    rows=[json.loads(l) for l in open(rp,encoding='utf-8') if l.strip()]
    kept=[r for r in rows if r.get('email')!='test@example.com']
    with open(rp,'w',encoding='utf-8') as f:
        for r in kept: f.write(json.dumps(r,ensure_ascii=False)+'\n')
    print('REG_CLEANED',len(rows),'->',len(kept))
except Exception as e:
    print('REG_CLEAN_SKIP',e)
for root in roots:
    app=open(root+'/app.js',errors='ignore').read()
    idx=open(root+'/index.html',errors='ignore').read()
    css=open(root+'/styles.css',errors='ignore').read()
    rc=subprocess.run(['node','--check',root+'/app.js'],capture_output=True,text=True).returncode
    print('CHECK',root,'NODE',rc,'TOPIC_EN_LEFT',('TOPIC_EN' in app),'LANG_DROPDOWN',('data-lang-toggle' in idx),'LIKE_BTN',('data-like-btn' in app),'REPEAT',('repeat-btn' in app),'CSS_LANG',('.lang-select' in css),'REG',os.path.exists(root+'/register/index.html'))
