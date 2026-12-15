import numpy as np
import pytest
import sympy as sp
from utils.plotter import plot_limit_near, plot_limit_plotly


@pytest.mark.parametrize('sign', [-1, 1])
@pytest.mark.parametrize('window', [(5, 50), (50, 200), (200, 500)])
def test_tail_direction_and_values(sign, window):
    x = sp.Symbol('x', real=True)
    bounds = sorted(sign*v for v in window)
    fig = plot_limit_plotly(x**2, sign*sp.oo, window=window)
    assert list(fig.layout.xaxis.range) == bounds
    assert fig.layout.annotations[-1].ax * sign < 0
    assert np.allclose(fig.data[0].y, np.square(fig.data[0].x))
    _, ax = plot_limit_near(x**2, sign*sp.oo, window=window)
    assert list(ax.get_xlim()) == bounds
    assert np.allclose(ax.lines[0].get_ydata(), fig.data[0].y)
    assert (ax.texts[-1].xy[0]-ax.texts[-1].get_position()[0])*sign > 0


def test_tail_breaks_rational_pole_and_does_not_invent_limit():
    x = sp.Symbol('x', real=True)
    fig = plot_limit_plotly(1/(x-12), sp.oo)
    assert np.isnan(fig.data[0].y).any()
    assert not plot_limit_plotly(sp.sin(x), -sp.oo).layout.shapes
