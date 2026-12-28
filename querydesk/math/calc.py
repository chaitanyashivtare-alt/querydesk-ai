"""A small, safe calculator for the arithmetic in solution steps.

Only numbers, + - * / ^ (power), brackets and sqrt(...) are allowed. Anything
else is rejected, so the model's text is never run as Python.
"""

from __future__ import annotations

import ast
import math
import operator

MAX_EXPONENT = 100
MAX_LENGTH = 200

_BINARY = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
}
_UNARY = {ast.UAdd: operator.pos, ast.USub: operator.neg}


class CalculationError(ValueError):
    """The expression is not allowed or cannot be calculated."""


def evaluate(expression: str) -> float:
    text = expression.strip().replace("^", "**").replace("×", "*").replace("÷", "/")
    if not text or len(text) > MAX_LENGTH:
        raise CalculationError("expression is empty or too long")
    try:
        tree = ast.parse(text, mode="eval")
    except SyntaxError as error:
        raise CalculationError("expression is not valid arithmetic") from error
    return float(_eval(tree.body))


def _eval(node: ast.AST) -> float:
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return node.value
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY:
        return _UNARY[type(node.op)](_eval(node.operand))
    if isinstance(node, ast.BinOp) and type(node.op) in _BINARY:
        left = _eval(node.left)
        right = _eval(node.right)
        if isinstance(node.op, ast.Div) and right == 0:
            raise CalculationError("division by zero")
        if isinstance(node.op, ast.Pow) and abs(right) > MAX_EXPONENT:
            raise CalculationError("exponent is too large")
        try:
            result = _BINARY[type(node.op)](left, right)
        except (OverflowError, ZeroDivisionError) as error:
            raise CalculationError("result is out of range") from error
        if isinstance(result, complex):
            raise CalculationError("result is not a real number")
        return result
    if (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "sqrt"
        and len(node.args) == 1
        and not node.keywords
    ):
        value = _eval(node.args[0])
        if value < 0:
            raise CalculationError("square root of a negative number")
        return math.sqrt(value)
    raise CalculationError("expression uses something that is not allowed")


def format_number(value: float) -> str:
    """Show whole numbers without decimals, and other numbers to six significant figures."""
    if value == int(value) and abs(value) < 1e15:
        return str(int(value))
    return f"{value:.6g}"
