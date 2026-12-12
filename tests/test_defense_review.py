from pathlib import Path
import pytest
import sympy as sp
from streamlit.testing.v1 import AppTest
from utils.limit_solver import compute_limit_near
from utils.sympy_solver import compute_limit
from utils.tangent_solver import compute_tangent

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("solve", [compute_limit, compute_limit_near])
@pytest.mark.parametrize("expr,point,status,value,defined", [
    ("x/x", 0, "finite", 1, False),
    ("sqrt(x-1)/sqrt(x-1)", 1, "right_only", 1, False),
    ("log(x)-log(x)", 0, "right_only", 0, False),
    ("sqrt(-x)/sqrt(-x)", 0, "left_only", 1, False),
    ("sqrt(x)*sqrt(x)", 0, "right_only", 0, True),
    ("(x**(1/2))**2", 0, "right_only", 0, True),
    ("sqrt(x**2)/sqrt(x**2)", 0, "finite", 1, False),
    ("x/x", 2, "finite", 1, True),
])
def test_before_cancellation(solve, expr, point, status, value, defined):
    r = solve(expr, point)
    assert r['status'] == status and r['defined_at_point'] == defined
    assert float(r['result']) == value
    if not defined:
        assert not any('สามารถแทนค่าได้ทันที' in step for step in r['steps'])


@pytest.mark.parametrize('expr,point', [('x/x',0), ('1/(x-1)-1/(x-1)',1), ('sqrt(x)/sqrt(x)',0)])
def test_no_tangent_at_removed_point(expr, point):
    r = compute_tangent(expr, point)
    assert r['status'] == 'undefined_point' and r['result'] is None


def test_boundary_is_not_two_sided():
    assert compute_tangent('sqrt(x)*sqrt(x)', 0)['status'] == 'non_differentiable'
    assert compute_tangent('sqrt(x)*sqrt(x)', 1)['result'] == 1


def test_switching_problem_clears_attempt():
    page = AppTest.from_file(str(ROOT/'pages/substitution.py'),default_timeout=30).run()
    page.text_input(key='user_u_input').set_value('sqrt(x**2+1)').run()
    page.button(key='btn_check_u').click().run()
    assert not page.exception and page.success
    page.button(key='pre_sub_2').click().run()
    assert not page.exception and not page.text_input(key='user_u_input').value
    assert page.button(key='btn_check_u').disabled and not page.success


def test_lesson_limit_steps():
    text = (ROOT/'data/lessons/cal1/ch04/01-indeterminate-forms.md').read_text()
    assert r'\frac{3}{2(1+3x)}' in text and r'\frac{\cos x}{\sin^2 x}' in text
    assert r'\frac{at}{t+a}' in text and r'e^{-1}' not in text
    x,a=sp.symbols('x a',real=True)
    for f,g,ratio in [(sp.log(1+3*x),2*x,3/(2*(1+3*x))),
                      (sp.log(sp.tan(x)),sp.sec(x),sp.cos(x)/sp.sin(x)**2),
                      (sp.log(1+a/x),1/x,a*x/(x+a))]:
        assert sp.trigsimp(sp.simplify(f.diff(x)/g.diff(x)-ratio))==0

def test_limit_after_cancellation_does_not_plot_a_filled_hole():
    ui = AppTest.from_file(str(ROOT/'pages/limit_approach.py'),default_timeout=30).run()
    ui.text_input(key='limit_expr').set_value('x/x')
    ui.text_input(key='limit_a_str').set_value('0').run()
    assert not ui.exception and any('งดแสดงกราฟ' in m.value for m in ui.info)
    assert any('ไม่นิยาม' in m.value for m in ui.success)
    ui.text_input(key='limit_expr').set_value('x**2').run()
    assert not ui.exception and not any('งดแสดงกราฟ' in m.value for m in ui.info)
