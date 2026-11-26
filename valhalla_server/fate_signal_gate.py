"""Experimental externally fitted Fate candidate gate; no LLM or gold at inference."""
import math
import re
from difflib import SequenceMatcher
from valhalla_server.fate_approx import resolve_approx, similarity

FEATURES = ['fate_strength', 'fate_margin', 'question_similarity', 'entity_match',
            'attribute_match', 'competing_values', 'time_match']
_FIELDS = [
    (r'codename|alias|designation',r'codename|alias|designation'),
    (r'wingspan',r'wingspan'),
    (r'battery|power cells|supplier',r'battery|suppl|cells'),
    (r'flight|test site',r'flight|test site|located near'),
    (r'headquarters|headquartered',r'headquarter'),
    (r'owns|owned|organization',r'owned|organization|institute'),
    (r'budget',r'budget'),
    (r'engine',r'engine'),
    (r'beacon',r'beacon'),
]


def entities(text):
    return re.findall(r'\bProject\s+([A-Za-z]+)',text,re.I)


def field_match(question,text):
    needed=[b for a,b in _FIELDS if re.search(a,question,re.I)]
    return sum(bool(re.search(p,text,re.I)) for p in needed)/len(needed) if needed else 0.0


def features(row,corpus,question):
    cs=resolve_approx(row,corpus,question,top_k=10)['candidates']
    query_entities=entities(question)
    if not query_entities:
        query_entities=[t for t in re.findall(r'\b[A-Z][a-z]+\b',question)
                        if t not in {'What','Which','Where','Who','How','Return','In'}]
    dates=[max(re.findall(r'20\d{2}(?:-\d{2}-\d{2})?',c['text']),default='') for c in cs]
    query_years=re.findall(r'20\d{2}',question)
    current=bool(re.search(r'current|now|latest|as of',question,re.I))
    for c,date in zip(cs,dates):
        other=[x['fate_score'] for x in cs if x['source_index']!=c['source_index']]
        margin=(c['fate_score']-max(other))/max(abs(c['fate_score']),1e-8) if other else 1.0
        es=entities(c['text'])
        entity=max((SequenceMatcher(None,a.lower(),b.lower()).ratio() for a in query_entities for b in es),default=0)
        codes=set(re.findall(r'\b[A-Z]{2,8}-\d+\b',c['text']))
        clashes=0
        for x in cs:
            if x is c:continue
            same=bool(set(e.lower() for e in es)&set(e.lower() for e in entities(x['text'])))
            xc=set(re.findall(r'\b[A-Z]{2,8}-\d+\b',x['text']))
            clashes+=bool(same and codes and xc and not codes&xc)
        t=0.0
        if current and date:
            eligible=[d for d in dates if d and (not query_years or d[:4]<=max(query_years))]
            t=1.0 if eligible and date==max(eligible) else -1.0
        elif query_years:
            t=1.0 if date and date[:4] in query_years else (-1.0 if date else 0.0)
        c['signals']=[min(3.0,max(-3.0,c['fate_score']))/3,
                      max(-1.0,min(1.0,margin)),similarity(question,c['text']),
                      entity,field_match(question,c['text']),clashes/max(1,len(cs)-1),t]
    return cs


def resolve_fitted(row,corpus,question,model):
    chosen_features=model['feature_indices']
    if (len(model['weights'])!=len(chosen_features) or
            any(type(i) is not int or not 0<=i<len(FEATURES) for i in chosen_features)):
        raise ValueError('Invalid fitted coefficient dimensions')
    if not all(math.isfinite(v) for v in [model['bias'],*model['weights'],model['threshold']]):
        raise ValueError('Nonfinite fitted model')
    if not 0<=model['threshold']<=1:
        raise ValueError('Threshold must be between zero and one')
    candidates=features(row,corpus,question)
    for c in candidates:
        z=model['bias']+sum(w*c['signals'][i] for w,i in zip(model['weights'],chosen_features))
        if not math.isfinite(z):
            raise ValueError('Nonfinite fitted score')
        c['fitted_score']=1/(1+math.exp(-max(-50,min(50,z))))
    candidates.sort(key=lambda x:(-x['fitted_score'],-x['fate_score'],x['source_index']))
    accept=bool(candidates) and candidates[0]['fitted_score']>=model['threshold']
    return {'status':'answer' if accept else 'abstain',
            'answer':candidates[0]['text'] if accept else "I don't know.",
            'source_index':candidates[0]['source_index'] if accept else None,
            'candidates':candidates[:3],
            'original_engine_decision':(row.get('fog_decision') or {}).get('decision'),
            'score_is_calibrated_probability':False,'policy':'external_fitted_gate_v1'}
