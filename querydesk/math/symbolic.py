"""Check algebra steps with sympy.

Two kinds of step can be checked:
- identity: both sides are equal for every value of the letters, such as
  expanding a bracket: "(x - 7)^2 = x^2 - 14x + 49" is written as
  "(x - 7)^2 = x^2 - 14*x + 49".
- solve: solving an equation for one letter gives the stated result, such as
  solving "(x - 7)^2 + (y - 1)^2 = (x - 3)^2 + (y - 5)^2" for y gives "x - 2".

The text is checked against a whitelist of syntax before sympy reads it.
Allowed: single lowercase letters, numbers, + - * / ^, brackets and sqrt(...).
"""

from __future__ import annotations

import ast
import re

try:
    import sympy
except ImportError:  # the calculator still works without sympy; algebra steps are rejected
    sympy = None

MAX_LENGTH = 200
MAX_CONSTANT = 10**6
MAX_EXPONENT = 100

_LETTER = re.compile(r"^[a-z]$")
_BINARY = (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow)
_UNARY = (ast.UAdd, ast.USub)


class SymbolicError(ValueError):
    """The text is not an allowed algebra step, or it cannot be checked."""


def _clean(text: str) -> str:
    cleaned = text.strip().replace("^", "**").replace("×", "*").replace("÷", "/")
    if not cleaned or len(cleaned) > MAX_LENGTH:
        raise SymbolicError("expression is empty or too long")
    return cleaned


def _check_tree(node: ast.AST, letters: set[str]) -> None:
    """Raise SymbolicError unless the whole tree uses only the whitelisted syntax."""
    if isinstance(node, ast.Constant):
        if type(node.value) in (int, float) and abs(node.value) <= MAX_CONSTANT:
            return
    elif isinstance(node, ast.Name):
        if _LETTER.match(node.id):
            letters.add(node.id)
            return
    elif isinstance(node, ast.BinOp) and isinstance(node.op, _BINARY):
        if isinstance(node.op, ast.Pow) and isinstance(node.right, ast.Constant):
            if isinstance(node.right.value, (int, float)) and abs(node.right.value) > MAX_EXPONENT:
                raise SymbolicError("exponent is too large")
        _check_tree(node.left, letters)
        _check_tree(node.right, letters)
        return
    elif isinstance(node, ast.UnaryOp) and isinstance(node.op, _UNARY):
        _check_tree(node.operand, letters)
        return
    elif (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "sqrt"
        and len(node.args) == 1
        and not node.keywords
    ):
        _check_tree(node.args[0], letters)
        return
    raise SymbolicError("uses something that is not allowed")


def _parse(text: str, symbols: dict) -> "sympy.Expr":
    """Check one side of an equation and turn it into a sympy expression.

    `symbols` is shared between the two sides, so each letter is one symbol.
    """
    cleaned = _clean(text)
    try:
        tree = ast.parse(cleaned, mode="eval")
    except SyntaxError as error:
        raise SymbolicError("not valid algebra") from error
    letters: set[str] = set()
    _check_tree(tree.body, letters)
    for name in letters:
        symbols.setdefault(name, sympy.Symbol(name))
    local = dict(symbols)
    local["sqrt"] = sympy.sqrt
    return sympy.sympify(cleaned, locals=local)


def _sides(text: str) -> tuple[str, str]:
    if text.count("=") != 1:
        raise SymbolicError("an algebra step needs exactly one '='")
    left, right = text.split("=")
    return left, right


def _require_sympy() -> None:
    if sympy is None:
        raise SymbolicError("sympy is not installed")


def check_identity(text: str) -> bool:
    """True if both sides are equal for every value of the letters."""
    _require_sympy()
    left, right = _sides(text)
    symbols: dict = {}
    try:
        difference = _parse(left, symbols) - _parse(right, symbols)
        return sympy.simplify(difference) == 0
    except SymbolicError:
        raise
    except Exception as error:  # sympy can fail in many ways; the step is then rejected
        raise SymbolicError("could not check this step") from error


def check_solve(equation: str, variable: str, result: str) -> bool:
    """True if solving `equation` for `variable` gives `result`."""
    _require_sympy()
    if not _LETTER.match(variable):
        raise SymbolicError("the variable must be a single lowercase letter")
    left, right = _sides(equation)
    symbols: dict = {}
    try:
        lhs = _parse(left, symbols)
        rhs = _parse(right, symbols)
        if variable not in symbols:
            raise SymbolicError("the variable does not appear in the equation")
        target = _parse(result, symbols)
        var = symbols[variable]
        if var in target.free_symbols:
            raise SymbolicError("the result must not contain the variable being solved for")
        solutions = sympy.solve(lhs - rhs, var)
        return any(sympy.simplify(solution - target) == 0 for solution in solutions)
    except SymbolicError:
        raise
    except Exception as error:
        raise SymbolicError("could not check this step") from error
