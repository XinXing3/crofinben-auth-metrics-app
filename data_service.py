import csv
import json
import math
from collections import defaultdict
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
RESULTS_DIR = BASE_DIR / "Results_json"

# 16 datasets with high/low resource grouping, task group/type, language, and alias mapping
DATASET_DEFINITIONS = [
    {"dataset_id": "flare_fpb", "task": "FinSA", "task_type": "CLS", "language": "Eng", "dataset_key": "FPB", "full_name": "FinSA FPB", "resource_type": "高资源"},
    {"dataset_id": "flare_zh_fe", "task": "FinSA", "task_type": "CLS", "language": "Zho", "dataset_key": "FE", "full_name": "FinSA FE", "resource_type": "高资源"},
    {"dataset_id": "flare_idFinsent", "task": "FinSA", "task_type": "CLS", "language": "Ind", "dataset_key": "FinSent", "full_name": "FinSA FinSent", "resource_type": "低资源"},
    {"dataset_id": "flare_fbp", "task": "FinSA", "task_type": "CLS", "language": "May", "dataset_key": "MayFPB", "full_name": "FinSA MayFPB", "resource_type": "低资源"},
    {"dataset_id": "flare_sm_acl", "task": "FinSP", "task_type": "REA", "language": "Eng", "dataset_key": "ACL18", "full_name": "FinSP ACL18", "resource_type": "高资源"},
    {"dataset_id": "flare_zh_stocka", "task": "FinSP", "task_type": "REA", "language": "Zho", "dataset_key": "StockA", "full_name": "FinSP StockA", "resource_type": "高资源"},
    {"dataset_id": "flare_sm_cimkId", "task": "FinSP", "task_type": "REA", "language": "Ind", "dataset_key": "IndCIKM18", "full_name": "FinSP IndCIKM18", "resource_type": "低资源"},
    {"dataset_id": "flare_sm_aclPH", "task": "FinSP", "task_type": "REA", "language": "Fil", "dataset_key": "FilACL18", "full_name": "FinSP FilACL18", "resource_type": "低资源"},
    {"dataset_id": "flare_ectsum", "task": "FinTS", "task_type": "GEN", "language": "Eng", "dataset_key": "EDTSUM", "full_name": "FinTS EDTSUM", "resource_type": "高资源"},
    {"dataset_id": "flare_zh_na", "task": "FinTS", "task_type": "GEN", "language": "Zho", "dataset_key": "NA", "full_name": "FinTS NA", "resource_type": "高资源"},
    {"dataset_id": "flare_finURlsumId", "task": "FinTS", "task_type": "GEN", "language": "Ind", "dataset_key": "URLSum", "full_name": "FinTS URLSum", "resource_type": "低资源"},
    {"dataset_id": "flare_na", "task": "FinTS", "task_type": "GEN", "language": "Tha", "dataset_key": "ThaNA", "full_name": "FinTS ThaNA", "resource_type": "低资源"},
    {"dataset_id": "flare_headlines", "task": "FinTC", "task_type": "CLS", "language": "Eng", "dataset_key": "Headlines", "full_name": "FinTC Headlines", "resource_type": "高资源"},
    {"dataset_id": "flare_zh_nl", "task": "FinTC", "task_type": "CLS", "language": "Zho", "dataset_key": "NL", "full_name": "FinTC NL", "resource_type": "高资源"},
    {"dataset_id": "flare_idFinreviewsSent", "task": "FinTC", "task_type": "CLS", "language": "Ind", "dataset_key": "AppRevs", "full_name": "FinTC AppRevs", "resource_type": "低资源"},
    {"dataset_id": "flare_viFincl", "task": "FinTC", "task_type": "CLS", "language": "Vie", "dataset_key": "VieNL", "full_name": "FinTC VieNL", "resource_type": "低资源"},
]

DATASET_BY_ID = {d["dataset_id"]: d for d in DATASET_DEFINITIONS}
DATASET_BY_KEY = defaultdict(list)
for d in DATASET_DEFINITIONS:
    DATASET_BY_KEY[d["dataset_key"]].append(d)

