import json
import re
from pathlib import Path

from utils.quiz_engine import ACTIVE_QUIZ_TOPIC_KEYS


def test_concept_scope_and_support():
    root = Path(__file__).resolve().parents[1] / 'data/quizzes/concept'
    expected = {'limits', 'tangent', 'substitution', 'by_parts', 'area_between', 'improper_integrals'}
    assert set(ACTIVE_QUIZ_TOPIC_KEYS) == {p.stem for p in root.glob('*.json')} == expected
    seen = set()
    for topic in expected:
        raw = (root / f'{topic}.json').read_text(encoding='utf-8')
        assert not re.search('รีมันน์|ริมันน์|ปริมาตร|พื้นที่ผิว|riemann|volume|มโนทัศน์|จุดเอกฐาน|อินทิกรัล|อินทิเกรต|ดิฟเฟอเรนเชียล', raw, re.I)
        rows = json.loads(raw)
        assert len(rows) == 10
        for i, q in enumerate(rows, 1):
            assert q['id'] == f'{topic}-{i:02}' and q['topic'] == topic
            assert q['question'] not in seen
            seen.add(q['question'])
            assert len(set(q['choices'])) == len(q['choices']) == 4
            assert q['choices'].count(q['answer']) == 1
            for field, count in [('hints', 3), ('feedback', 4)]:
                assert len(q[field]) == len(set(q[field])) == count
                assert all(text.strip() for text in q[field])
            assert q['answer'] not in q['hints']
            assert '\n\n' in q['explanation']

def test_choice_feedback_and_keys():
    from utils.quiz_engine import get_quiz_questions, prepare_shuffled_questions, grade_quiz
    rows = get_quiz_questions('all')
    expected = {r['id']: dict(zip(r['choices'], r['feedback'])) for r in rows}
    assert len(expected) == 60
    for i, r in enumerate(prepare_shuffled_questions(rows)):
        assert dict(zip(r['choices'], r['feedback'])) == expected[r['id']]
        for choice in r['choices']:
            assert grade_quiz([r], {0: choice})['score'] == int(choice == r['answer'])


def test_calculations_and_transfer():
    import sympy as sp
    from utils.quiz_engine import get_quiz_questions
    keys = {r['id']: r['answer'] for r in get_quiz_questions('all')}
    x = sp.Symbol('x', positive=True)
    exact = {
        'area_between-05': sp.integrate(2-2*x**2, (x,-1,1)),
        'area_between-06': 2*(sp.integrate(1-x**2, (x,0,1))+sp.integrate(x**2-1, (x,1,2))),
        'by_parts-10': sp.integrate(sp.log(x), (x,1,sp.E)),
        'improper_integrals-06': sp.integrate(x**-3, (x,1,sp.oo)),
        'limits-09': sp.limit((3*x**2-5*x+2)/(6*x**2+x-1),x,sp.oo),
        'substitution-10': sp.integrate(x**2*(x**3+1)**4,(x,0,1)),
        'tangent-09': sp.diff(x**3-3*x,x).subs(x,2),
    }
    for key, result in exact.items():
        assert keys[key] == '$'+sp.latex(result)+'$'
    assert keys['by_parts-09'] == r'$\frac{x}{2}e^{2x}-\frac{1}{4}e^{2x}+C$'
    assert sp.diff((x/2-sp.Rational(1,4))*sp.exp(2*x),x).simplify() == x*sp.exp(2*x)
    assert keys['substitution-09'] == r'$\frac{2}{5}(x+1)^{5/2}-\frac{2}{3}(x+1)^{3/2}+C$'
    assert sp.simplify(sp.diff((2*(x+1)**2/5-2*(x+1)/3)*sp.sqrt(x+1),x)-x*sp.sqrt(x+1)) == 0
    assert sp.limit((x**2+x-6)/(x-2),x,2) == 5
    assert sp.integrate(x**(-sp.Rational(1,2)),(x,0,1)) == 2
    a = sp.Symbol('a', real=True)
    assert sp.solve(a**2+2*a*(3-a),a) == [0,6]
