"""Whole-expression parser and Math-Verify comparator for the bounded subprocess."""

import json
import re
import sys
from time import perf_counter

from latex2sympy2_extended import latex2sympy
from latex2sympy2_extended.latex2sympy2 import ConversionConfig
from math_verify import verify
from sympy import Tuple, nan, zoo


_COMMANDS = {
    "frac", "dfrac", "tfrac", "sqrt", "cdot", "times", "div", "pi", "infty", "cup", "cap",
    "alpha", "beta", "gamma", "theta", "lambda", "mu", "phi", "omega",
}
_CONVERSION = ConversionConfig(interpret_as_mixed_fractions=False, lowercase_symbols=False)
_SYNTAX_ERRORS = ("missing ", "I expected ", "I don't understand this", "Nothing matched")


class InvalidMath(ValueError):
    pass


def _top_level_items(text: str) -> list[str]:
    depth = 0
    start = 0
    items = []
    for token in re.finditer(r"\\[{}]|\\.|[()\[\]{},]", text):
        char = token[0].lstrip("\\")
        if char in ("(", "[", "{"):
            depth += 1
        elif char in (")", "]", "}"):
            depth -= 1
            if depth < 0:
                return []
        elif token[0] == "," and depth == 0:
            items.append(text[start:token.start()])
            start = token.end()
    return [*items, text[start:]] if depth == 0 else []


def _parse_math(text: str):
    text = re.sub(r"\\(?:left|right)(?=\s*(?:[()\[\]|]|\\[{}]))", "", text.strip())
    commands = re.findall(r"\\([a-zA-Z]+)", text)
    if any(command not in _COMMANDS for command in commands):
        raise InvalidMath("unsupported LaTeX command or prose")
    plain = re.sub(r"\\[a-zA-Z]+|\\[{}]", "", text)
    if not text or not re.fullmatch(r"[a-zA-Z0-9 \t.,+*/^_()\[\]{}|\-]*", plain) or re.search(r"[a-zA-Z]{2,}", plain):
        raise InvalidMath("expected one mathematical expression without prose or relations")

    # A parenthesized comma list is an ordered tuple. The backend otherwise
    # interprets some pairs as intervals and others as tuples based on values.
    if text.startswith("(") and text.endswith(")"):
        items = _top_level_items(text[1:-1])
        if len(items) > 1:
            return Tuple(*(_parse_math(item) for item in items))
    if len(_top_level_items(text)) > 1 and not re.fullmatch(r"[+-]?[1-9][0-9]{0,2}(?:,[0-9]{3})+(?:\.[0-9]+)?", text):
        raise InvalidMath("comma-separated values require explicit tuple or set delimiters")

    try:
        # The backend grammar consumes EOF. Disable repairs and call it directly
        # because math_verify.parse searches for substrings and can retry the last equation.
        value = latex2sympy(text, normalization_config=None, conversion_config=_CONVERSION, is_real=True)
    except Exception as error:
        # The pinned backend raises plain Exception for ANTLR syntax diagnostics.
        if type(error) is Exception and str(error).startswith(_SYNTAX_ERRORS):
            raise InvalidMath(str(error).splitlines()[0]) from error
        raise
    if value.has(nan, zoo):
        raise InvalidMath("expression is undefined")
    return value


def _compare(left, right, *, bidirectional: bool) -> bool:
    if isinstance(left, Tuple) != isinstance(right, Tuple):
        return False
    options = {"strict": True, "raise_on_error": True, "timeout_seconds": None}
    forward = verify(left, right, **options)
    return forward and (not bidirectional or verify(right, left, **options))


def main() -> None:
    request = json.load(sys.stdin)
    started = perf_counter()
    try:
        values = [_parse_math(text) for text in request["answers"]]
    except InvalidMath as error:
        # Comparisons reparse previously accepted inputs. A failure here is a backend error.
        status = "invalid" if len(request["answers"]) == 1 else "evaluator_error"
        result = {"status": status, "reason": str(error)}
    except Exception as error:
        result = {"status": "evaluator_error", "reason": f"{type(error).__name__}: {str(error)[:300]}"}
    else:
        if len(values) == 1:
            result = {"status": "parsed"}
        else:
            try:
                equal = _compare(*values, bidirectional=request["bidirectional"])
                result = {"status": "equivalent" if equal else "different"}
            except Exception as error:
                result = {"status": "evaluator_error", "reason": f"{type(error).__name__}: {str(error)[:300]}"}
    result["compute_seconds"] = perf_counter() - started
    print(json.dumps(result))


if __name__ == "__main__":
    main()
