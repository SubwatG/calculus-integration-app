import pytest
import sympy as sp
from utils.limit_solver import compute_limit_near
from utils.sympy_solver import compute_limit
from utils.tangent_solver import compute_tangent
from utils.substitution_solver import verify_user_u_substitution
from utils.by_parts_solver import solve_by_parts
from utils.improper_solver import compute_improper


@pytest.mark.parametrize('f,a', [('sin(x)**2/sin(x)',0), ('sin(x-2)**2/sin(x-2)',2),
                                  ('log(sin(x))-log(sin(x))',0), ('log(1-cos(x))-log(1-cos(x))',0)])
def test_no_contact_point(f,a):
    r = compute_tangent(f,a)
    assert r['status'] == 'undefined_point' and r['result'] is None


@pytest.mark.parametrize('solver', [compute_limit_near, compute_limit])
@pytest.mark.parametrize('g,side', [('sin(x)','right'),('-sin(x)','left'),('exp(x)-1','right')])
def test_cancelled_root(solver,g,side):
    r = solver(f'sqrt({g})/sqrt({g})',0)
    assert r['status'] == side+'_only' and not r['defined_at_point']
    assert r[side+'_limit'] == 1
    assert r['left_limit' if side == 'right' else 'right_limit'] is None


def test_product_side_and_control():
    r = compute_tangent('sqrt(sin(x))*sqrt(sin(x))',0)
    assert r['status']=='non_differentiable' and 'ขวา' in r['error']
    assert compute_tangent('sin(x)**2/sin(x)',1)['result'] == pytest.approx(float(sp.cos(1)))


@pytest.mark.parametrize('f,v,word', [('x*sin(1/x)',0,'การบีบ'), ('x**2*cos(2/x)',0,'การบีบ'),
    ('(exp(2*x)-1-2*x)/x**2',2,'โลปิตาล'), ('(exp(x)-1-x)/x**2',0.5,'โลปิตาล'),
    ('(log(1+x)-x)/x**2',-0.5,'โลปิตาล')])
def test_explanation(f,v,word):
    r=compute_limit_near(f,0)
    assert r['result']==pytest.approx(v) and word in ' '.join(r['steps'])
    assert 'คูณด้วยสังยุค' not in ' '.join(r['steps'])


@pytest.mark.parametrize('f,u', [('1/x','1/x'), ('3/(x-1)','2/(x-1)'), ('1/x','-2/x')])
def test_reciprocal(f,u):
    r=verify_user_u_substitution(f,u)
    assert r['ok']
    x=sp.Symbol('x',real=True)
    F=r['result'].subs(sp.Symbol('x'),x)
    for pt in [-2,3]:
        assert F.subs(x,pt).is_real
        assert sp.simplify(sp.diff(F,x).subs(x,pt)-sp.sympify(f,locals={'x':x}).subs(x,pt))==0


@pytest.mark.parametrize('k,c', [(2,1),(-3,2)])
def test_sec_family(k,c):
    r=solve_by_parts(f'x*sec({k}*x+{c})**2')
    assert r['ok'] and not r['result'].has(sp.Integral)
    x=sp.Symbol('x',real=True)
    F=r['result'].subs(sp.Symbol('x'),x)
    for pt in [0,1,2]:
        assert F.subs(x,pt).is_real
        assert abs(float((sp.diff(F,x)-x*sp.sec(k*x+c)**2).subs(x,pt)))<1e-8


@pytest.mark.parametrize('p,a,v', [('1001/1000',1,1000),('3/2',4,1),('1',1,None),('9/10',1,None)])
def test_power(p,a,v):
    r=compute_improper(f'1/x**({p})',a,'oo')
    if v is None:
        assert r['status']=='divergent'
    else:
        assert r['status']=='finite' and float(r['result'])==pytest.approx(v)
