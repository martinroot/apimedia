import os,shutil,datetime,subprocess
BASE='/root/apimedia-pricing-deploy'
stamp=datetime.datetime.now().strftime('%Y%m%d%H%M%S')
backup='/var/backups/apimedia-live/vm-goals2-'+stamp
os.makedirs(backup,exist_ok=True)
roots=['/var/www/apimedia-live','/var/www/neuralbox-catalog']
for root in roots:
    sub=os.path.join(backup,os.path.basename(root));os.makedirs(sub,exist_ok=True)
    for f in ['index.html','app.js','styles.css','register/index.html']:
        src=os.path.join(root,f)
        if os.path.exists(src):
            dst=os.path.join(sub,f)
            os.makedirs(os.path.dirname(dst),exist_ok=True)
            shutil.copy2(src,dst)
    print('BACKED',sub)
for root in roots:
    for f in ['index.html','app.js','styles.css']:
        shutil.copy2(os.path.join(BASE,f),os.path.join(root,f))
    os.makedirs(root+'/register',exist_ok=True)
    shutil.copy2(os.path.join(BASE,'register.html'),root+'/register/index.html')
    rc=subprocess.run(['node','--check',root+'/app.js'],capture_output=True,text=True).returncode
    app=open(root+'/app.js',errors='ignore').read()
    idx=open(root+'/index.html',errors='ignore').read()
    css=open(root+'/styles.css',errors='ignore').read()
    print('DEPLOYED',root,'NODE',rc,'PRICE_TABLE',('price-table' in app),'PORTFOLIO_TITLE',('Portfolio — API MEDIA' in app),'HEADER_WORD',('header-title' in idx),'CSS_TABLE',('/* video price table */' in css))
