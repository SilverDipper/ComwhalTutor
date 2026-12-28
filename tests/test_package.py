import unittest, tempfile, json, io
from pathlib import Path
from unittest.mock import Mock
from tools.study import make_exam, score, diagnose, follow_up
from tools.fetch_sources import fetch,check,digest
def load(name):
    return json.loads(Path('content',name+'.json').read_text('utf8'))
bank=load('sample/questions')['questions']
exam=make_exam(bank,17)
def correct(items):
    return {q['id']:q['correct_option_id'] for q in items}
class TestPackage(unittest.TestCase):
    def test_links(self):
        ids={u['id'] for u in load('sources/scope')['units']}
        self.assertEqual(len(ids),22)
        concepts={c['id']:c for c in load('sample/catalog')['concepts']}
        self.assertEqual(len(concepts),10)
        self.assertEqual(len({q['id'] for q in bank}),50)
        for q in bank:
            c=concepts[q['primary_concept_id']]
            self.assertTrue(set(c['scope_ids'])<=ids)
            self.assertEqual(c['subject_id'],q['subject_id'])
            self.assertEqual(q['review_status'],'draft')
            self.assertEqual(len(q['options']),4)
            self.assertEqual(len(set(o['text'] for o in q['options'])),4)
            self.assertEqual(set(o['id'] for o in q['options']),set('ABCD'))
            self.assertTrue(all(o['feedback'] for o in q['options']))
            self.assertEqual(next(o['feedback'] for o in q['options'] if o['id']==q['correct_option_id']),q['explanation'])
    def test_scores(self):
        for a in range(21):
            for b in range(21):
                r=score(exam,correct(exam[:a]+exam[20:20+b]))
                self.assertEqual(r['passed'],min(a,b)>=8 and a+b>=24)
                self.assertEqual(r['minimum_extra'],min(x+y-a-b for x in range(max(a,8),21) for y in range(max(b,8),21) if x+y>=24))
                self.assertEqual(r['missing'],40-a-b)
    def test_shuffle(self):
        for seed in range(40):
            e=make_exam(bank,seed)
            self.assertEqual(score(e,correct(exam))['average'],100)
            self.assertTrue(all(q['pool']=='mock' for q in e))
    def test_shortage(self):
        with self.assertRaises(ValueError):make_exam(bank[1:])
    def test_invalid_option(self):
        with self.assertRaises(ValueError):score(exam,{exam[0]['id']:'Z'})
    def test_missing(self):
        self.assertTrue(all(r['wrong']==0 and r['skipped']==5 and r['status']=='추가 진단' for r in diagnose(exam,{})))
    def test_focus(self):
        answers=correct(exam)
        for q in exam[:2]:
            answers[q['id']]=next(o['id'] for o in q['options'] if o['id']!=q['correct_option_id'])
        rows=diagnose(exam,answers,[exam[2]['id']])
        self.assertEqual(sum(r['wrong'] for r in rows),2)
        self.assertEqual(sum(r['uncertain_correct'] for r in rows),1)
    def test_holdout(self):
        for cid in {q['primary_concept_id'] for q in exam}:
            seen=set(correct(exam))
            new=follow_up(bank,cid,seen)
            self.assertEqual(len(new),1)
            self.assertFalse(follow_up(bank,cid,seen|set(correct(new))))
    def test_errors(self):
        for data in [b'<html>access denied</html>',b'%PDF-1.7 broken']:
            with self.assertRaises(ValueError):digest(data)
        with self.assertRaises(ValueError):check('https://example.org/')
    def test_cache(self):
        src=load('sources/official')
        for item in src['attachments']:
            with tempfile.TemporaryDirectory() as tmp:
                op=Mock()
                data=io.BytesIO(b'%PDF-1.7\nsynthetic test fixture\n%%EOF')
                data.geturl=lambda:item['url']
                op.open.return_value=data
                args=item,src['notice'],Path(tmp),op
                self.assertEqual(fetch(*args),'saved')
                self.assertEqual(fetch(*args),'cached')
                self.assertEqual(op.open.call_count,1)
