"""Puts out/*.json together in results.json."""
import json, glob, collections
r=[]
for f in sorted(glob.glob('out/*.json')): r += [{**x, 'check': f[4:-5].split('_')[0]+' · '+x['check']} for x in json.load(open(f))]
json.dump(r, open('results.json','w'), indent=1, ensure_ascii=False); print(dict(collections.Counter(x['status'] for x in r)), 'of', len(r))
for x in r:
    if x['status']!='pass': print(x['status'].upper(), x['check'], '| expected', x['expected'][:90], '| got', x['actual'][:170])
