import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
RESULTS_DIR = BASE_DIR / 'Results_json'

# Output fields for classification tasks (multi-class classification)
CLASSIFICATION_FIELDS = ['doc_id', 'prompt_0', 'logit_0', 'truth', 'acc', 'missing', 'f1', 'macro_f1', 'mcc']

# Output fields for generation tasks (summarization, title generation, etc.)
GENERATION_FIELDS = ['doc_id', 'prompt_0', 'logit_0', 'truth', 'rouge1', 'rouge2', 'rougeL', 'bert_score_f1', 'bart_score']

# SEA 中部分闭源模型只提供聚合结果，不提供逐条样本输出，查询时跳过。
SEA_EXCLUDED_MODELS = {'deepseek', 'deepseek-v3', 'gpt-4o', 'gpt-4o-mini'}


def _normalize_query_text(query_text):
    """Normalize query text to string to avoid type errors during matching."""
    if isinstance(query_text, (list, tuple)):
        if len(query_text) == 1:
            return str(query_text[0])
        return ' '.join(str(x) for x in query_text)
    if query_text is not None and not isinstance(query_text, str):
        return str(query_text)
    return query_text


def _coerce_limit(limit, default=50):
    """Coerce limit to a positive integer with a safe default."""
    try:
        value = int(limit)
    except Exception:
        value = default
    # limit <= 0 means no limit
    if value <= 0:
        value = 0
    return value


def _build_output_row(item, output_fields, resource_type=None):
    """Build output row while keeping backward compatibility.

    Mainstream: keep historical fixed-field behavior.
    SEA: keep fixed fields first, and append extra metric fields to avoid losing SEA-specific metrics.
    """
    row = {}
    for key in output_fields:
        if key in item:
            row[key] = item.get(key)

    if str(resource_type).lower() == 'sea':
        # 扩增 SEA 指标：保留原有字段后，追加该样本中的其他字段。
        for key, value in item.items():
            if key not in row:
                row[key] = value

    return row


def _query_records_from_path(json_path, query_field='prompt_0', query_text=None, limit=50, resource_type=None):
    """Query records from one JSON file path.

    Returns:
        None if file does not exist, otherwise a list (possibly empty).
    """
    if not json_path.exists():
        return None

    with json_path.open('r', encoding='utf-8', errors='ignore') as f:
        try:
            obj = json.load(f)
        except Exception:
            return []

    if not isinstance(obj, list):
        return []

    limit = _coerce_limit(limit)
    query_text = _normalize_query_text(query_text)

    # Detect task type from the first item
    task_type = None
    if obj:
        task_type = _detect_task_type(obj[0])

    # Select output fields based on task type
    if task_type == 'generation':
        output_fields = GENERATION_FIELDS
    else:
        # Default to classification fields
        output_fields = CLASSIFICATION_FIELDS

    rows = []
    for item in obj:
        if not isinstance(item, dict):
            continue

        if query_field not in item:
            continue

        if query_text is not None and query_text != '':
            if query_text not in str(item.get(query_field, '')):
                continue

        # Only include fields that exist in the output fields list and in the item
        row = _build_output_row(item, output_fields, resource_type=resource_type)

        rows.append(row)
        if limit > 0 and len(rows) >= limit:
            break

    return rows


def _detect_task_type(data_item):
    """
    Detect whether the data item is from a classification or generation task.
    
    Returns:
        'classification' if the item has 'acc' field
        'generation' if the item has 'rouge1' field
        None if unable to detect
    """
    if not isinstance(data_item, dict):
        return None
    
    if 'acc' in data_item:
        return 'classification'
    elif 'rouge1' in data_item:
        return 'generation'
    
    return None