RESOURCE_DATASETS = {
    "高资源": [d for d in DATASET_DEFINITIONS if d["resource_type"] == "高资源"],
    "低资源": [d for d in DATASET_DEFINITIONS if d["resource_type"] == "低资源"],
}

MODEL_NAMES = {
    'llama2-7b',
    'llama3-8b',
    'google-gemma',
    'bloomz-7b1',
    'llama2-7b-hf',
    'chatgpt-3.5',
    'gpt-4o-mini',
    'deepseek-v3',
    'deepseek',
    'qwen2-7b',
    'baichuan-7b',
    'baichuan2-7b-base',
    'chatglm2',
    'chatglm3',
    'qwen-7b',
    'internlm-7b',
    'seallm-7b-v2',
    'polylm-13b',
    'phogpt',
    'seallm-7b-v2.5',
    'seallm-7b-v3',
    'typhoon-7b',
    'cfgpt1-sft-7b-full',
    'disc-finllm-13b',
    'finma-7b',
}

GEN_DATASET_KEYS = {'NA', 'EDTSUM', 'URLSum', 'ThaNA'}
GEN_METRICS = ['rouge1', 'rouge2', 'rougeL', 'bert', 'bart']

HEADLINES_DATASET_KEYS = {'Headlines'}
HEADLINES_METRICS = ['avg_f1']


def parse_number(v):
    if v is None:
        return None
    if isinstance(v, (int, float)) and not math.isnan(v):
        return float(v)
    try:
        s = str(v).strip()
        if s == "":
            return None
        s = s.replace('%', '').replace(',', '')
        return float(s)
    except Exception:
        return None


def safe_float(v):
    try:
        if v is None:
            return None
        return float(v)
    except Exception:
        return None


def compute_gen_avg_score(entry):
    r1 = safe_float(entry.get('rouge1'))
    r2 = safe_float(entry.get('rouge2'))
    rL = safe_float(entry.get('rougeL'))
    bert = safe_float(entry.get('bert'))
    bart = safe_float(entry.get('bart'))

    if None in [r1, r2, rL, bert, bart]:
        return None
    return (r1 + r2 + rL + bert + (bart + 10) / 20.0) / 5.0


def compute_avg_score(entry, dataset_key=None):
    # Existing avg takes priority
    avg = safe_float(entry.get('avg'))
    if avg is not None:
        return avg

    if dataset_key in GEN_DATASET_KEYS or any(safe_float(entry.get(k)) is not None for k in GEN_METRICS):
        gen_avg = compute_gen_avg_score(entry)
        if gen_avg is not None:
            return gen_avg

    if dataset_key in HEADLINES_DATASET_KEYS:
        avg_f1 = safe_float(entry.get('avg_f1'))
        if avg_f1 is not None:
            return avg_f1

    acc = safe_float(entry.get('acc'))
    f1 = safe_float(entry.get('f1'))
    macro_f1 = safe_float(entry.get('macro_f1'))
    if acc is None or f1 is None or macro_f1 is None:
        return None
    return (acc + f1 + macro_f1) / 3.0


def get_dataset_by_id(dataset_id):
    return DATASET_BY_ID.get(dataset_id)


def get_datasets_by_key(dataset_key):
    return DATASET_BY_KEY.get(dataset_key, [])


def get_resource_type_from_path(resource_key):
    return {'SEA': '低资源', 'Mainstream': '高资源'}.get(resource_key, resource_key)


def dataset_key_from_name(name):
    if '~' in name:
        parts = name.split('~')
        if len(parts) >= 2 and parts[1]:
            return parts[1]
        return parts[0]
    return name


