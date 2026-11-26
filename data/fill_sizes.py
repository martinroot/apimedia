import os, subprocess, json

DB = 'neuralbox_catalog'
BASE = '/var/www/neuralbox-catalog/media'

rows = subprocess.check_output([
    'mysql', '--default-character-set=utf8mb4', '-uroot', '-N', '-B', '-e',
    'SELECT id,local_path FROM ' + DB + '.media_files'
], text=True).splitlines()

def q(v):
    return "'" + str(v).replace('\\', '\\\\').replace("'", "''") + "'"

updates = []
missing = []
total = 0
for line in rows:
    if '\t' not in line:
        continue
    rid, rel = line.split('\t', 1)
    fp = os.path.join(BASE, rel)
    if not os.path.exists(fp):
        missing.append(rel)
        continue
    sz = os.path.getsize(fp)
    total += sz
    updates.append('UPDATE media_files SET file_size=' + str(sz) + ' WHERE id=' + rid + ';')

sql_path = '/var/www/neuralbox-catalog/sizes.sql'
with open(sql_path, 'w', encoding='utf-8') as f:
    f.write('USE ' + DB + ';\n' + '\n'.join(updates) + '\n')
subprocess.check_call(['mysql', '--default-character-set=utf8mb4', '-uroot'], stdin=open(sql_path, encoding='utf-8'))
print('updated', len(updates), 'missing', len(missing), 'total_bytes', total)
if missing:
    print('missing_sample', missing[:10])