def query_json_records(resource_type, model_name, dataset_key, query_field='prompt_0', query_text=None, limit=50):
    """
    Query JSON records from a dataset file, supporting both classification and generation tasks.
    
    Args:
        resource_type: 'SEA', 'Mainstream', etc.
        model_name: Model name directory
        dataset_key: Dataset file name (without .json extension)
        query_field: Field to match on (default 'prompt_0')
        query_text: Text to match within the query_field (substring matching)
        limit: Maximum number of results to return (default 50)
    
    Returns:
        List of records with appropriate fields based on task type, or None if file not found
    """
    json_path = RESULTS_DIR / resource_type / model_name / f'{dataset_key}.json'

    # SEA 中闭源模型无逐条输出，直接返回空结果，保持接口结构不变。
    if str(resource_type).lower() == 'sea' and str(model_name).strip().lower() in SEA_EXCLUDED_MODELS:
        return []

    return _query_records_from_path(
        json_path=json_path,
        query_field=query_field,
        query_text=query_text,
        limit=limit,
        resource_type=resource_type,
    )


def query_json_records_all_models(resource_type, dataset_key, query_field='prompt_0', query_text=None, limit=50):
    """Query JSON records for one dataset across all models under a resource type.

    Args:
        resource_type: 'SEA', 'Mainstream', etc.
        dataset_key: Dataset file name (without .json extension)
        query_field: Field to match on (default 'prompt_0')
        query_text: Text to match within the query_field (substring matching)
        limit: Maximum number of records per model

    Returns:
        None if resource folder does not exist, else list of model query results.
        Each item contains: model_name, count, records.
    """
    resource_dir = RESULTS_DIR / resource_type
    if not resource_dir.exists() or not resource_dir.is_dir():
        return None

    rows_by_model = []
    limit = _coerce_limit(limit)
    query_text = _normalize_query_text(query_text)

    for model_dir in sorted(resource_dir.iterdir(), key=lambda p: p.name.lower()):
        if not model_dir.is_dir():
            continue

        if str(resource_type).lower() == 'sea' and model_dir.name.strip().lower() in SEA_EXCLUDED_MODELS:
            continue

        json_path = model_dir / f'{dataset_key}.json'
        rows = _query_records_from_path(
            json_path=json_path,
            query_field=query_field,
            query_text=query_text,
            limit=limit,
            resource_type=resource_type,
        )

        # Skip models without this dataset or without any matching rows.
        if not rows:
            continue

        rows_by_model.append({
            'model_name': model_dir.name,
            'count': len(rows),
            'records': rows,
        })

    return rows_by_model


def get_prompt_examples_all_models(resource_type, dataset_key, query_field='prompt_0', limit=20, per_model_limit=5):
    """Get distinct prompt examples across models for a dataset.

    Returns:
        None if resource folder does not exist, otherwise a list of prompt strings.
    """
    resource_dir = RESULTS_DIR / resource_type
    if not resource_dir.exists() or not resource_dir.is_dir():
        return None

    limit = _coerce_limit(limit, default=20)
    per_model_limit = _coerce_limit(per_model_limit, default=5)

    prompts = []
    seen = set()

    for model_dir in sorted(resource_dir.iterdir(), key=lambda p: p.name.lower()):
        if not model_dir.is_dir():
            continue

        if str(resource_type).lower() == 'sea' and model_dir.name.strip().lower() in SEA_EXCLUDED_MODELS:
            continue

        json_path = model_dir / f'{dataset_key}.json'
        if not json_path.exists():
            continue

        with json_path.open('r', encoding='utf-8', errors='ignore') as f:
            try:
                obj = json.load(f)
            except Exception:
                continue

        if not isinstance(obj, list):
            continue

        collected = 0
        for item in obj:
            if not isinstance(item, dict):
                continue

            value = item.get(query_field)
            if value is None:
                continue

            text = str(value).strip()
            if not text or text in seen:
                continue

            seen.add(text)
            prompts.append(text)
            collected += 1

            if per_model_limit > 0 and collected >= per_model_limit:
                break
            if limit > 0 and len(prompts) >= limit:
                return prompts

    return prompts
