import json

from src.dataset.end2end_dataset import End2EndDataset


def _match_page(tmp_path, method):
    gt_path = tmp_path / 'gt.json'
    text = ['Alpha beta gamma.', 'Delta epsilon zeta.']
    blocks = [
        {'category_type': 'text_block', 'text': line, 'order': i, 'anno_id': i,
         'ignore': False, 'attribute': {}}
        for i, line in enumerate(text, 1)
    ]
    gt_path.write_text(json.dumps([{
        'page_info': {'image_path': 'page.jpg'},
        'layout_dets': blocks[::-1],
        'extra': {'relation': []},
    }]))
    (tmp_path / 'page.md').write_text('\n\n'.join(text))
    return End2EndDataset({'dataset': {
        'ground_truth': {'data_path': str(gt_path)},
        'prediction': {'data_path': str(tmp_path)},
        'match_method': method,
        'match_workers': 1,
    }}).samples


def test_simple_match_returns_one_match_per_paragraph(tmp_path):
    matches = _match_page(tmp_path, 'simple_match')['text_block'].samples
    assert len(matches) == 2
    assert [item['gt'] for item in matches] == ['Alpha beta gamma.', 'Delta epsilon zeta.']
    assert all(item['norm_pred'] == item['norm_gt'] for item in matches)


def test_no_split_keeps_the_combined_page_without_reading_order(tmp_path):
    page = _match_page(tmp_path, 'no_split')
    match, = page['text_block'].samples
    assert match['gt'] == 'Alpha beta gamma.\n\nDelta epsilon zeta.'
    assert match['norm_gt'] == match['norm_pred']
    assert page['reading_order'].samples == []
