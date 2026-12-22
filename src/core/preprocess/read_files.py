import json


def page_image_name(img_id):
    """Strip the numeric suffix added to formula IDs, keeping the page filename."""
    name = str(img_id) if img_id is not None else ''
    page, _, index = name.rpartition('_')
    return page if page and index.isdecimal() else name


def read_md_file(filepath):
    with open(filepath, 'r', encoding='utf-8') as file:
        content = file.read()
    
    return content 

def save_paired_result(preds, gts, save_path):
    save_result = []
    formula_id = 0
    for gt, pred in zip(gts, preds):
        save_result.append({ 
            "gt": gt,
            "pred": pred,
            "img_id": formula_id
        })
        formula_id += 1
    with open(save_path, 'w', encoding='utf-8') as f:
        json.dump(save_result, f, indent=4, ensure_ascii=False)