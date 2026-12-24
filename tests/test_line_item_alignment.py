"""Index alignment between the matcher's line lists and its item lists.

`get_gt_pred_lines` drops gt/pred entries whose normalized form is empty.
Everything downstream looks items up by the index of the *kept* lines, so the
returned item lists have to be filtered the same way.
"""

from src.core.matching.match import get_gt_pred_lines, match_gt2pred_simple
from src.core.matching.match_quick import match_gt2pred_quick


FORMULA = "E = m c^{2}"


def _pred(content, start, category='text_all', fine='text_block'):
    item = {'category_type': category, 'position': [start, start + len(content)],
            'content': content}
    if fine:
        item['fine_category_type'] = fine
    return item


def _gt_text(text, order, attribute=None):
    return {'category_type': 'text_block', 'text': text, 'order': order,
            'anno_id': order, 'attribute': attribute or {}}


def _page_items():
    gt_items = [
        _gt_text('Alpha beta gamma delta.', 1, {'text_language': 'text_english'}),
        {'category_type': 'equation_isolated', 'latex': FORMULA, 'order': 2,
         'anno_id': 2, 'attribute': {'formula_type': 'print'}},
        _gt_text('Epsilon zeta eta theta.', 3, {'text_language': 'text_english'}),
    ]
    # A markdown horizontal rule normalizes to the empty string and is dropped.
    pred_items = [
        _pred('---', 0),
        _pred('Alpha beta gamma delta.', 10),
        _pred(f'\\[{FORMULA}\\]', 50, 'equation_isolated', None),
        _pred('Epsilon zeta eta theta.', 80),
    ]
    return gt_items, pred_items


def test_dropped_pred_line_keeps_item_list_aligned():
    gt_items, pred_items = _page_items()
    *_, returned_pred_items = get_gt_pred_lines(gt_items, pred_items, None)
    assert [item['content'] for item in returned_pred_items] == [
        'Alpha beta gamma delta.', f'\\[{FORMULA}\\]', 'Epsilon zeta eta theta.'
    ]


def test_quick_match_reports_the_real_pred_category_and_position():
    gt_items, pred_items = _page_items()
    matches = sorted(match_gt2pred_quick(gt_items, pred_items, 'text_all', 'p.jpg'),
                     key=lambda item: str(item['gt_idx']))
    by_gt_category = {match['gt_category_type']: match for match in matches}

    formula = by_gt_category['equation_isolated']
    assert formula['pred'].strip('\\[] ') == FORMULA
    assert formula['pred_category_type'] == 'equation_isolated'
    assert formula['pred_position'] == 50

    positions = [match['pred_position'] for match in matches]
    assert positions == [10, 50, 80]


def test_simple_match_reports_the_real_pred_position():
    gt_items, pred_items = _page_items()
    matches, _ = match_gt2pred_simple(gt_items, pred_items, 'text_all', 'p.jpg')
    by_gt_category = {match['gt_category_type']: match for match in matches}
    assert by_gt_category['equation_isolated']['pred_position'] == 50
    reported = {match['pred_position'] for match in matches if match['pred_position'] != ''}
    assert reported <= {10, 50, 80}, 'no match may point at the dropped markdown rule'


def test_dropped_gt_line_keeps_attributes_with_the_right_block():
    """A gt block that normalizes to nothing must not shift the blocks after it."""
    gt_items = [
        _gt_text('***', 1, {'text_language': 'dropped'}),
        _gt_text('Alpha beta gamma delta.', 2, {'text_language': 'first'}),
        _gt_text('Epsilon zeta eta theta.', 3, {'text_language': 'second'}),
    ]
    pred_items = [_pred('Alpha beta gamma delta.', 0), _pred('Epsilon zeta eta theta.', 40)]

    matches = {match['gt']: match for match in
               match_gt2pred_quick(gt_items, pred_items, 'text_all', 'p.jpg')}

    first = matches['Alpha beta gamma delta.']
    second = matches['Epsilon zeta eta theta.']
    assert first['gt_attribute'] == [{'text_language': 'first'}]
    assert second['gt_attribute'] == [{'text_language': 'second'}]
    assert first['gt_position'] == [2]
    assert second['gt_position'] == [3]


def test_unhandled_gt_and_empty_table_do_not_shift_items():
    text = _gt_text('Alpha beta.', 2, {})
    *_, gt_items, pred_items = get_gt_pred_lines([{'category_type': 'figure'}, text], [], 'text_all')
    assert gt_items == [text]
    assert pred_items == []

    html = '<table><tr><td>Alpha</td></tr></table>'
    table = {'category_type': 'table', 'html': html}
    pred = {'content': html}
    *_, gt_items, pred_items = get_gt_pred_lines(
        [{'category_type': 'table', 'html': ''}, table], [{'content': ''}, pred], 'html_table'
    )
    assert gt_items == [table]
    assert pred_items == [pred]
