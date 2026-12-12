import pytest
from utils.limit_solver import compute_limit_near


@pytest.mark.parametrize('expr,status,phrase', [
    ('1/Abs(x)', 'infinite', 'เพิ่มขึ้นโดยไม่มีขอบเขต'),
    ('-1/Abs(x)', 'infinite', 'ลดลงโดยไม่มีขอบเขต'),
    ('Abs(x)/x', 'dne', 'หาค่าไม่ได้'),
    ('Abs(x)/x**3', 'dne', 'หาค่าไม่ได้'),
    ('sin(1/x)', 'dne', 'แกว่ง'),
    ('sqrt(x)/sqrt(x)', 'right_only', 'ขวา'),
    ('exp(1/x)', 'dne', 'เลขชี้กำลัง'),
])
def test_limit_reason(expr, status, phrase):
    r = compute_limit_near(expr, 0)
    text = ' '.join(r['steps'])
    assert r['status'] == status and phrase in text
    assert 'รอยกระโดด' not in text and 'พุ่ง' not in text
    if status == 'infinite':
        assert all(token not in r['steps'][-1] + r['latex'] for token in ('ไม่เท่ากัน', r'\neq', 'does not exist'))
        assert r'\infty' in r['latex']


def test_absolute_sign_uses_argument_not_x():
    r = compute_limit_near('Abs(x**2)/x', 0)
    assert r['result'] == 0
    assert ' '.join(r['steps']).count('> 0$ จึงได้') == 2
    r = compute_limit_near('Abs(x-1)/x', 0)
    assert ' '.join(r['steps']).count('< 0$ จึงได้') == 2
