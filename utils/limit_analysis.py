"""Shared real-domain and one-sided analysis for finite limits.

The real domain decides which sides exist. SymPy's ``limit`` works on the
complex plane, so a real limit can differ from (or exist when) the complex one
does not, e.g. ``sin(x)/sqrt(x)`` at 0 has no real left side although the
complex limit is 0.  Nothing here may treat a finite sample as proof of the
domain: real-valuedness and the side domain are decided symbolically.
"""
import math
import sympy as sp
from sympy.calculus.accumulationbounds import AccumulationBounds
from sympy.calculus.util import continuous_domain


def to_sympy_point(value: float | int | sp.Expr) -> sp.Expr:
    if isinstance(value, sp.Expr):
        return value
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("invalid point")
    return sp.Rational(str(value))


def real_odd_root_branch(expr: sp.Expr, h: sp.Symbol | None = None) -> sp.Expr:
    """Rewrite rational powers with an odd denominator to their real-valued branch.

    SymPy uses the principal complex branch for negative bases (e.g. ``(-1)**(1/3)``
    becomes ``exp(I*pi/3)``), whereas real calculus treats odd roots as real-valued
    on all of R: ``|base|**(p/q)`` for even ``p`` and ``sign(base)*|base|**(p/q)``
    for odd ``p``. When ``h`` (positive infinitesimal approaching 0+) is provided,
    resolve the local sign via ``_leading_sign`` so SymPy gets a clean sign-free
    power expression near ``h = 0+``.
    """
    if not isinstance(expr, sp.Basic):
        return expr
    if getattr(expr, "is_Pow", False):
        base, exp = expr.as_base_exp()
        base = real_odd_root_branch(base, h=h)
        exp = real_odd_root_branch(exp, h=h)
        if exp.is_Rational and exp.q > 1 and exp.q % 2 == 1:
            p, q = int(exp.p), int(exp.q)
            if h is not None:
                lead_pos = _leading_sign(base, h)
                if lead_pos is True:
                    return sp.Pow(base, sp.Rational(p, q))
                if lead_pos is False:
                    magnitude = sp.Pow(-base, sp.Rational(p, q))
                    return -magnitude if p % 2 else magnitude
            magnitude = sp.Abs(base) ** sp.Rational(p, q)
            return sp.sign(base) * magnitude if p % 2 else magnitude
        return sp.Pow(base, exp)
    if not expr.args:
        return expr
    return expr.func(*[real_odd_root_branch(arg, h=h) for arg in expr.args])


def _leading_sign(expr: sp.Expr, h: sp.Symbol) -> bool | None:
    """Sign of ``expr`` for sufficiently small positive ``h``.

    ``True`` = positive, ``False`` = negative, ``None`` = undecided.  The
    leading term is symbolic, not a sample value.
    """
    try:
        lead = sp.simplify(expr.as_leading_term(h, cdir=1))
    except (sp.PoleError, NotImplementedError, TypeError, ValueError, AttributeError):
        return None
    if lead.is_positive is True:
        return True
    if lead.is_negative is True:
        return False
    return None


def _real_atom_gap(expr: sp.Expr, h: sp.Symbol) -> bool:
    """True when an even root or a logarithm is undefined on all small h > 0.

    A radicand/log argument that has a negative leading term near 0 makes the
    expression non-real (or undefined) in a whole punctured neighbourhood, not
    just at sampled points.
    """
    for power in expr.atoms(sp.Pow):
        base, exponent = power.as_base_exp()
        if exponent.is_Rational and exponent.q % 2 == 0 and _leading_sign(base, h) is False:
            return True
    for log_atom in expr.atoms(sp.log):
        if _leading_sign(log_atom.args[0], h) is False:
            return True
    return False


def _real_valued(expr: sp.Expr, h: sp.Symbol) -> bool | None:
    """Whether ``expr`` takes real values on a punctured right-neighbourhood."""
    if expr.is_extended_real is True:
        return True
    if expr.is_extended_real is False:
        return False
    try:
        imaginary = sp.simplify(sp.im(expr))
    except (NotImplementedError, TypeError, ValueError):
        imaginary = None
    if imaginary is not None:
        if imaginary == 0:
            return True
        if imaginary.is_zero is False or _leading_sign(imaginary, h) is not None:
            return False
    return None


def _known_countable(domain: sp.Set) -> bool:
    if domain.is_finite_set is True:
        return True
    if isinstance(domain, sp.ImageSet):
        return all(base in (sp.S.Integers, sp.S.Naturals, sp.S.Naturals0) for base in domain.base_sets)
    if isinstance(domain, sp.Union):
        return all(_known_countable(part) for part in domain.args)
    if isinstance(domain, sp.Intersection):
        return any(_known_countable(part) for part in domain.args)
    return False


def _domain_accumulates_at_zero(expr: sp.Expr, h: sp.Symbol) -> bool | None:
    """Whether the real domain of ``expr`` has points arbitrarily near 0+."""
    try:
        domain = continuous_domain(expr, h, sp.Interval.open(0, sp.oo))
    except (NotImplementedError, TypeError, ValueError):
        return None
    if domain.is_empty is True:
        return False
    # A single point (e.g. sqrt(-h**2)) is not a punctured neighbourhood.
    if getattr(domain, "is_finite_set", None) is True:
        return False
    if isinstance(domain, sp.Complement):
        base, excluded = domain.args
        if isinstance(base, sp.Interval) and _known_countable(excluded):
            return base.start.is_zero  # Removing countably many points leaves an interval dense.
    try:
        infimum = domain.inf
    except (NotImplementedError, TypeError, ValueError):
        # e.g. Complement(Interval.open(0, oo), trig-pole ImageSets)
        return None
    if infimum is None:
        return None
    try:
        return infimum.is_zero
    except (AttributeError, TypeError):
        return None