def parse_results_txt(resource_type, model_name):
    p = RESULTS_DIR / resource_type / model_name / 'results.txt'
    if not p.exists():
        return None

    blocks = {}
    current_dataset = None
    in_table = False
    with p.open('r', encoding='utf-8', errors='ignore') as f:
        for raw_line in f:
            line = raw_line.strip()
            if not line:
                continue
            if not line.startswith('|') and ' ' not in line and line.startswith('flare_'):
                current_dataset = line
                blocks[current_dataset] = {}
                in_table = False
                continue
            if line.startswith('|') and 'Metric' in line and 'Value' in line:
                in_table = True
                continue
            if in_table and line.startswith('|') and '|' in line:
                parts = [p.strip() for p in line.strip('|').split('|')]
                if len(parts) >= 4:
                    maybe_dataset = parts[0]
                    if maybe_dataset and maybe_dataset.startswith('flare_'):
                        current_dataset = maybe_dataset
                        blocks.setdefault(current_dataset, {})
                    if not current_dataset:
                        continue
                    metric = parts[2]
                    value = parts[3]
                    if not metric or set(metric) <= {'-'}:
                        continue
                    if metric.lower() in ['task', 'version', 'metric', 'value']:
                        continue
                    try:
                        value_num = float(value)
                    except Exception:
                        value_num = None
                    blocks[current_dataset][metric] = value_num
    return blocks


def parse_results_csv(csv_path='Results_json/results.csv'):
    csv_file = BASE_DIR / csv_path
    if not csv_file.exists():
        return None

    with open(csv_file, newline='', encoding='utf-8') as f:
        reader = csv.reader(f)
        rows = list(reader)

    if len(rows) < 4:
        return None

    dataset_row = rows[2]
    dataset_column_map = {}
    for idx, cell in enumerate(dataset_row):
        key = cell.strip()
        if key in [d['dataset_key'] for d in DATASET_DEFINITIONS] and key not in dataset_column_map:
            dataset_column_map[key] = idx

    model_data = {}
    current_model = None
    model_row_offset = 0

    # 生成任务NA/EDTSUM/URLSum/ThaNA的指标行，在原CSV里通过acc/missing/f1/macro_f1/空白行表示
    gen_metric_from_row = {'acc': 'rouge1', 'missing': 'rouge2', 'f1': 'rougeL', 'macro_f1': 'bert'}

    for row in rows[4:]:
        if not row:
            continue
        first_cell = row[0].strip() if len(row) > 0 else ''
        metric_name = row[1].strip().lower() if len(row) > 1 else ''

        if first_cell and first_cell.lower() in MODEL_NAMES:
            current_model = first_cell
            model_data.setdefault(current_model, {})
            model_row_offset = 1

            # 模型行的数据（第一行）
            if metric_name in ['acc', 'f1', 'macro_f1', 'missing']:
                for ds, col in dataset_column_map.items():
                    value = parse_number(row[col]) if col < len(row) and row[col].strip() != '' else None
                    if ds in GEN_DATASET_KEYS:
                        model_data[current_model].setdefault(gen_metric_from_row[metric_name], {})[ds] = value
                    elif ds in HEADLINES_DATASET_KEYS and metric_name == 'acc':
                        model_data[current_model].setdefault('avg_f1', {})[ds] = value
                    else:
                        model_data[current_model].setdefault(metric_name, {})[ds] = value
            continue

        if not current_model:
            continue

        model_row_offset += 1

        # 生成任务中，第5行是 bart；第6行是 avg
        if model_row_offset == 5 and first_cell == '' and metric_name == '':
            for ds, col in dataset_column_map.items():
                if ds in GEN_DATASET_KEYS:
                    value = parse_number(row[col]) if col < len(row) and row[col].strip() != '' else None
                    model_data[current_model].setdefault('bart', {})[ds] = value
            continue

        if model_row_offset == 6:
            values = {}
            for ds, col in dataset_column_map.items():
                if ds in GEN_DATASET_KEYS:
                    r1 = model_data[current_model].get('rouge1', {}).get(ds)
                    r2 = model_data[current_model].get('rouge2', {}).get(ds)
                    rL = model_data[current_model].get('rougeL', {}).get(ds)
                    bert = model_data[current_model].get('bert', {}).get(ds)
                    bart = model_data[current_model].get('bart', {}).get(ds)
                    if None not in [r1, r2, rL, bert, bart]:
                        values[ds] = (r1 + r2 + rL + bert + (bart + 10.0) / 20.0) / 5.0
                    else:
                        values[ds] = parse_number(row[col]) if col < len(row) and row[col].strip() != '' else None
                elif ds in HEADLINES_DATASET_KEYS:
                    avg_f1 = model_data[current_model].get('avg_f1', {}).get(ds)
                    values[ds] = avg_f1 if avg_f1 is not None else parse_number(row[col]) if col < len(row) and row[col].strip() != '' else None
                else:
                    values[ds] = parse_number(row[col]) if col < len(row) and row[col].strip() != '' else None
            model_data[current_model]['avg'] = values
            continue

        if metric_name in ['acc', 'f1', 'macro_f1', 'missing']:
            for ds, col in dataset_column_map.items():
                value = parse_number(row[col]) if col < len(row) and row[col].strip() != '' else None
                if ds in GEN_DATASET_KEYS:
                    model_data[current_model].setdefault(gen_metric_from_row[metric_name], {})[ds] = value
                else:
                    model_data[current_model].setdefault(metric_name, {})[ds] = value
            continue

        if metric_name in GEN_METRICS:
            for ds, col in dataset_column_map.items():
                value = parse_number(row[col]) if col < len(row) and row[col].strip() != '' else None
                model_data[current_model].setdefault(metric_name, {})[ds] = value
            continue

        # 其他可能出现的生成指标（如果CSV里直接写rouge1/rouge2等）
        if metric_name in GEN_METRICS:
            for ds, col in dataset_column_map.items():
                value = parse_number(row[col]) if col < len(row) and row[col].strip() != '' else None
                model_data[current_model].setdefault(metric_name, {})[ds] = value
            continue

        # 非生成任务常规指标
        if metric_name in ['acc', 'f1', 'macro_f1', 'missing']:
            # 已在上面处理
            continue

    return model_data, dataset_column_map

    return model_data, dataset_column_map


