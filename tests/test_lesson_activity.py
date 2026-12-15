from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest


def page(name):
    path = Path(__file__).resolve().parents[1] / 'pages' / f'{name}.py'
    app = AppTest.from_file(str(path), default_timeout=12).run()
    assert not app.exception
    return app


def test_position_and_classification():
    app = page('tangent')
    pos = app.radio(key='tangent_pair')
    assert pos.value is None
    pos.set_value(2).run()
    assert any('ความชันของกราฟแรก' in w.value for w in app.warning)
    app.radio(key='tangent_pair').set_value(1).run()
    app.radio(key='tangent_kind').set_value('ทั้งสองกราฟ').run()
    assert any('ทางซ้าย' in w.value for w in app.warning)
    app.radio(key='tangent_kind').set_value('เฉพาะ f').run()
    assert any('ถูกต้อง' in m.value for m in app.success)
    app.radio(key='tangent_pair').set_value(0).run()
    assert not app.exception and len(app.radio) == 1


@pytest.mark.parametrize('name,key', [('tangent', 'tangent_pair'), ('by_parts', 'radio_parts_case1')])
def test_optional_help(name, key):
    app = page(name)
    assert not app.toggle(key=key+'_show').value
    app.toggle(key=key+'_show').set_value(True).run()
    assert app.toggle(key=key+'_show').value
    for i in range(3):
        app.button(key=key+'_hint').click().run()
        assert app.session_state[key+'_level'] == i + 1
    r = app.radio(key=key)
    r.set_value(r.options[-1] if name == 'by_parts' else 2).run()
    assert not app.exception and not app.toggle(key=key+'_show').value
    assert key+'_level' not in app.session_state


def test_parts_retry_and_switch():
    app = page('by_parts')
    assert not any('ผลลัพธ์การคำนวณ' in m.value for m in app.markdown)
    r = app.radio[0]
    r.set_value(r.options[1]).run()
    assert any('วิธีนี้ใช้ได้' in w.value for w in app.warning)
    app.radio[0].set_value(r.options[0]).run().run()
    assert app.success and not app.exception
    for i in [1, 2, 3, 4, 5, 0]:
        app.selectbox[0].select_index(i).run()
        assert not app.exception and app.radio[0].value is None
        app.toggle(key=f'radio_parts_case{i+1}_show').set_value(True).run()
        assert any('ตัวอย่างวิธีหนึ่ง' in m.value for m in app.markdown)


def test_invalid_calculator_input_is_not_a_wrong_choice():
    app = page('by_parts')
    app.text_input(key='byparts_expr').set_value('x+(').run()
    app.button(key='btn_byparts_calc').click().run()
    assert app.error and not app.exception and app.radio[0].value is None


@pytest.mark.parametrize('topic,expected', [
    ('limit_approach', (1, 0)), ('improper_integrals', (1, 1)),
    ('area_between', (1, 0)), ('substitution', (1, 0)),
])
def test_paired_activity(topic, expected):
    app = page(topic)
    if topic == 'substitution':
        selector = app.selectbox(key='practice_substitution_case')
        selector.select(selector.options[-1]).run()
        assert not app.exception
    key = 'practice_' + topic
    first, second = key + '_0', key + '_1'
    assert app.radio(key=first).value is None
    app.toggle(key=key+'_show').set_value(True).run()
    assert app.toggle(key=key+'_show').value
    app.toggle(key=key+'_show').set_value(False).run()
    for level in range(1, 4):
        app.button(key=key+'_hint').click().run()
        assert app.session_state[key+'_level'] == level
    for widget, correct in zip((first, second), expected):
        options = app.radio(key=widget).options
        for idx, option in enumerate(options):
            if idx != correct:
                app.radio(key=widget).set_value(option).run()
                assert app.warning and not app.exception
        app.radio(key=widget).set_value(options[correct]).run()
        assert app.success and not app.exception
    app.toggle(key=key+'_show').set_value(True).run()
    app.radio(key=first).set_value(app.radio(key=first).options[0]).run()
    assert not app.toggle(key=key+'_show').value
    assert second not in [r.key for r in app.radio]
    app.radio(key=first).set_value(app.radio(key=first).options[1]).run()
    assert app.radio(key=second).value is None


def test_practice_math():
    import sympy as sp
    x = sp.symbols('x', real=True)
    assert sp.limit((x**2-9)/(x-3), x, 3) == 6
    assert sp.integrate(1/x, (x, 1, sp.oo)) == sp.oo
    assert sp.integrate(x**(-sp.Rational(3, 2)), (x, 1, sp.oo)) == 2
    assert sp.integrate(abs(x-x**2), (x, -1, 1)) == 1
    assert sp.diff(sp.sin(x**2+1)/2, x) == x*sp.cos(x**2+1)


@pytest.mark.parametrize('name', ['limit_approach', 'tangent', 'improper_integrals'])
def test_lesson_flow(name):
    app = page(name)
    key = 'tangent_pair' if name == 'tangent' else 'practice_' + name + '_0'
    assert app.radio(key=key).value is None
    for _ in range(2):
        elements = list(app.main)
        headings = [i for i,e in enumerate(elements) if e.type == 'header' and e.value.startswith(('01', '02', '03'))]
        first, second, third = headings
        activity = next(i for i,e in enumerate(elements) if e.type == 'radio' and e.key == key)
        calculator = next(i for i,e in enumerate(elements) if e.type == 'text_input')
        assert first < second < activity < third < calculator
        app.run()
        assert not app.exception