def _approaches_zero(expr: sp.Expr, h: sp.Symbol) -> bool | None:
    """Whether positive inputs in the real domain accumulate at zero."""
    if expr.is_extended_real is True and expr.is_finite is True:
        return True
    if expr.is_extended_real is False:
        return False
    # Even roots / logs that are undefined for every small h > 0.
    if not expr.has(sp.Piecewise) and _real_atom_gap(expr, h):
        return False
    real_valued = _real_valued(expr, h)
    if real_valued is False:
        return False
    return _domain_accumulates_at_zero(expr, h)


def _nearby_piece(expr: sp.Expr) -> sp.Expr:
    if not expr.has(sp.Piecewise):
        return expr
    folded = sp.piecewise_fold(expr)
    if not isinstance(folded, sp.Piecewise):
        return folded
    try:
        positive = sp.Interval.open(0, sp.oo)
        for branch, domain in folded.as_expr_set_pairs(domain=positive):
            components = domain.args if isinstance(domain, sp.Union) else (domain,)
            if any(isinstance(part, sp.Interval) and part.start == 0 for part in components):
                return branch
    except (NotImplementedError, TypeError, ValueError):
        pass
    return expr


def _one_sided_limit(expr: sp.Expr, h: sp.Symbol):
    # shortcut: no hard time budget for symbolic limits; use a dedicated
    # worker process if this solver needs bounded response times.
    try:
        value = sp.limit(expr, h, 0, dir="+")
    except (NotImplementedError, TypeError, ValueError, RecursionError):
        return None
    if isinstance(value, sp.Limit):
        return None
    if isinstance(value, AccumulationBounds) or value.is_extended_real is True:
        return value
    return None


def _classify(left, right) -> str:
    if isinstance(left, AccumulationBounds) or isinstance(right, AccumulationBounds):
        return "dne"
    if left is None or right is None:
        return "unsupported"
    if left == right:
        return "infinite" if left in (sp.oo, -sp.oo) else "finite"
    if left.is_number and right.is_number:
        equal = (left - right).is_zero
        if equal is True:
            return "finite"
        if equal is False or left.is_infinite or right.is_infinite:
            return "dne"
    return "unsupported"


def _is_defined_real_at_point(expr: sp.Expr, var: sp.Symbol, point: sp.Expr) -> bool:
    """True when ``expr`` is defined as a finite real number at ``var = point``."""
    real_expr = real_odd_root_branch(expr)
    check_expr = real_expr
    if expr.has(sp.Piecewise):
        try:
            check_expr = real_expr.subs(var, point)
        except Exception:
            return False
    else:
        for log_atom in expr.atoms(sp.log):
            try:
                arg_val = real_odd_root_branch(log_atom.args[0]).subs(var, point)
                if arg_val.has(sp.nan, sp.zoo, sp.oo, -sp.oo, sp.I):
                    return False
                if arg_val.is_real is False or arg_val.is_positive is False:
                    return False
                c = complex(arg_val.evalf())
                if abs(c.imag) > 1e-12 or not math.isfinite(c.real) or c.real <= 0:
                    return False
            except Exception:
                return False

        for power in expr.atoms(sp.Pow):
            base, exponent = power.as_base_exp()
            try:
                b_val = real_odd_root_branch(base).subs(var, point)
                if b_val.has(sp.nan, sp.zoo, sp.oo, -sp.oo, sp.I):
                    return False
                if exponent.is_negative is True and (b_val == 0 or b_val.is_zero is True):
                    return False
                if exponent.is_Rational and exponent.q % 2 == 0:
                    if b_val.is_negative is True:
                        return False
                    c = complex(b_val.evalf())
                    if abs(c.imag) > 1e-12 or not math.isfinite(c.real) or c.real < 0:
                        return False
                    if exponent.p < 0 and c.real == 0:
                        return False
            except Exception:
                return False

    try:
        val = check_expr if expr.has(sp.Piecewise) else real_expr.subs(var, point)
        if val.has(sp.nan, sp.zoo, sp.oo, -sp.oo, sp.I):
            return False
        if val.is_extended_real is False or val.is_finite is False:
            return False
        if val.is_real is True and val.is_finite is True:
            return True
        c = complex(val.evalf())
        return abs(c.imag) <= 1e-12 and math.isfinite(c.real)
    except Exception:
        return False


def analyze_finite_limit(expr: sp.Expr, var: sp.Symbol, point: sp.Expr) -> dict:
    h = sp.Dummy("h", positive=True)
    left_expr, right_expr = (
        real_odd_root_branch(_nearby_piece(expr.subs(var, point + sign * h)), h=h)
        for sign in (-1, 1)
    )
    left_real = _approaches_zero(left_expr, h)
    right_real = _approaches_zero(right_expr, h)
    left = _one_sided_limit(left_expr, h) if left_real else None
    right = _one_sided_limit(right_expr, h) if right_real else None
    is_oscillating = isinstance(left, AccumulationBounds) or isinstance(right, AccumulationBounds)
    if left_real is None or right_real is None:
        status = "unsupported"
    elif not left_real and not right_real:
        status = "dne"
    elif is_oscillating:
        status = "dne"
    elif not right_real:
        status = "left_only" if left is not None else "unsupported"
    elif not left_real:
        status = "right_only" if right is not None else "unsupported"
    else:
        status = _classify(left, right)

    has_real_approach = left_real is not False or right_real is not False
    defined_at_point = _is_defined_real_at_point(expr, var, point)

    return {
        "left_limit": left,
        "right_limit": right,
        "has_real_approach": has_real_approach,
        "defined_at_point": defined_at_point,
        "status": status,
        "is_oscillating": is_oscillating and status == "dne",
    }
