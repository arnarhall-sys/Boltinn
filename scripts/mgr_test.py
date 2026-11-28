import json,urllib.request,urllib.parse
UA={'User-Agent':'Boltinn/1.0 (github.com/arnarhall-sys/Boltinn)'}
def g(u):
    return json.load(urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=30))
def mgr(name,langs):
    for lang in langs:
        try:
            s=g(f"https://{lang}.wikipedia.org/w/api.php?action=query&list=search&srsearch={urllib.parse.quote(name+(' knattspyrnufélag' if lang=='is' else ' football club'))}&srlimit=1&format=json&origin=*")
            hits=s['query']['search']
            if not hits: continue
            t=hits[0]['title']
            pp=g(f"https://{lang}.wikipedia.org/w/api.php?action=query&prop=pageprops&ppprop=wikibase_item&titles={urllib.parse.quote(t)}&format=json&origin=*")
            qid=list(pp['query']['pages'].values())[0].get('pageprops',{}).get('wikibase_item')
            e=g(f"https://www.wikidata.org/w/api.php?action=wbgetentities&ids={qid}&props=claims&format=json&origin=*")
            cl=[c for c in e['entities'][qid]['claims'].get('P286',[]) if c['rank']!='deprecated' and 'P582' not in c.get('qualifiers',{})]
            if not cl: print('  ',lang,t,qid,'no current P286'); continue
            st=lambda c:(c.get('qualifiers',{}).get('P580',[{}])[0].get('datavalue',{}).get('value',{}).get('time',''))
            cl.sort(key=lambda c:((c['rank']=='preferred'),st(c)),reverse=True)
            cid=cl[0]['mainsnak']['datavalue']['value']['id']
            l=g(f"https://www.wikidata.org/w/api.php?action=wbgetentities&ids={cid}&props=labels&languages=is|en&format=json&origin=*")
            lab=l['entities'][cid]['labels']
            return f"{lang} {t} -> {(lab.get('is') or lab.get('en'))['value']} since {st(cl[0])[:8]}"
        except Exception as ex: print('  err',lang,ex)
    return None
for n,langs in [('Liverpool',['en']),('Blackburn Rovers',['en']),('Inter Milan',['en']),('Real Madrid',['en']),('Bayern Munich',['en']),('Paris Saint-Germain',['en']),('Arsenal',['en']),('Chelsea',['en']),('KR',['is','en']),('Valur',['is','en']),('Breiðablik',['is','en']),('Víkingur Reykjavík',['is','en'])]:
    print(n,'=>',mgr(n,langs))
