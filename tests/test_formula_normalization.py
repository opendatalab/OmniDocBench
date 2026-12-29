from src.core.matching import match_gt2pred_quick
from src.core.preprocess import normalized_formula


def test_distinct_subscripts_have_nonzero_edit_distance():
    gt = [{"category_type": "equation_isolated", "latex": r"x_{l}", "order": 1}]
    pred = [
        {"category_type": "equation_isolated", "content": r"x_{r}", "position": [0, 5]}
    ]

    (match,) = match_gt2pred_quick(gt, pred, "formula", "page.png")

    assert match["edit"] == 1 / 3


def test_braced_variables_survive_normalization():
    assert normalized_formula(r"\frac{l}{r}") != normalized_formula(r"\frac{r}{l}")
    assert normalized_formula(r"x^{c}") == normalized_formula("x^c")


def test_array_column_spec_is_still_ignored():
    formula = r"\begin{array} {l|cr} x_{l} & y & z \end{array}"
    assert normalized_formula(formula) == normalized_formula("x_lyz")


def test_positioned_array_keeps_its_first_cell():
    left = r"\begin{array}[t]{l}{r}\end{array}"
    right = r"\begin{array}[t]{r}r\end{array}"
    assert normalized_formula(left) == normalized_formula(right)