def load_leaderboard_data():
    models = defaultdict(lambda: defaultdict(lambda: defaultdict(dict)))
    metrics_index = []

    for path in RESULTS_DIR.rglob('*.json'):
        rel = path.relative_to(RESULTS_DIR)
        parts = rel.parts
        if len(parts) < 2:
            continue

        resource_key = parts[0]
        model = parts[1] if len(parts) > 1 else 'unknown'
        dataset_name = dataset_key_from_name(parts[-1].replace('.json', ''))
        resource_type = get_resource_type_from_path(resource_key)

        with open(path, 'r', encoding='utf-8', errors='ignore') as f:
            try:
                obj = json.load(f)
            except Exception:
                continue

        dataset_candidates = get_datasets_by_key(dataset_name)
        dataset_id = None
        dataset_task = None
        dataset_task_type = None
        dataset_language = None

        if dataset_candidates:
            match = next((d for d in dataset_candidates if d['resource_type'] == resource_type), dataset_candidates[0])
            dataset_id = match['dataset_id']
            dataset_task = match['task']
            dataset_task_type = match['task_type']
            dataset_language = match['language']

        row = {
            'resource_type': resource_type,
            'model': model,
            'dataset': dataset_name,
            'dataset_id': dataset_id,
            'task': dataset_task,
            'task_type': dataset_task_type,
            'language': dataset_language,
            'file': str(path.relative_to(BASE_DIR)),
            'row_count': None,
            'acc': None,
            'f1': None,
            'macro_f1': None,
            'mcc': None,
            'missing': None,
            'source_type': None,
        }
        if dataset_name in GEN_DATASET_KEYS:
            for m in GEN_METRICS:
                row[m] = None
            row['avg'] = None
        if dataset_name in HEADLINES_DATASET_KEYS:
            for m in HEADLINES_METRICS:
                row[m] = None
            row['avg'] = None

        if isinstance(obj, dict) and 'results' in obj:
            row['source_type'] = 'summary'
            res = obj['results']
            if isinstance(res, dict) and dataset_name in res:
                m = res[dataset_name]
                if isinstance(m, dict):
                    row.update({k: parse_number(m.get(k)) for k in ['acc', 'f1', 'macro_f1', 'mcc', 'missing']})
                    if dataset_name in GEN_DATASET_KEYS:
                        row.update({k: parse_number(m.get(k)) for k in GEN_METRICS})
                    if dataset_name in HEADLINES_DATASET_KEYS:
                        row.update({k: parse_number(m.get(k)) for k in HEADLINES_METRICS})
            else:
                for inner in res.values():
                    if isinstance(inner, dict):
                        row.update({k: parse_number(inner.get(k)) for k in ['acc', 'f1', 'macro_f1', 'mcc', 'missing']})
                        if dataset_name in GEN_DATASET_KEYS:
                            row.update({k: parse_number(inner.get(k)) for k in GEN_METRICS})
                        if dataset_name in HEADLINES_DATASET_KEYS:
                            row.update({k: parse_number(inner.get(k)) for k in HEADLINES_METRICS})
                        break

        elif isinstance(obj, list):
            row['source_type'] = 'record_list'
            row['row_count'] = len(obj)
            acc_list = []
            f1_list = []
            for e in obj:
                if not isinstance(e, dict):
                    continue
                acc = parse_number(e.get('acc'))
                if acc is not None:
                    acc_list.append(acc)
                f1 = parse_number(e.get('f1'))
                if f1 is not None:
                    f1_list.append(f1)
            if acc_list:
                row['acc'] = sum(acc_list) / len(acc_list)
            if f1_list:
                row['f1'] = sum(f1_list) / len(f1_list)

        else:
            row['source_type'] = 'unknown'

        if dataset_name in GEN_DATASET_KEYS and row.get('avg') is None:
            row['avg'] = compute_gen_avg_score(row)
        if dataset_name in HEADLINES_DATASET_KEYS and row.get('avg') is None:
            row['avg'] = safe_float(row.get('avg_f1'))

        models[resource_type][model][dataset_name] = row
        metrics_index.append(row)

    return models, metrics_index


