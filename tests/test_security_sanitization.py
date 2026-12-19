import pytest
from utils.sympy_solver import sanitize_math_input, integrate, differentiate


def test_sanitize_valid_math():
    valid_expressions = [
        "x^2 + 3*x - 5",
        "sin(x)*cos(x)",
        "exp(-x^2)",
        "ln(x+1)",
        "sqrt(4-x^2)",
        "1/(x^2 + 1)",
        "3*t^2 + 2*t",
        "cosh(x) + sinh(x)",
        "x^3 - 2*x",
    ]
    for expr in valid_expressions:
        assert sanitize_math_input(expr) == expr


def test_sanitize_blocks_quotes():
    payloads = [
        '__import__("os").getcwd()',
        "open('/etc/hostname').read()",
        "exec('y = 1')",
        "`cat /etc/passwd`",
    ]
    for p in payloads:
        with pytest.raises(ValueError, match="quotes|เซมิโคลอน"):
            sanitize_math_input(p)


def test_sanitize_blocks_dunder_and_builtins():
    payloads = [
        "__class__",
        "__subclasses__",
        "__builtins__",
        "builtins.open",
        "globals()",
        "locals()",
    ]
    for p in payloads:
        with pytest.raises(ValueError, match="ตรวจพบคีย์เวิร์ด"):
            sanitize_math_input(p)


def test_sanitize_blocks_dangerous_modules():
    payloads = [
        "import sys",
        "subprocess.call",
        "os.system",
        "requests.get",
        "urllib.request",
    ]
    for p in payloads:
        with pytest.raises(ValueError, match="ตรวจพบ"):
            sanitize_math_input(p)


def test_sanitize_blocks_excessive_length():
    huge_input = "x + " * 250 + "1"
    with pytest.raises(ValueError, match="ยาวเกินกำหนด"):
        sanitize_math_input(huge_input)


def test_integrate_safely_handles_payloads():
    payload = "__import__('os').system('id')"
    res = integrate(payload)
    assert res["ok"] is False
    assert res["result"] is None


def test_differentiate_safely_handles_payloads():
    payload = "open('/etc/hostname').read()"
    res = differentiate(payload)
    assert res["ok"] is False
    assert res["result"] is None


@pytest.mark.parametrize(
    "payload",
    [
        "__import__('os').system('id')",
        "open('/etc/hostname').read()",
        "exec('x = 1')",
    ],
)
def test_all_solvers_reject_unsafe_payloads(payload):
    from utils.area_solver import compute_area_between
    from utils.by_parts_solver import solve_by_parts
    from utils.improper_solver import compute_improper
    from utils.limit_solver import compute_limit_near
    from utils.substitution_solver import solve_substitution
    from utils.tangent_solver import compute_tangent
    from utils.volume_solver import compute_volume

    for res in (
        compute_limit_near(payload, "0"),
        compute_limit_near("x", payload),
        compute_tangent(payload, 0.0),
        compute_area_between(payload, "0", 0.0, 1.0),
        compute_improper(payload, "1", "inf"),
        compute_improper("1/x**2", payload, "inf"),
        solve_substitution(payload),
        solve_by_parts(payload),
        compute_volume(payload, 0.0, 1.0),
    ):
        assert res["ok"] is False
        assert res.get("result") is None


def test_inverse_trig_aliases_work_across_all_solvers():
    import math
    from utils.area_solver import compute_area_between
    from utils.improper_solver import compute_improper
    from utils.limit_solver import compute_limit_near
    from utils.tangent_solver import compute_tangent

    lim = compute_limit_near("arctan(x)", "inf")
    assert lim["ok"] is True and lim["status"] == "finite"
    assert lim["result"] == pytest.approx(math.pi / 2)

    tan = compute_tangent("arctan(x)", 0.0)
    assert tan["ok"] is True and tan["status"] == "finite"
    assert tan["result"] == pytest.approx(1.0)

    area = compute_area_between("arctan(x)", "0", 0.0, 1.0)
    assert area["ok"] is True
    assert area["result"] == pytest.approx(math.pi / 4 - math.log(2) / 2)

    imp = compute_improper("arctan(x)", 0, 1)
    assert imp["ok"] is True and imp["status"] == "finite"
    assert imp["result"] == pytest.approx(math.pi / 4 - math.log(2) / 2)


def test_normalize_human_math_notation_across_solvers():
    import math
    from utils.by_parts_solver import solve_by_parts
    from utils.improper_solver import compute_improper
    from utils.limit_solver import compute_limit_near
    from utils.substitution_solver import solve_substitution
    from utils.sympy_solver import normalize_math_notation
    from utils.tangent_solver import compute_tangent

    assert normalize_math_notation("|x|/x") == "Abs(x)/x"
    assert normalize_math_notation("sin^2(x)/x^2") == "(sin(x))**2/x^2"
    assert normalize_math_notation("2x² + 1") == "2x**2 + 1"

    lim_abs = compute_limit_near("|x|/x", "0")
    assert lim_abs["ok"] is True and lim_abs["status"] == "dne"

    lim_trig = compute_limit_near("sin^2(x)/x^2", "0")
    assert lim_trig["ok"] is True and lim_trig["result"] == pytest.approx(1.0)

    lim_sup = compute_limit_near("2x² + 1", "2")
    assert lim_sup["ok"] is True and lim_sup["result"] == pytest.approx(9.0)

    lim_uinf = compute_limit_near("1/x", "∞")
    assert lim_uinf["ok"] is True and lim_uinf["result"] == pytest.approx(0.0)

    lim_bad_a = compute_limit_near("sin(x)/x", "abc")
    assert lim_bad_a["ok"] is False
    assert "รูปแบบจุดเป้าหมาย" in lim_bad_a["error"]
    assert "Cannot convert" not in lim_bad_a["error"]

    tan_abs = compute_tangent("|x|", 0.0)
    assert tan_abs["ok"] is True and tan_abs["status"] == "non_differentiable"

    tan_trig = compute_tangent("sin^2(x)", math.pi / 4)
    assert tan_trig["ok"] is True and tan_trig["result"] == pytest.approx(1.0)

    sub_trig = solve_substitution("sin^2(x)*cos(x)")
    assert sub_trig["ok"] is True

    bp_trig = solve_by_parts("sin^2(x)")
    assert bp_trig["ok"] is True

    imp_uinf = compute_improper("1/x**2", "1", "∞")
    assert imp_uinf["ok"] is True and imp_uinf["result"] == pytest.approx(1.0)

