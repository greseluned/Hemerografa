"""Exportación en CoNLL-U: una palabra por línea con lema, categoría, rasgos, sintaxis y entidad."""
import re

from .language import nlp


def _clean(text):
    return re.sub(r'\s+', ' ', str(text or '')).strip()


def _sentences(doc):
    """Oraciones del modelo, cortadas además en cada párrafo."""
    for sent in doc.sents:
        current = []
        for t in sent:
            if t.is_space:
                if '\n\n' in t.text and current:
                    yield current
                    current = []
            else:
                current.append(t)
        if current:
            yield current


def text_conllu(text, entities):
    """`entities` lleva ya las correcciones hechas en el catálogo."""
    doc = nlp()(text['body'])
    out = [f"# newdoc id = {text['id']}"]
    out += [f'# meta::{key} = {_clean(text[field])}' for key, field in (('titulo', 'title'), ('autoria', 'author'), ('periodico', 'newspaper'), ('ciudad', 'city'), ('fecha', 'date'), ('tipo', 'kind'), ('estado', 'status')) if text.get(field)]
    entities = sorted(entities, key=lambda e: e['start'])
    begun, k = set(), 0
    for n, tokens in enumerate(_sentences(doc), 1):
        number = {t.i: i for i, t in enumerate(tokens, 1)}
        heads = {}
        for t in tokens:
            head = t.head
            while head.is_space and head.head.i != head.i:
                head = head.head
            heads[t.i] = 0 if head.i == t.i or head.i not in number else number[head.i]
        # Un solo núcleo por oración, como pide el formato.
        roots = [t for t in tokens if heads[t.i] == 0]
        for extra in roots[1:]:
            heads[extra.i] = number[roots[0].i]
        if not roots:
            heads[tokens[0].i] = 0
        out += [f"# sent_id = {text['id'][:8]}-{n}", '# text = ' + _clean(text['body'][tokens[0].idx:tokens[-1].idx + len(tokens[-1])])]
        for i, t in enumerate(tokens, 1):
            misc = []
            while k < len(entities) and entities[k]['end'] <= t.idx:
                k += 1
            if k < len(entities) and entities[k]['start'] < t.idx + len(t) and entities[k]['end'] > t.idx:
                e = entities[k]
                misc += [f"NER={'I' if k in begun else 'B'}-{e['label']}", 'Nombre=' + _clean(e['name']).replace('|', '/').replace(' ', '_')]
                begun.add(k)
            if i < len(tokens) and t.idx + len(t) == tokens[i].idx:
                misc.append('SpaceAfter=No')
            head = heads[t.i]
            relation = 'root' if head == 0 else 'parataxis' if t.dep_ in ('ROOT', '') else t.dep_
            out.append('\t'.join([str(i), t.text, _clean(t.lemma_).replace(' ', '_') or '_', t.pos_ or 'X', '_', str(t.morph) or '_', str(head), relation, '_', '|'.join(misc) or '_']))
        out.append('')
    return '\n'.join(out) + '\n'


def corpus_conllu(db, texts):
    found = {}
    for e in db.entities({t['id'] for t in texts}):
        found.setdefault(e['text_id'], []).append(e)
    return '\n'.join(text_conllu(t, found.get(t['id'], [])).rstrip('\n') + '\n' for t in texts if t['body']) + '\n'