def load_leaderboard_data_from_csv(csv_path='Results_json/results.csv'):
    csv_result = parse_results_csv(csv_path)
    if csv_result is None:
        return None

    model_data, dataset_column_map = csv_result
    models = defaultdict(lambda: defaultdict(lambda: defaultdict(dict)))
    metrics_index = []

    for model, metrics in model_data.items():
        for dataset_key in dataset_column_map.keys():
            dataset_candidates = get_datasets_by_key(dataset_key)
            if not dataset_candidates:
                continue

            # dataset_key in current definitions maps to a single canonical dataset.
            meta = dataset_candidates[0]
            resource_type = meta.get('resource_type')

            row = {
                'resource_type': resource_type,
                'model': model,
                'dataset': dataset_key,
                'dataset_id': meta.get('dataset_id'),
                'task': meta.get('task'),
                'task_type': meta.get('task_type'),
                'language': meta.get('language'),
                'file': str(Path(csv_path)),
                'row_count': None,
                'acc': metrics.get('acc', {}).get(dataset_key),
                'f1': metrics.get('f1', {}).get(dataset_key),
                'macro_f1': metrics.get('macro_f1', {}).get(dataset_key),
                'mcc': None,
                'missing': metrics.get('missing', {}).get(dataset_key),
                'source_type': 'csv',
                'avg': metrics.get('avg', {}).get(dataset_key),
            }

            if dataset_key in GEN_DATASET_KEYS:
                for metric_name in GEN_METRICS:
                    row[metric_name] = metrics.get(metric_name, {}).get(dataset_key)

            if dataset_key in HEADLINES_DATASET_KEYS:
                row['avg_f1'] = metrics.get('avg_f1', {}).get(dataset_key)

            if row['avg'] is None:
                row['avg'] = compute_avg_score(row, dataset_key)

            models[resource_type][model][dataset_key] = row
            metrics_index.append(row)

    return models, metrics_index


