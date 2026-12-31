"""Reference implementation for the desktop project. Python 3.10+."""
import random
from collections import defaultdict

def make_exam(bank,seed=None):
    rng=random.Random(seed)
    result=[]
    for subject in ('computer','spreadsheet'):
        pool=[q for q in bank if q['subject_id']==subject and q['pool']=='mock']
        if len({q['id'] for q in pool})!=len(pool) or len(pool)<20:
            raise ValueError(subject)
        for q in rng.sample(pool,20):
            result.append(dict(q,options=rng.sample(q['options'],4)))
    if len({q['id'] for q in result})!=40:
        raise ValueError('duplicate')
    return result

def score(exam,answers):
    if len(exam)!=40 or len({q['id'] for q in exam})!=40 or set(answers)-{q['id'] for q in exam}:
        raise ValueError('시험지와 답안이 맞지 않습니다. 중복 없이 40문항을 구성하고 답안을 확인하세요.')
    scores=[]
    for s in ('computer','spreadsheet'):
        part=[q for q in exam if q['subject_id']==s]
        if len(part)!=20:
            name = '컴퓨터 일반' if s == 'computer' else '스프레드시트 일반'
            raise ValueError(f'{name} 문항이 {len(part)}개입니다. 모의시험은 과목별로 20문항씩 필요합니다.')
        for q in part:
            if answers.get(q['id']) not in [None]+[o['id'] for o in q['options']]:
                raise ValueError(q['id'])
        scores.append(5*sum(answers.get(q['id'])==q['correct_option_id'] for q in part))
    average=sum(scores)/2
    return dict(scores=scores,average=average,passed=min(scores)>=40 and average>=60,
                missing=sum(answers.get(q['id']) is None for q in exam),
                minimum_extra=max(sum(max(0,8-x//5) for x in scores),24-sum(scores)//5))

def diagnose(exam,answers,unsure=()):
    """Keep one exam separate from practice. Unanswered items affect only score and omissions."""
    marks=score(exam,answers)
    rows=defaultdict(list)
    for q in exam:
        if not q.get('disputed'):
            rows[q['primary_concept_id']].append(q)
    output=[]
    for concept,items in rows.items():
        subject=items[0]['subject_id']
        scored=[q for q in items if answers.get(q['id']) is not None]
        wrong=[q for q in scored if answers[q['id']]!=q['correct_option_id']]
        guesses=sum(q['id'] in unsure and q not in wrong for q in scored)
        n=len({q['variant_group_id'] for q in scored})
        status=('추가 진단' if n<3 else '집중 복습' if len(wrong)>=2 else '확인 복습' if wrong or guesses else '유지')
        output.append(dict(concept=concept,answered=len(scored),groups=n,wrong=len(wrong),uncertain_correct=guesses,
                       skipped=len(items)-len(scored),status=status,
                       failed=marks['scores'][int(subject=='spreadsheet')]<40))
    return sorted(output,key=lambda r:(r['status']=='유지',not r['failed'],-r['wrong'],-r['uncertain_correct'],r['concept']))

def follow_up(bank,concept,seen):
    used={q['variant_group_id'] for q in bank if q['id'] in seen}
    return [q for q in bank if q['primary_concept_id']==concept and q['pool']=='transfer'
            and q['id'] not in seen and q['variant_group_id'] not in used]