def get_model_dataset_metrics(resource_type, model_name, dataset_key):
    models, _ = load_leaderboard_data()
    return models.get(resource_type, {}).get(model_name, {}).get(dataset_key)


def get_model_dataset_avg(resource_type, model_name, dataset_key):
    row = get_model_dataset_metrics(resource_type, model_name, dataset_key)
    if not row:
        return None
    avg = safe_float(row.get('avg'))
    if avg is not None:
        return avg
    # 可能无 avg，使用级联指标计算
    return compute_avg_score(row, dataset_key)


def get_topk_from_csv(dataset_key, metric='avg', k=10):
    csv_result = parse_results_csv('Results_json/results.csv')
    if csv_result is None:
        return None
    model_data, dataset_column_map = csv_result

    dataset_name = dataset_key
    if dataset_key.startswith('flare_'):
        map_id_to_key = {d['dataset_id']: d['dataset_key'] for d in DATASET_DEFINITIONS}
        dataset_name = map_id_to_key.get(dataset_key, dataset_key)

    if dataset_name not in dataset_column_map:
        return []

    # 根据数据集类型设置允许的指标
    if dataset_name in GEN_DATASET_KEYS:
        allowed_metrics = ['rouge1', 'rouge2', 'rougeL', 'bert', 'bart', 'avg']
    elif dataset_name in HEADLINES_DATASET_KEYS:
        allowed_metrics = ['avg_f1', 'avg']
    else:
        allowed_metrics = ['acc', 'f1', 'macro_f1', 'avg']

    rows = []
    for model, metrics in model_data.items():
        acc = metrics.get('acc', {}).get(dataset_name)
        f1 = metrics.get('f1', {}).get(dataset_name)
        macro_f1 = metrics.get('macro_f1', {}).get(dataset_name)
        rouge1 = metrics.get('rouge1', {}).get(dataset_name)
        rouge2 = metrics.get('rouge2', {}).get(dataset_name)
        rougeL = metrics.get('rougeL', {}).get(dataset_name)
        bert = metrics.get('bert', {}).get(dataset_name)
        bart = metrics.get('bart', {}).get(dataset_name)
        avg_f1 = metrics.get('avg_f1', {}).get(dataset_name)
        avg_val = metrics.get('avg', {}).get(dataset_name)

        if avg_val is None:
            if dataset_name in GEN_DATASET_KEYS and None not in [rouge1, rouge2, rougeL, bert, bart]:
                avg_val = (rouge1 + rouge2 + rougeL + bert + (bart + 10.0) / 20.0) / 5.0
            elif dataset_name in HEADLINES_DATASET_KEYS and avg_f1 is not None:
                avg_val = avg_f1
            elif acc is not None and f1 is not None and macro_f1 is not None:
                avg_val = (acc + f1 + macro_f1) / 3.0

        if avg_val is None and metric == 'avg':
            continue

        val = {
            'model': model,
            'dataset': dataset_name,
        }

        # 根据数据集类型添加相关指标
        if dataset_name in GEN_DATASET_KEYS:
            potential_metrics = {
                'rouge1': rouge1,
                'rouge2': rouge2,
                'rougeL': rougeL,
                'bert': bert,
                'bart': bart,
                'avg': avg_val,
            }
        elif dataset_name in HEADLINES_DATASET_KEYS:
            potential_metrics = {
                'avg_f1': avg_f1,
                'avg': avg_val,
            }
        else:
            potential_metrics = {
                'acc': acc,
                'f1': f1,
                'macro_f1': macro_f1,
                'avg': avg_val,
            }

        # 只添加非None的指标
        for key, value in potential_metrics.items():
            if value is not None:
                val[key] = value

        if metric in val and val[metric] is not None:
            rows.append(val)

    if metric not in allowed_metrics:
        metric = 'avg'

    rows = sorted(rows, key=lambda r: r[metric], reverse=True)
    return rows[:k]
