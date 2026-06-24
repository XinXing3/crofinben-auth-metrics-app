import json
import hashlib
import pandas as pd
import ast
import os
import csv
import re
from datetime import datetime
import requests
from bs4 import BeautifulSoup
from extensions import db
from models.import_batch import ImportBatch
from models.model_result import ModelResult
from models.sample import Sample
from models.leaderboard import Leaderboard
from models.task import Task
from models.task_type import TaskType
from models.dataset import Dataset
from models.language import Language
from models.llm_model import LlmModel
from models.metric import Metric
from models.configs import TaskDatasetConfig, TaskDatasetMetricConfig
from models.data_pool_entry import DataPoolEntry

class ImportService:
    _METRIC_ALIAS_CONFIG_CACHE = None
    _METRIC_ALIAS_INDEX_CACHE = None
    # 缓存 organization -> logo_src，避免重复抓取
    _ORG_LOGO_CACHE = {}

    @staticmethod
    def canonical_task_type_name(task_type_name):
        key = ImportService._preprocess_metric_name(task_type_name)
        if key in ("cls", "classification"):
            return "classification"
        if key in ("gen", "generation"):
            return "generation"
        if key in ("rea", "reasoning", "reason"):
            return "reasoning"
        return "" if task_type_name is None else str(task_type_name).strip()

    @staticmethod
    def _preprocess_metric_name(raw_name):
        s = "" if raw_name is None else str(raw_name).strip()
        if not s:
            return ""
        s = s.lower()
        s = s.replace("-", "_").replace(" ", "")
        s = re.sub(r"[^\w]+", "", s)
        return s

    @staticmethod
    def _load_metric_alias_config():
        if ImportService._METRIC_ALIAS_CONFIG_CACHE is not None:
            return ImportService._METRIC_ALIAS_CONFIG_CACHE

        cfg_path = os.path.join(os.path.dirname(__file__), "..", "config", "metric_alias_mapping.json")
        cfg = {"task_type_mapping": {}, "global_alias": []}
        try:
            if os.path.exists(cfg_path):
                cfg = json.loads(open(cfg_path, "r", encoding="utf-8").read())
        except Exception:
            cfg = {"task_type_mapping": {}, "global_alias": []}

        ImportService._METRIC_ALIAS_CONFIG_CACHE = cfg
        return cfg

    @staticmethod
    def _build_metric_alias_index():
        if ImportService._METRIC_ALIAS_INDEX_CACHE is not None:
            return ImportService._METRIC_ALIAS_INDEX_CACHE

        cfg = ImportService._load_metric_alias_config()
        index = {"task": {}, "global": {}}

        task_map = cfg.get("task_type_mapping") or {}
        for task_key, task_cfg in task_map.items():
            tkey = ImportService._preprocess_metric_name(task_key)
            if not tkey:
                continue
            index["task"].setdefault(tkey, {})
            metrics = (task_cfg or {}).get("standard_metrics") or []
            for m in metrics:
                std = ImportService._preprocess_metric_name((m or {}).get("standard_name"))
                if not std:
                    continue
                aliases = (m or {}).get("alias_list") or []
                for a in aliases:
                    ak = ImportService._preprocess_metric_name(a)
                    if ak:
                        index["task"][tkey][ak] = std
                index["task"][tkey][std] = std

        for m in (cfg.get("global_alias") or []):
            std = ImportService._preprocess_metric_name((m or {}).get("standard_name"))
            if not std:
                continue
            aliases = (m or {}).get("alias_list") or []
            for a in aliases:
                ak = ImportService._preprocess_metric_name(a)
                if ak:
                    index["global"][ak] = std
            index["global"][std] = std

        ImportService._METRIC_ALIAS_INDEX_CACHE = index
        return index

    @staticmethod
    def normalize_metric_name(raw_metric, task_type_name):
        task_type_name = ImportService.canonical_task_type_name(task_type_name)
        processed = ImportService._preprocess_metric_name(raw_metric)
        if not processed:
            return ""

        task_key = ImportService._preprocess_metric_name(task_type_name)
        idx = ImportService._build_metric_alias_index()
        if task_key and task_key in idx["task"]:
            std = idx["task"][task_key].get(processed)
            if std:
                return std

        std = idx["global"].get(processed)
        if std:
            return std

        return processed

    @staticmethod
    def normalize_metrics_dict(metrics_dict, task_type_name):
        raw_to_std = {}
        normalized = {}
        duplicates = {}

        for raw_name, raw_value in (metrics_dict or {}).items():
            std = ImportService.normalize_metric_name(raw_name, task_type_name)
            if not std:
                continue
            raw_to_std[str(raw_name)] = std
            if std == "avg":
                continue
            if std in normalized:
                duplicates.setdefault(std, []).append(str(raw_name))
                continue
            normalized[std] = raw_value

        return normalized, raw_to_std, duplicates

    @staticmethod
    def metric_query_candidates(raw_metric, task_type_name=""):
        raw = "" if raw_metric is None else str(raw_metric).strip()
        std = ImportService.normalize_metric_name(raw_metric, task_type_name)
        cfg = ImportService._load_metric_alias_config()

        def collect_variants(s):
            out = set()
            if s is None:
                return out
            v = str(s).strip()
            if not v:
                return out
            out.add(v)
            out.add(v.lower())
            out.add(v.replace("-", "_"))
            out.add(v.replace("_", "-"))
            out.add(v.lower().replace("-", "_"))
            out.add(v.lower().replace("_", "-"))
            return out

        candidates = set()
        candidates |= collect_variants(raw)
        candidates |= collect_variants(std)

        target_std = ImportService._preprocess_metric_name(std)

        for task_cfg in (cfg.get("task_type_mapping") or {}).values():
            for m in ((task_cfg or {}).get("standard_metrics") or []):
                sname = ImportService._preprocess_metric_name((m or {}).get("standard_name"))
                if not sname or sname != target_std:
                    continue
                candidates |= collect_variants((m or {}).get("standard_name"))
                for a in (m or {}).get("alias_list") or []:
                    candidates |= collect_variants(a)

        for m in (cfg.get("global_alias") or []):
            sname = ImportService._preprocess_metric_name((m or {}).get("standard_name"))
            if not sname or sname != target_std:
                continue
            candidates |= collect_variants((m or {}).get("standard_name"))
            for a in (m or {}).get("alias_list") or []:
                candidates |= collect_variants(a)

        candidates = [c for c in candidates if c and str(c).strip()]
        candidates.sort(key=lambda x: (len(str(x)), str(x).lower()))
        return candidates

    @staticmethod
    def _normalize_language_name(language_name):
        s = '' if language_name is None else str(language_name).strip()
        if not s:
            return "Unknown"

        key = s.replace('-', '_').upper()

        code_map = {
            "EN": "English",
            "ENG": "English",
            "ZH": "Chinese",
            "ZHS": "Chinese",
            "ZHT": "Chinese",
            "CN": "Chinese",
            "ID": "Indonesian",
            "IND": "Indonesian",
            "TH": "Thai",
            "THA": "Thai",
            "VI": "Vietnamese",
            "VIE": "Vietnamese",
            "MS": "Malay",
            "MAY": "Malay",
            "TL": "Filipino",
            "FIL": "Filipino",
            "PH": "Filipino",
            "MY": "Burmese",
            "BUR": "Burmese",
            "KM": "Khmer",
            "KHM": "Khmer",
            "LO": "Lao",
            "LAO": "Lao",
        }
        if key in code_map:
            return code_map[key]

        lower = s.lower()
        alias_map = {
            "unknown": "Unknown",
            "english": "English",
            "英文": "English",
            "chinese": "Chinese",
            "mandarin": "Chinese",
            "中文": "Chinese",
            "汉语": "Chinese",
            "zn": "Chinese",
            "indonesian": "Indonesian",
            "bahasa indonesia": "Indonesian",
            "thai": "Thai",
            "vietnamese": "Vietnamese",
            "malay": "Malay",
            "filipino": "Filipino",
            "tagalog": "Filipino",
            "burmese": "Burmese",
            "myanmar": "Burmese",
            "khmer": "Khmer",
            "lao": "Lao",
        }
        if lower in alias_map:
            return alias_map[lower]

        if s.isalpha() and len(s) <= 30:
            if lower in ("avg",):
                return "Unknown"
            return s[:1].upper() + s[1:].lower()

        return s[:50]

    @staticmethod
    def _ensure_data_pool_entry(batch_id, owner_user_id, source_kind):
        if owner_user_id is None:
            return None
        existing = DataPoolEntry.query.filter_by(batch_id=batch_id).first()
        if existing:
            return existing
        e = DataPoolEntry(batch_id=batch_id, owner_user_id=owner_user_id, source_kind=source_kind)
        db.session.add(e)
        db.session.flush()
        return e

    @staticmethod
    def _build_duplicate_import_response(leaderboard_id, task_id, dataset_id, llm_model_id):
        latest = (
            db.session.query(ImportBatch.id)
            .join(ModelResult, ModelResult.batch_id == ImportBatch.id)
            .filter(
                ImportBatch.leaderboard_id == int(leaderboard_id),
                ImportBatch.task_id == int(task_id),
                ImportBatch.dataset_id == int(dataset_id),
                ImportBatch.llm_model_id == int(llm_model_id),
                ImportBatch.status == "success",
                ModelResult.model_id == int(llm_model_id),
                ModelResult.task_id == int(task_id),
                ModelResult.dataset_id == int(dataset_id),
                ModelResult.is_aggregate == True,
            )
            .order_by(ImportBatch.id.desc())
            .first()
        )
        if not latest:
            return None

        rows = (
            db.session.query(
                DataPoolEntry.id.label("id"),
                DataPoolEntry.owner_user_id.label("owner_user_id"),
                DataPoolEntry.source_kind.label("source_kind"),
                DataPoolEntry.created_at.label("created_at"),
                ImportBatch.id.label("batch_id"),
                ImportBatch.upload_time.label("upload_time"),
                ImportBatch.file_name.label("file_name"),
                ImportBatch.leaderboard_id.label("leaderboard_id"),
                ImportBatch.task_id.label("task_id"),
                ImportBatch.dataset_id.label("dataset_id"),
                ImportBatch.llm_model_id.label("llm_model_id"),
            )
            .join(ImportBatch, ImportBatch.id == DataPoolEntry.batch_id)
            .filter(
                ImportBatch.task_id == int(task_id),
                ImportBatch.dataset_id == int(dataset_id),
                ImportBatch.llm_model_id == int(llm_model_id),
                ImportBatch.status == "success",
            )
            .order_by(DataPoolEntry.id.desc())
            .limit(50)
            .all()
        )
        duplicates = []
        for r in rows:
            duplicates.append(
                {
                    "id": int(r.id),
                    "owner_user_id": int(r.owner_user_id) if r.owner_user_id is not None else None,
                    "source_kind": r.source_kind,
                    "created_at": r.created_at.isoformat() if r.created_at else None,
                    "batch_id": int(r.batch_id) if r.batch_id is not None else None,
                    "upload_time": r.upload_time.isoformat() if r.upload_time else None,
                    "file_name": r.file_name,
                    "leaderboard_id": int(r.leaderboard_id) if r.leaderboard_id is not None else None,
                    "task_id": int(r.task_id) if r.task_id is not None else None,
                    "dataset_id": int(r.dataset_id) if r.dataset_id is not None else None,
                    "llm_model_id": int(r.llm_model_id) if r.llm_model_id is not None else None,
                }
            )

        return {
            "status": "duplicate",
            "message": "该模型在当前任务和数据集已导入，禁止重复导入。请从数据池选择已有记录导入。",
            "existing_batch_id": int(latest[0]),
            "duplicates": duplicates,
        }

    @staticmethod
    def _delete_existing_imports(leaderboard_id, task_id, dataset_id, llm_model_id):
        rows = (
            ImportBatch.query.filter_by(
                leaderboard_id=int(leaderboard_id),
                task_id=int(task_id),
                dataset_id=int(dataset_id),
                llm_model_id=int(llm_model_id),
            )
            .all()
        )
        batch_ids = [int(x.id) for x in rows if x and x.id]
        if not batch_ids:
            return 0
        # Must delete dependent data_pool_entries first, otherwise FK blocks import_batches deletion.
        DataPoolEntry.query.filter(DataPoolEntry.batch_id.in_(batch_ids)).delete(synchronize_session=False)
        ImportBatch.query.filter(ImportBatch.id.in_(batch_ids)).delete(synchronize_session=False)
        db.session.flush()
        return len(batch_ids)

    @staticmethod
    def _get_or_create_task_type(type_name):
        name = str(type_name).strip()
        if not name:
            return None
        t = TaskType.query.filter_by(task_name=name).first()
        if t:
            return t
        t = TaskType(task_name=name)
        db.session.add(t)
        db.session.flush()
        return t

    @staticmethod
    def _get_or_create_language(language_name):
        name = ImportService._normalize_language_name(language_name)
        l = Language.query.filter_by(language_name=name).first()
        if l:
            return l
        l = Language(language_name=name)
        db.session.add(l)
        db.session.flush()
        return l

    @staticmethod
    def _get_or_create_dataset(dataset_name, language_name):
        name = str(dataset_name).strip()
        l = ImportService._get_or_create_language(language_name)
        d = Dataset.query.filter_by(dataset_name=name).first()
        if d:
            return d
        d = Dataset(dataset_name=name, dataset_language_id=l.id)
        db.session.add(d)
        db.session.flush()
        return d

    @staticmethod
    def _get_or_create_task(task_name, task_type_name):
        type_obj = ImportService._get_or_create_task_type(task_type_name)
        if not type_obj:
            return None
        name = str(task_name).strip()
        t = Task.query.filter_by(task_name=name).first()
        if t:
            return t
        t = Task(task_name=name, task_type_id=type_obj.id)
        db.session.add(t)
        db.session.flush()
        return t

    @staticmethod
    def _get_or_create_metric(metric_name):
        name = ImportService._preprocess_metric_name(metric_name)
        if not name:
            return None
        m = Metric.query.filter_by(metric_name=name).first()
        if m:
            return m
        m = Metric(metric_name=name, metric_description=None)
        db.session.add(m)
        db.session.flush()
        return m

    @staticmethod
    def resolve_llm_logo_url(model_name):
        """
        Resolve LLM model logo URL using HF Mirror org avatars and fallback heuristics.
        """
        name = "" if model_name is None else str(model_name).strip()
        if not name:
            return None
        lower = name.lower()

        # Hardcoded HF Mirror organization avatar URLs (scraped from hf-mirror.com)
        hf_mirror_org_avatars = {
            "Baichuan-7B": "https://cdn-avatars.hf-mirror.com/v1/production/uploads/640dd3e0c364a086c6322ad2/acwcllU0PQz4Bg3gchhYo.png",
            "Baichuan2-7B-base": "https://cdn-avatars.hf-mirror.com/v1/production/uploads/640dd3e0c364a086c6322ad2/acwcllU0PQz4Bg3gchhYo.png",
            "Bloomz-7b1": "https://cdn-avatars.hf-mirror.com/v1/production/uploads/16348060380755-5df7e9e5da6d0311fd3d53f9.png",
            "deepseek": "https://cdn-avatars.hf-mirror.com/v1/production/uploads/6393f04df7e70dd0166c004e/kfq8wHQEBZ5aicMzjOqKG.png",
            "deepseek-v3": "https://cdn-avatars.hf-mirror.com/v1/production/uploads/6393f04df7e70dd0166c004e/kfq8wHQEBZ5aicMzjOqKG.png",
            "Qwen-7B": "https://cdn-avatars.hf-mirror.com/v1/production/uploads/620e63f4a8e9a5a9c5b7d4f1/8mZVJUW3Z4xSQ1U1YzQxY.png",
            "Qwen2-7b": "https://cdn-avatars.hf-mirror.com/v1/production/uploads/620e63f4a8e9a5a9c5b7d4f1/8mZVJUW3Z4xSQ1U1YzQxY.png",
            "ChatGLM2": "https://cdn-avatars.hf-mirror.com/v1/production/uploads/61441d1d9fdefb55a0b7d12b/VF8pCiHdyD5F5n5Q2K5Qe.png",
            "ChatGLM3": "https://cdn-avatars.hf-mirror.com/v1/production/uploads/61441d1d9fdefb55a0b7d12b/VF8pCiHdyD5F5n5Q2K5Qe.png",
            "Llama2-7b-hf": "https://cdn-avatars.hf-mirror.com/v1/production/uploads/6214ff51c82e66eb95098d83/z8Oi8CtCrN4W0sM5q1Kqg.png",
            "LLaMa2-7B": "https://cdn-avatars.hf-mirror.com/v1/production/uploads/6214ff51c82e66eb95098d83/z8Oi8CtCrN4W0sM5q1Kqg.png",
            "Llama3-8B": "https://cdn-avatars.hf-mirror.com/v1/production/uploads/6214ff51c82e66eb95098d83/z8Oi8CtCrN4W0sM5q1Kqg.png",
        }
        
        # Check direct model name match first
        if name in hf_mirror_org_avatars:
            return hf_mirror_org_avatars[name]
        
        # Check case-insensitive keyword match
        for key, avatar_url in hf_mirror_org_avatars.items():
            if key.lower() == lower:
                return avatar_url

        # Fallback to provider heuristics
        provider = None
        if "claude" in lower or "anthropic" in lower:
            provider = "anthropic"
        elif "gpt" in lower or "openai" in lower or lower.startswith("o1") or lower.startswith("o3"):
            provider = "openai"
        elif "gemini" in lower or "google" in lower or "palm" in lower:
            provider = "google"
        elif "llama" in lower or "meta" in lower:
            provider = "meta"
        elif "grok" in lower or "x.ai" in lower or "xai" in lower:
            provider = "xai"
        elif "deepseek" in lower:
            provider = "deepseek"
        elif "qwen" in lower or "tongyi" in lower or "aliyun" in lower or "alibaba" in lower:
            provider = "alibaba"
        elif "glm" in lower or "zhipu" in lower or "chatglm" in lower:
            provider = "zhipu"
        elif "kimi" in lower or "moonshot" in lower:
            provider = "moonshot"
        elif "baichuan" in lower:
            provider = "baichuan"
        elif "mistral" in lower:
            provider = "mistral"
        elif re.search(r"\byi\b", lower) or "01.ai" in lower or "01ai" in lower:
            provider = "01ai"
        elif "hunyuan" in lower or "tencent" in lower:
            provider = "tencent"
        elif "doubao" in lower or "bytedance" in lower or "volc" in lower:
            provider = "bytedance"

        simpleicons_slug = {
            "anthropic": "anthropic",
            "openai": "openai",
            "google": "google",
            "meta": "meta",
            "xai": "x",
            "mistral": "mistral",
            "tencent": "tencentqq",
        }.get(provider)
        if simpleicons_slug:
            return f"https://cdn.simpleicons.org/{simpleicons_slug}/ffffff"

        domain = {
            "deepseek": "deepseek.com",
            "alibaba": "alibabacloud.com",
            "zhipu": "bigmodel.cn",
            "moonshot": "moonshot.cn",
            "baichuan": "baichuan-ai.com",
            "01ai": "01.ai",
            "bytedance": "volcengine.com",
        }.get(provider)
        if domain:
            return f"https://www.google.com/s2/favicons?domain={domain}&sz=64"

        return None

    @staticmethod
    def resolve_logo_from_organization(organization, model_name=None):
        """
        Given an HF-mirror organization slug, try to locate the model detail page
        and extract the left-top avatar <img> src that matches the classes:
        size-3.5, rounded-sm, flex-none, select-none
        Returns the absolute src URL or None.
        """
        org = None if organization is None else str(organization).strip()
        if not org:
            return '/figures/ai.png'

        # 返回缓存中的值（包含已知的 fallback）
        cached = ImportService._ORG_LOGO_CACHE.get(org)
        if cached is not None:
            return cached

        try:
            base_url = f"https://hf-mirror.com/{org}"
            headers = {"User-Agent": "crofinben-agent/1.0"}
            r = requests.get(base_url, timeout=10, headers=headers)
            if r.status_code != 200 or not r.text:
                ImportService._ORG_LOGO_CACHE[org] = '/figures/ai.png'
                return '/figures/ai.png'
            soup = BeautifulSoup(r.text, "html.parser")

            # 遍历页面上的 img，寻找满足条件的第一个：父标签为 <a>
            # 优先 class 精确等于目标；若站点附加了额外 class（如 dark:invert），允许包含匹配。
            target_class = 'h-full w-full rounded-lg object-cover'
            target_class_set = {'h-full', 'w-full', 'rounded-lg', 'object-cover'}

            best_src = None
            for img in soup.find_all('img'):
                parent = img.parent
                if not parent or parent.name != 'a':
                    continue
                classes = img.get('class') or []
                if not isinstance(classes, list):
                    classes = str(classes).split()
                # 将类按空格拼接比较
                cls_str = ' '.join(classes).strip()
                if cls_str == target_class:
                    src = img.get('src')
                    if not src:
                        continue
                    src = str(src).strip()
                    if src.startswith('//'):
                        src = 'https:' + src
                    if src.startswith('/'):
                        src = 'https://hf-mirror.com' + src
                    ImportService._ORG_LOGO_CACHE[org] = src
                    return src
                if target_class_set.issubset(set(classes)) and best_src is None:
                    src = img.get('src')
                    if src:
                        src = str(src).strip()
                        if src.startswith('//'):
                            src = 'https:' + src
                        if src.startswith('/'):
                            src = 'https://hf-mirror.com' + src
                        best_src = src

            if best_src:
                ImportService._ORG_LOGO_CACHE[org] = best_src
                return best_src

            # 未找到则使用 frontend 图标作为 fallback
            ImportService._ORG_LOGO_CACHE[org] = '/figures/ai.png'
            return '/figures/ai.png'
        except Exception:
            ImportService._ORG_LOGO_CACHE[org] = '/figures/ai.png'
            return '/figures/ai.png'

    @staticmethod
    def _get_or_create_llm_model(model_name):
        name = str(model_name).strip()
        if not name:
            return None
        m = LlmModel.query.filter_by(name=name).first()
        if m:
            return m
        m = LlmModel(
            name=name,
            params="unknown",
            release_date=None,
            cost_description=None,
            organization=None,
        )
        db.session.add(m)
        db.session.flush()
        return m

    @staticmethod
    def _build_model_result(batch_id, llm_model_id, task_id, dataset_id, metric_name, metric_value, is_aggregate=True):
        metric_obj = ImportService._get_or_create_metric(metric_name)
        if not metric_obj:
            return None
        return ModelResult(
            batch_id=int(batch_id),
            model_id=int(llm_model_id),
            task_id=int(task_id),
            dataset_id=int(dataset_id),
            metric_id=int(metric_obj.id),
            metric_value=float(metric_value),
            is_aggregate=bool(is_aggregate),
        )

    @staticmethod
    def _ensure_task_dataset_link(task_id, dataset_id):
        link = TaskDatasetConfig.query.filter_by(task_id=task_id, dataset_id=dataset_id).first()
        if link:
            return link
        link = TaskDatasetConfig(task_id=task_id, dataset_id=dataset_id)
        db.session.add(link)
        db.session.flush()
        return link

    @staticmethod
    def _ensure_task_dataset_metric_configs(task_id, dataset_id, metric_names, aggregation_method="average", aggregation_formula=None, weights=None):
        weights = weights or {}
        # Get existing configs for this task_id and dataset_id
        existing_configs = TaskDatasetMetricConfig.query.filter_by(
            task_id=task_id,
            dataset_id=dataset_id,
        ).all()
        existing_metric_map = {c.metric.metric_name: c for c in existing_configs if c.metric}

        for n in metric_names:
            m = ImportService._get_or_create_metric(n)
            if not m:
                continue

            cfg = existing_metric_map.get(m.metric_name)
            if cfg:
                # Update existing config
                cfg.aggregation_method = aggregation_method
                cfg.aggregation_formula = aggregation_formula
                cfg.metric_weight = weights.get(m.metric_name)
            else:
                # Create new config
                cfg = TaskDatasetMetricConfig(
                    task_id=task_id,
                    dataset_id=dataset_id,
                    metric_id=m.id,
                    metric_weight=weights.get(m.metric_name),
                    aggregation_method=aggregation_method,
                    aggregation_formula=aggregation_formula,
                )
                db.session.add(cfg)
        db.session.flush()

    @staticmethod
    def _get_task_dataset_metric_configs(task_id, dataset_id):
        configs = TaskDatasetMetricConfig.query.filter_by(task_id=task_id, dataset_id=dataset_id).all()
        if not configs:
            return None, "no metric configs for this task and dataset"

        first_config = configs[0]
        method = first_config.aggregation_method
        formula = first_config.aggregation_formula

        metric_names = []
        weights = {}
        for cfg in configs:
            if cfg.metric:
                metric_names.append(cfg.metric.metric_name)
                if cfg.metric_weight is not None:
                    weights[cfg.metric.metric_name] = cfg.metric_weight
        
        return {
            "method": method,
            "formula": formula,
            "metric_names": metric_names,
            "weights": weights,
        }, None

    @staticmethod
    def configure_task_dataset_metric_configs(task_id, dataset_id, metric_names, aggregation_method="average", aggregation_formula=None, weights=None):
        try:
            ImportService._ensure_task_dataset_link(task_id, dataset_id) # Ensure the basic link exists
            ImportService._ensure_task_dataset_metric_configs(
                task_id=task_id,
                dataset_id=dataset_id,
                metric_names=metric_names,
                aggregation_method=aggregation_method,
                aggregation_formula=aggregation_formula,
                weights=weights,
            )
            db.session.commit()
            return {"status": "success", "message": "Metric configuration updated successfully."}
        except Exception as e:
            db.session.rollback()
            return {"status": "error", "message": str(e)}

    @staticmethod
    def _map_dataset_to_task(dataset_name):
        ds = str(dataset_name).strip()
        if ds in ("FE", "FPB", "FinSent", "MayFPB"):
            return ("FinSA", "Classification")
        if ds in ("StockA", "ACL18", "IndCIKM18", "FilACL18"):
            return ("FinSP", "Reasoning")
        if ds in ("NA", "EDTSUM", "URLSum", "ThaNA"):
            return ("FinTS", "Generation")
        if ds in ("NL", "Headlines", "AppRevs", "VieNL"):
            return ("FinTC", "Classification")
        return (None, None)

    @staticmethod
    def _parse_results_csv_file(csv_path):
        with open(csv_path, newline="", encoding="utf-8") as f:
            rows = list(csv.reader(f))
        if len(rows) < 6:
            return None, "csv too short"

        lang_row = rows[1] if len(rows) > 1 else []
        dataset_row = rows[2] if len(rows) > 2 else []

        dataset_columns = []
        dataset_column_map = {}
        for idx, cell in enumerate(dataset_row):
            v = str(cell).strip()
            if not v or v.lower() == "dataset":
                continue
            if v in dataset_column_map:
                continue
            dataset_column_map[v] = idx
            dataset_columns.append((v, idx))

        if not dataset_columns:
            return None, "no dataset columns found"

        GEN_DATASET_KEYS = {"NA", "EDTSUM", "URLSum", "ThaNA"}
        HEADLINES_DATASET_KEYS = {"Headlines"}
        gen_metric_from_row = {"acc": "rouge1", "missing": "rouge2", "f1": "rougeL", "macro_f1": "bert"}

        model_data = {}
        current_model = None
        model_row_offset = 0

        for row in rows[4:]:
            if not row:
                continue
            c0 = str(row[0]).strip() if len(row) > 0 else ""
            c1 = str(row[1]).strip() if len(row) > 1 else ""
            metric_name = c1.lower()

            if c0 and c0.lower() != "avg":
                current_model = c0
                model_data.setdefault(current_model, {})
                model_row_offset = 1

                if metric_name in ("acc", "f1", "macro_f1", "missing"):
                    for ds, col in dataset_columns:
                        if col >= len(row):
                            continue
                        val_raw = str(row[col]).strip()
                        val = None
                        if val_raw:
                            try:
                                val = float(val_raw)
                            except Exception:
                                val = None
                        if ds in GEN_DATASET_KEYS:
                            model_data[current_model].setdefault(gen_metric_from_row[metric_name], {})[ds] = val
                        elif ds in HEADLINES_DATASET_KEYS and metric_name == "acc":
                            model_data[current_model].setdefault("avg_f1", {})[ds] = val
                        else:
                            model_data[current_model].setdefault(metric_name, {})[ds] = val
                continue

            if not current_model:
                continue

            model_row_offset += 1

            if model_row_offset == 5 and c0 == "" and metric_name == "":
                for ds, col in dataset_columns:
                    if ds not in GEN_DATASET_KEYS:
                        continue
                    if col >= len(row):
                        continue
                    val_raw = str(row[col]).strip()
                    val = None
                    if val_raw:
                        try:
                            val = float(val_raw)
                        except Exception:
                            val = None
                    model_data[current_model].setdefault("bart", {})[ds] = val
                continue

            if c0.lower() == "avg" or model_row_offset == 6:
                values = {}
                for ds, col in dataset_columns:
                    if col >= len(row):
                        continue
                    val_raw = str(row[col]).strip()
                    val = None
                    if val_raw:
                        try:
                            val = float(val_raw)
                        except Exception:
                            val = None
                    values[ds] = val
                model_data[current_model]["avg"] = values
                continue

            if metric_name in ("acc", "f1", "macro_f1", "missing"):
                for ds, col in dataset_columns:
                    if col >= len(row):
                        continue
                    val_raw = str(row[col]).strip()
                    val = None
                    if val_raw:
                        try:
                            val = float(val_raw)
                        except Exception:
                            val = None
                    if ds in GEN_DATASET_KEYS:
                        model_data[current_model].setdefault(gen_metric_from_row[metric_name], {})[ds] = val
                    else:
                        model_data[current_model].setdefault(metric_name, {})[ds] = val
                continue

            if metric_name in ("rouge1", "rouge2", "rougel", "bert", "bart"):
                for ds, col in dataset_columns:
                    if col >= len(row):
                        continue
                    val_raw = str(row[col]).strip()
                    val = None
                    if val_raw:
                        try:
                            val = float(val_raw)
                        except Exception:
                            val = None
                    model_data[current_model].setdefault(metric_name, {})[ds] = val
                continue

        parsed = []
        for model, metrics in model_data.items():
            per_dataset = {}
            for ds_name, col in dataset_columns:
                lang = str(lang_row[col]).strip() if col < len(lang_row) else ""
                metric_map = {}
                for mk, ds_to_val in metrics.items():
                    if not isinstance(ds_to_val, dict):
                        continue
                    if ds_name not in ds_to_val:
                        continue
                    v = ds_to_val.get(ds_name)
                    if v is None:
                        continue
                    key = str(mk).strip().lower()
                    metric_map[key] = float(v)
                per_dataset[ds_name] = {"language": lang, "metrics": metric_map}
            parsed.append({"model": model, "datasets": per_dataset})

        return {"datasets": dataset_columns, "models": parsed}, None

    @staticmethod
    def process_csv_local_import(
        csv_path,
        leaderboard_id,
        uploader="system",
        dry_run=False,
        user_id=None,
        filter_task_name=None,
        filter_dataset_name=None,
        force=False,
    ):
        dry_run = ImportService._parse_bool(dry_run)
        force = ImportService._parse_bool(force)
        if not csv_path:
            return {"status": "error", "message": "csv_path is required"}
        if not os.path.exists(csv_path):
            return {"status": "error", "message": "csv file not found"}

        if leaderboard_id is None:
            return {"status": "error", "message": "leaderboard_id is required"}
        leaderboard = Leaderboard.query.get(int(leaderboard_id))
        if not leaderboard:
            return {"status": "error", "message": "leaderboard not found"}
        if user_id is not None and leaderboard.creator_id != int(user_id):
            return {"status": "error", "message": "permission denied"}

        with open(csv_path, "rb") as bf:
            content_bytes = bf.read()
        content_hash = hashlib.sha256(content_bytes).hexdigest()

        parsed, err = ImportService._parse_results_csv_file(csv_path)
        if err:
            return {"status": "error", "message": err}

        planned = []
        for m in parsed["models"]:
            model_name = m["model"]
            for ds_name, ds_info in m["datasets"].items():
                task_name, task_type = ImportService._map_dataset_to_task(ds_name)
                if not task_name:
                    continue
                if filter_task_name and str(filter_task_name).strip() and str(filter_task_name).strip() != task_name:
                    continue
                if filter_dataset_name and str(filter_dataset_name).strip() and str(filter_dataset_name).strip() != ds_name:
                    continue
                metrics = dict(ds_info.get("metrics") or {})
                if not metrics:
                    continue
                planned.append({
                    "model_name": model_name,
                    "dataset_name": ds_name,
                    "language": ds_info.get("language") or "unknown",
                    "task_name": task_name,
                    "task_type": task_type,
                    "metrics": metrics,
                })

        if not planned:
            return {"status": "error", "message": "no usable rows in csv"}

        required_by_dataset = {}
        for ds_name, _ in parsed.get("datasets", []):
            base_ds = re.sub(r"[-_]\d+$", "", str(ds_name or ""))
            if base_ds in ("NA", "EDTSUM", "URLSum", "ThaNA"):
                required_by_dataset[ds_name] = ["rouge1", "rouge2", "rougel", "bert_score_f1", "bart_score", "avg"]
            elif ds_name == "Headlines":
                required_by_dataset[ds_name] = ["avg_f1", "avg"]
            else:
                required_by_dataset[ds_name] = ["accuracy", "f1", "macro_f1", "missing", "avg"]

        missing_report = {"missing_cells": 0, "total_required_cells": 0, "by_dataset": {}}
        for item in planned:
            ds = item["dataset_name"]
            req = required_by_dataset.get(ds) or []
            metrics = item["metrics"] or {}
            for mk in req:
                missing_report["total_required_cells"] += 1
                v = metrics.get(mk)
                if not isinstance(v, (int, float)):
                    missing_report["missing_cells"] += 1
                    missing_report["by_dataset"][ds] = missing_report["by_dataset"].get(ds, 0) + 1

        if dry_run:
            return {"status": "success", "dry_run": True, "count": len(planned), "missing_report": missing_report}

        created_batches = 0
        created_results = 0
        skipped_existing = 0
        for item in planned:
            task = ImportService._get_or_create_task(item["task_name"], item["task_type"])
            dataset = ImportService._get_or_create_dataset(item["dataset_name"], item["language"])
            llm_model = ImportService._get_or_create_llm_model(item["model_name"])
            if not task or not dataset or not llm_model:
                continue

            duplicate_resp = ImportService._build_duplicate_import_response(
                leaderboard_id=leaderboard.id,
                task_id=task.id,
                dataset_id=dataset.id,
                llm_model_id=llm_model.id,
            )
            if duplicate_resp:
                db.session.rollback()
                return duplicate_resp

            ImportService._ensure_task_dataset_link(task.id, dataset.id)

            ds_name = dataset.dataset_name
            metrics_raw = item["metrics"] or {}
            task_type_name = ImportService.canonical_task_type_name(item.get("task_type") or "")
            metrics_norm, _, _ = ImportService.normalize_metrics_dict(metrics_raw, task_type_name)

            avg_val = None
            for mk, mv in (metrics_raw or {}).items():
                std = ImportService.normalize_metric_name(mk, task_type_name)
                if std == "avg" and isinstance(mv, (int, float)):
                    avg_val = float(mv)
                    break

            base_ds = re.sub(r"[-_]\d+$", "", str(ds_name or ""))
            if base_ds in ("NA", "EDTSUM", "URLSum", "ThaNA"):
                metric_names = [k for k in ("rouge1", "rouge2", "rougel", "bert_score_f1", "bart_score") if k in metrics_norm]
                method = "custom_formula"
                formula = "(rouge1 + rouge2 + rougel + bert_score_f1 + (bart_score + 10) / 20) / 5"
                ImportService._ensure_task_dataset_metric_configs(task.id, dataset.id, metric_names, method, formula)
            elif str(ds_name or "") == "Headlines":
                if "avg_f1" in metrics_norm:
                    ImportService._ensure_task_dataset_metric_configs(task.id, dataset.id, ["avg_f1"], "average", None)
            else:
                metric_names = [k for k in ("accuracy", "f1", "macro_f1", "mcc") if k in metrics_norm]
                if metric_names:
                    ImportService._ensure_task_dataset_metric_configs(task.id, dataset.id, metric_names, "average", None)

            if not force:
                existing = ImportBatch.query.filter_by(
                    leaderboard_id=leaderboard.id,
                    task_id=task.id,
                    dataset_id=dataset.id,
                    llm_model_id=llm_model.id,
                    file_hash=content_hash,
                    status="success",
                ).first()
                if existing:
                    skipped_existing += 1
                    continue

            batch_no = datetime.now().strftime("%Y%m%d%H%M%S%f")
            batch = ImportBatch(
                batch_no=batch_no,
                uploader=uploader,
                file_name=os.path.basename(csv_path),
                local_results_path=csv_path,
                file_hash=content_hash,
                status='pending',
                leaderboard_id=leaderboard.id,
                task_id=task.id,
                dataset_id=dataset.id,
                llm_model_id=llm_model.id,
                import_mode="text_only",
            )
            db.session.add(batch)
            db.session.flush()

            results_to_add = []
            for mk, mv in metrics_norm.items():
                if not isinstance(mv, (int, float)):
                    continue
                mr = ImportService._build_model_result(
                    batch_id=batch.id,
                    llm_model_id=llm_model.id,
                    task_id=task.id,
                    dataset_id=dataset.id,
                    metric_name=mk,
                    metric_value=float(mv),
                    is_aggregate=True,
                )
                if mr:
                    results_to_add.append(mr)

            score = avg_val
            if not isinstance(score, (int, float)):
                config, config_err = ImportService._get_task_dataset_metric_configs(task.id, dataset.id)
                if config_err:
                    score = ImportService._calculate_default_avg_score(metrics_norm, dataset.dataset_name)
                else:
                    method = config.get("method")
                    formula = config.get("formula")
                    metric_names_for_avg = [m for m in (config.get("metric_names") or []) if str(m).strip() and str(m).strip() != "avg"]
                    weights = config.get("weights") or {}

                    metric_items = {m: metrics_norm.get(m) for m in metric_names_for_avg if isinstance(metrics_norm.get(m), (int, float))}
                    if any(m not in metric_items for m in metric_names_for_avg):
                        score = ImportService._calculate_default_avg_score(metrics_norm, dataset.dataset_name)
                    elif method == "average":
                        score = sum(metric_items[m] for m in metric_names_for_avg) / float(len(metric_names_for_avg))
                    elif method == "weighted_average":
                        if any(weights.get(m) is None for m in metric_names_for_avg):
                            score = ImportService._calculate_default_avg_score(metrics_norm, dataset.dataset_name)
                        else:
                            weight_sum = sum(float(weights.get(m) or 0.0) for m in metric_names_for_avg)
                            if weight_sum <= 0:
                                score = ImportService._calculate_default_avg_score(metrics_norm, dataset.dataset_name)
                            else:
                                score = sum(metric_items[m] * float(weights[m]) for m in metric_names_for_avg) / float(weight_sum)
                    elif method == "custom_formula" and formula:
                        try:
                            score = ImportService._safe_eval_formula(formula, metric_items, task_type_name)
                        except Exception:
                            score = ImportService._calculate_default_avg_score(metrics_norm, dataset.dataset_name)
                    else:
                        score = ImportService._calculate_default_avg_score(metrics_norm, dataset.dataset_name)

            if isinstance(score, (int, float)):
                mr = ImportService._build_model_result(
                    batch_id=batch.id,
                    llm_model_id=llm_model.id,
                    task_id=task.id,
                    dataset_id=dataset.id,
                    metric_name="avg",
                    metric_value=float(score),
                    is_aggregate=True,
                )
                if mr:
                    results_to_add.append(mr)

            if results_to_add:
                db.session.bulk_save_objects(results_to_add)
                created_results += len(results_to_add)

            batch.status = 'success'
            ImportService._ensure_data_pool_entry(
                batch_id=batch.id,
                owner_user_id=int(user_id) if user_id is not None else None,
                source_kind="csv",
            )
            created_batches += 1

        db.session.commit()
        return {
            "status": "success",
            "count": created_batches,
            "skipped_existing": skipped_existing,
            "metrics_count": created_results,
            "missing_report": missing_report,
        }

    @staticmethod
    def _parse_bool(value):
        if value is None:
            return False
        if isinstance(value, bool):
            return value
        v = str(value).strip().lower()
        return v in ("1", "true", "yes", "y", "on")

    @staticmethod
    def parse_results_markdown(text):
        parsed = ImportService.parse_results_markdown_all(text)
        tasks = parsed.get("tasks") or {}
        selected_task = next(iter(tasks.keys()), None)
        return {"tasks": tasks, "selected_task": selected_task}

    @staticmethod
    def parse_results_markdown_all(text):
        if not text or not str(text).strip():
            return {"tasks": {}}

        lines = str(text).splitlines()
        tasks = {}

        def parse_float_loose(v):
            raw = str(v or "").strip()
            if not raw:
                return None
            raw = raw.replace(",", "")
            if "±" in raw:
                raw = raw.split("±", 1)[0].strip()
            m = re.search(r"[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?", raw)
            if not m:
                return None
            try:
                return float(m.group(0))
            except Exception:
                return None

        i = 0
        while i < len(lines):
            line = lines[i].strip()
            if not (line.startswith("|") and "task" in line.lower() and "metric" in line.lower() and "value" in line.lower()):
                i += 1
                continue

            header_cols_raw = [c.strip() for c in line.strip().strip("|").split("|")]
            header_cols = [c.strip().lower() for c in header_cols_raw]

            task_idx = None
            metric_idx = None
            value_idx = None
            for idx, name in enumerate(header_cols):
                if task_idx is None and "task" in name:
                    task_idx = idx
                if metric_idx is None and "metric" in name:
                    metric_idx = idx
                if value_idx is None and "value" in name:
                    value_idx = idx

            if metric_idx is None or value_idx is None:
                i += 1
                continue

            current_task = None
            i += 1
            while i < len(lines):
                sep = lines[i].strip()
                if sep.startswith("|") and set(sep.strip().strip("|").replace(" ", "")) <= set("-:"):
                    i += 1
                    continue
                break
            while i < len(lines):
                row = lines[i].strip()
                if not row.startswith("|"):
                    break

                cols = [c.strip() for c in row.strip().strip("|").split("|")]
                check_idx = max(metric_idx, value_idx, task_idx or 0) if task_idx is not None else max(metric_idx, value_idx)
                if check_idx >= len(cols):
                    i += 1
                    continue

                t = cols[task_idx].strip() if task_idx is not None else ""
                if t:
                    current_task = t
                if not current_task:
                    i += 1
                    continue

                metric = cols[metric_idx].strip()
                if not metric:
                    i += 1
                    continue
                value = parse_float_loose(cols[value_idx])
                if value is None:
                    i += 1
                    continue

                tasks.setdefault(current_task, {})[metric] = value
                i += 1

            continue

        return {"tasks": tasks}

    @staticmethod
    def extract_metrics_from_results_text(results_text, task_key, allowed_metrics=None, require_all=True):
        parsed = ImportService.parse_results_markdown_all(results_text)
        tasks_metrics = parsed.get("tasks", {})
        metrics = tasks_metrics.get(task_key)
        if not metrics and task_key:
            wanted = str(task_key).strip()
            wanted_l = wanted.lower()

            def variants(s):
                s = s.lower()
                out = {s, s.replace("_", ""), s.replace("-", ""), s.replace(" ", "")}
                if "fbp" in s:
                    out.add(s.replace("fbp", "fpb"))
                if "fpb" in s:
                    out.add(s.replace("fpb", "fbp"))
                return out

            wanted_vars = variants(wanted_l)
            for k, v in tasks_metrics.items():
                key_vars = variants(str(k).strip())
                if wanted_vars.intersection(key_vars):
                    metrics = v
                    break
        if not metrics:
            return None, f"task_key '{task_key}' not found in results"

        if allowed_metrics is None:
            metric_items = {k: v for k, v in metrics.items() if isinstance(v, (int, float))}
            return metric_items, None

        allow_set = set([str(x).strip() for x in allowed_metrics if str(x).strip()])
        metric_items = {k: v for k, v in metrics.items() if k in allow_set and isinstance(v, (int, float))}
        if require_all:
            missing_required = [m for m in allowed_metrics if m not in metric_items]
            if missing_required:
                return None, f"missing metrics: {', '.join(missing_required)}"

        return metric_items, None

    @staticmethod
    def _calculate_default_avg_score(metrics_norm, dataset_name):
        ds_name = str(dataset_name or "")
        base = re.sub(r"[-_]\d+$", "", ds_name)
        if base in ("NA", "EDTSUM", "URLSum", "ThaNA"):
            r1 = metrics_norm.get("rouge1")
            r2 = metrics_norm.get("rouge2")
            rL = metrics_norm.get("rougel")
            if rL is None:
                rL = metrics_norm.get("rougeL")
            bert = metrics_norm.get("bert_score_f1")
            if bert is None:
                bert = metrics_norm.get("bert")
            bart = metrics_norm.get("bart_score")
            if bart is None:
                bart = metrics_norm.get("bart")
            if all(isinstance(x, (int, float)) for x in (r1, r2, rL, bert, bart)):
                return (float(r1) + float(r2) + float(rL) + float(bert) + (float(bart) + 10.0) / 20.0) / 5.0
        elif base == "Headlines":
            v = metrics_norm.get("avg_f1")
            if isinstance(v, (int, float)):
                return float(v)
        else:
            acc = metrics_norm.get("accuracy")
            if acc is None:
                acc = metrics_norm.get("acc")
            f1 = metrics_norm.get("f1")
            macro_f1 = metrics_norm.get("macro_f1")
            if all(isinstance(x, (int, float)) for x in (acc, f1, macro_f1)):
                return (float(acc) + float(f1) + float(macro_f1)) / 3.0
        return None

    @staticmethod
    def _safe_eval_formula(formula, variables, task_type_name=""):
        if formula is None:
            raise ValueError("aggregation_formula is required")

        task_type_name = ImportService.canonical_task_type_name(task_type_name)
        expanded = {}
        for k, v in (variables or {}).items():
            expanded[k] = v
            try:
                for cand in ImportService.metric_query_candidates(k, task_type_name):
                    expanded[cand] = v
            except Exception:
                continue

        node = ast.parse(str(formula), mode="eval")
        allowed_nodes = (
            ast.Expression,
            ast.BinOp,
            ast.UnaryOp,
            ast.Add,
            ast.Sub,
            ast.Mult,
            ast.Div,
            ast.Pow,
            ast.Mod,
            ast.USub,
            ast.UAdd,
            ast.Load,
            ast.Name,
            ast.Constant,
            ast.Num,
            ast.Call,
        )

        for n in ast.walk(node):
            if not isinstance(n, allowed_nodes):
                raise ValueError("Invalid formula")
            if isinstance(n, ast.Call):
                raise ValueError("Invalid formula")
            if isinstance(n, ast.Name) and n.id not in expanded:
                raise ValueError(f"Unknown metric '{n.id}' in formula")

        compiled = compile(node, "<formula>", "eval")
        return float(eval(compiled, {"__builtins__": {}}, dict(expanded)))

    @staticmethod
    def _get_task_dataset_metric_configs(task_id, dataset_id):
        configs = (
            TaskDatasetMetricConfig.query.filter_by(task_id=task_id, dataset_id=dataset_id)
            .join(Metric, TaskDatasetMetricConfig.metric_id == Metric.id)
            .all()
        )
        if not configs:
            return None, "no metric configs for this task and dataset"

        method = configs[0].aggregation_method
        formula = configs[0].aggregation_formula
        for c in configs[1:]:
            if c.aggregation_method != method or c.aggregation_formula != formula:
                return None, "inconsistent aggregation settings within task+dataset metric configs"

        task_type_name = ""
        try:
            t = Task.query.get(int(task_id))
            if t and t.task_type_id:
                tt = TaskType.query.get(int(t.task_type_id))
                if tt and tt.task_name:
                    task_type_name = str(tt.task_name)
        except Exception:
            task_type_name = ""

        raw_metric_names = [c.metric.metric_name for c in configs if c.metric is not None and c.metric.metric_name]

        if method == "custom_formula":
            metric_names = raw_metric_names
            weights = {n: (float(c.metric_weight) if c.metric_weight is not None else None) for n, c in [(c.metric.metric_name, c) for c in configs if c.metric is not None and c.metric.metric_name]}
            return {"method": method, "formula": formula, "metric_names": metric_names, "weights": weights}, None

        metric_names = []
        weights = {}
        seen = set()
        for c in configs:
            if not c.metric or not c.metric.metric_name:
                continue
            raw_name = c.metric.metric_name
            std_name = ImportService.normalize_metric_name(raw_name, task_type_name)
            if not std_name or std_name == "avg":
                continue
            if std_name in seen:
                continue
            seen.add(std_name)
            metric_names.append(std_name)
            weights[std_name] = (float(c.metric_weight) if c.metric_weight is not None else None)
        return {"method": method, "formula": formula, "metric_names": metric_names, "weights": weights}, None

    @staticmethod
    def precheck_text_metric_config(
        results_text,
        leaderboard_id=None,
        task_id=None,
        task_name=None,
        dataset_id=None,
        dataset_name=None,
        results_task_key=None,
        user_id=None,
    ):
        if leaderboard_id is not None:
            leaderboard = Leaderboard.query.get(int(leaderboard_id))
            if not leaderboard:
                return {"status": "error", "message": "leaderboard not found"}
            if user_id is not None and leaderboard.creator_id != int(user_id):
                return {"status": "error", "message": "permission denied"}

        task = None
        if task_id is not None and str(task_id).strip():
            task = Task.query.get(int(task_id))
        elif task_name:
            task = Task.query.filter_by(task_name=str(task_name)).first()
        if not task:
            return {"status": "error", "message": "task not found"}

        dataset = None
        if dataset_id is not None and str(dataset_id).strip():
            dataset = Dataset.query.get(int(dataset_id))
        elif dataset_name:
            dataset = Dataset.query.filter_by(dataset_name=str(dataset_name)).first()
        if not dataset:
            return {"status": "error", "message": "dataset not found"}

        if not results_task_key:
            return {"status": "error", "message": "results_task_key is required"}

        metrics_all, err = ImportService.extract_metrics_from_results_text(
            results_text,
            results_task_key,
            allowed_metrics=None,
            require_all=False,
        )
        if err:
            return {"status": "error", "message": err}
        metrics_all = metrics_all or {}

        task_type_name = ""
        try:
            tt = TaskType.query.get(int(task.task_type_id)) if task and task.task_type_id else None
            if tt and tt.task_name:
                task_type_name = str(tt.task_name)
        except Exception:
            task_type_name = ""
        metrics_norm, _, _ = ImportService.normalize_metrics_dict(metrics_all, task_type_name)
        parsed_metric_names = sorted([m for m in (metrics_norm or {}).keys() if m and m != "avg"])

        has_task_dataset_link = TaskDatasetConfig.query.filter_by(task_id=task.id, dataset_id=dataset.id).first() is not None
        config, cfg_err = ImportService._get_task_dataset_metric_configs(task.id, dataset.id)
        existing_names = set((config or {}).get("metric_names") or [])
        new_metrics = sorted([m for m in parsed_metric_names if m not in existing_names])
        missing_required = sorted([m for m in existing_names if m not in parsed_metric_names])

        ds_name = str(dataset.dataset_name or "")
        base_ds = re.sub(r"[-_]\d+$", "", ds_name)
        suggested_method = None
        suggested_formula = None
        suggested_metrics = []
        if base_ds in ("NA", "EDTSUM", "URLSum", "ThaNA"):
            needed = ["rouge1", "rouge2", "rougel", "bert_score_f1", "bart_score"]
            suggested_metrics = [m for m in needed if m in parsed_metric_names]
            suggested_method = "custom_formula"
            suggested_formula = "(rouge1 + rouge2 + rougel + bert_score_f1 + (bart_score + 10) / 20) / 5"
        elif base_ds == "Headlines":
            if "avg_f1" in parsed_metric_names:
                suggested_metrics = ["avg_f1"]
                suggested_method = "average"
        else:
            base_metrics = [m for m in ("accuracy", "acc", "f1", "macro_f1", "mcc") if m in parsed_metric_names]
            if base_metrics:
                if "acc" in base_metrics and "accuracy" in base_metrics:
                    base_metrics = [m for m in base_metrics if m != "acc"]
                suggested_metrics = base_metrics
                suggested_method = "average"

        has_config = bool(config) and not bool(cfg_err) and bool((config or {}).get("metric_names") or [])
        need_config = (not has_config) or bool(missing_required) or bool(cfg_err)
        return {
            "status": "success",
            "need_config": bool(need_config),
            "task_id": int(task.id),
            "dataset_id": int(dataset.id),
            "parsed_metrics": parsed_metric_names,
            "missing_metrics": missing_required,
            "new_metrics": new_metrics,
            "current_method": (config or {}).get("method"),
            "current_formula": (config or {}).get("formula"),
            "current_weights": (config or {}).get("weights") or {},
            "has_task_dataset_link": bool(has_task_dataset_link),
            "config_error": cfg_err,
            "suggested_method": suggested_method,
            "suggested_formula": suggested_formula,
            "suggested_metrics": suggested_metrics,
        }

    @staticmethod
    def backfill_avg_for_task_dataset(task_id, dataset_id):
        try:
            config, cfg_err = ImportService._get_task_dataset_metric_configs(int(task_id), int(dataset_id))
            if cfg_err:
                return {"status": "error", "message": cfg_err}

            metric_names_for_score = [m for m in (config.get("metric_names") or []) if str(m).strip() and str(m).strip() != "avg"]
            if not metric_names_for_score:
                return {"status": "error", "message": "no metrics configured"}

            avg_metric = ImportService._get_or_create_metric("avg")
            if not avg_metric:
                return {"status": "error", "message": "avg metric not found"}

            batches = (
                ImportBatch.query.filter_by(task_id=int(task_id), dataset_id=int(dataset_id), status="success")
                .filter(ImportBatch.llm_model_id.isnot(None))
                .order_by(ImportBatch.id.asc())
                .all()
            )

            task_type_name = ""
            try:
                t = Task.query.get(int(task_id))
                if t and t.task_type_id:
                    tt = TaskType.query.get(int(t.task_type_id))
                    if tt and tt.task_name:
                        task_type_name = str(tt.task_name)
            except Exception:
                task_type_name = ""

            created = 0
            for b in batches:
                exists = (
                    db.session.query(ModelResult.id)
                    .join(Metric, Metric.id == ModelResult.metric_id)
                    .filter(ModelResult.batch_id == int(b.id), Metric.metric_name == "avg")
                    .first()
                )
                if exists:
                    continue

                rows = (
                    db.session.query(Metric.metric_name, ModelResult.metric_value)
                    .join(Metric, Metric.id == ModelResult.metric_id)
                    .filter(ModelResult.batch_id == int(b.id), Metric.metric_name.in_(metric_names_for_score))
                    .all()
                )
                metric_map = {str(n): float(v) for (n, v) in rows if n and v is not None}
                metric_items = {m: metric_map.get(m) for m in metric_names_for_score if isinstance(metric_map.get(m), (int, float))}
                if any(m not in metric_items for m in metric_names_for_score):
                    continue

                method = config.get("method")
                score = None
                if method == "average":
                    score = sum(metric_items[m] for m in metric_names_for_score) / float(len(metric_names_for_score))
                elif method == "weighted_average":
                    weights = config.get("weights") or {}
                    if any(weights.get(m) is None for m in metric_names_for_score):
                        continue
                    total_w = sum(float(weights[m]) for m in metric_names_for_score)
                    if abs(total_w - 1.0) > 1e-6:
                        continue
                    score = sum(metric_items[m] * float(weights[m]) for m in metric_names_for_score)
                elif method == "custom_formula":
                    try:
                        score = ImportService._safe_eval_formula(config.get("formula"), metric_items, task_type_name)
                    except Exception:
                        score = None

                if score is None:
                    continue

                mr = ModelResult(
                    batch_id=int(b.id),
                    model_id=int(b.llm_model_id),
                    task_id=int(b.task_id),
                    dataset_id=int(b.dataset_id),
                    metric_id=int(avg_metric.id),
                    metric_value=float(score),
                    is_aggregate=True,
                )
                db.session.add(mr)
                created += 1

            if created:
                db.session.commit()
            return {"status": "success", "created": int(created)}
        except Exception as e:
            try:
                db.session.rollback()
            except Exception:
                pass
            return {"status": "error", "message": str(e)}

    @staticmethod
    def configure_task_dataset_metric_configs(task_id, dataset_id, metric_names, aggregation_method="average", aggregation_formula=None, weights=None):
        if not metric_names:
            return {"status": "error", "message": "metric_names is required"}
        if aggregation_method not in ("average", "weighted_average", "custom_formula"):
            return {"status": "error", "message": f"invalid aggregation_method '{aggregation_method}'"}

        metric_names = [str(x).strip() for x in metric_names if str(x).strip() and str(x).strip() != "avg"]
        uniq_names = []
        seen = set()
        for n in metric_names:
            if n in seen:
                continue
            seen.add(n)
            uniq_names.append(n)
        metric_names = uniq_names
        if not metric_names:
            return {"status": "error", "message": "metric_names is required"}

        weights = weights or {}
        parsed_weights = {}
        if aggregation_method == "weighted_average":
            total = 0.0
            for m in metric_names:
                if m not in weights:
                    return {"status": "error", "message": f"weight is required for metric '{m}'"}
                w = float(weights.get(m))
                parsed_weights[m] = w
                total += w
            if abs(total - 1.0) > 1e-6:
                return {"status": "error", "message": "sum of weights must be 1.0 for weighted_average"}
        elif aggregation_method == "average":
            auto = 1.0 / float(len(metric_names))
            for m in metric_names:
                parsed_weights[m] = auto
        elif aggregation_method == "custom_formula":
            if not aggregation_formula:
                return {"status": "error", "message": "aggregation_formula is required for custom_formula"}
            try:
                dummy_vars = {m: 1.0 for m in metric_names}
                ImportService._safe_eval_formula(aggregation_formula, dummy_vars)
            except Exception as e:
                return {"status": "error", "message": f"invalid aggregation_formula: {str(e)}"}

        ImportService._ensure_task_dataset_link(int(task_id), int(dataset_id))
        TaskDatasetMetricConfig.query.filter_by(task_id=int(task_id), dataset_id=int(dataset_id)).delete(synchronize_session=False)
        for m in metric_names:
            mo = ImportService._get_or_create_metric(m)
            if not mo:
                continue
            db.session.add(
                TaskDatasetMetricConfig(
                    task_id=int(task_id),
                    dataset_id=int(dataset_id),
                    metric_id=int(mo.id),
                    metric_weight=(None if aggregation_method == "custom_formula" else parsed_weights.get(m)),
                    aggregation_method=aggregation_method,
                    aggregation_formula=aggregation_formula if aggregation_method == "custom_formula" else None,
                )
            )
        db.session.commit()
        return {
            "status": "success",
            "task_id": int(task_id),
            "dataset_id": int(dataset_id),
            "metric_names": metric_names,
            "aggregation_method": aggregation_method,
            "aggregation_formula": aggregation_formula if aggregation_method == "custom_formula" else None,
        }

    @staticmethod
    def process_json_import(
        file_content,
        file_name,
        uploader="system",
        leaderboard_id=None,
        task_id=None,
        task_name=None,
        dataset_id=None,
        dataset_name=None,
        llm_model_id=None,
        model_name=None,
        results_text=None,
        results_task_key=None,
        dry_run=False,
        user_id=None,
    ):
        try:
            data = json.loads(file_content)
            file_hash = hashlib.sha256(file_content.encode()).hexdigest()

            dry_run = ImportService._parse_bool(dry_run)

            if leaderboard_id is None:
                return {"status": "error", "message": "leaderboard_id is required"}
            leaderboard = Leaderboard.query.get(int(leaderboard_id))
            if not leaderboard:
                return {"status": "error", "message": "leaderboard not found"}
            if user_id is not None and leaderboard.creator_id != int(user_id):
                return {"status": "error", "message": "permission denied"}

            task = None
            if task_id is not None and str(task_id).strip():
                task = Task.query.get(int(task_id))
            elif task_name:
                task = Task.query.filter_by(task_name=str(task_name)).first()
            if not task:
                return {"status": "error", "message": "task not found"}

            dataset = None
            if dataset_id is not None and str(dataset_id).strip():
                dataset = Dataset.query.get(int(dataset_id))
            elif dataset_name:
                dataset = Dataset.query.filter_by(dataset_name=str(dataset_name)).first()
            if not dataset:
                return {"status": "error", "message": "dataset not found"}

            ImportService._ensure_task_dataset_link(task.id, dataset.id)
            config = None

            llm_model = None
            if llm_model_id is not None and str(llm_model_id).strip():
                llm_model = LlmModel.query.get(int(llm_model_id))
            elif model_name:
                llm_model = LlmModel.query.filter_by(name=str(model_name)).first()
            if not llm_model:
                return {"status": "error", "message": "llm model not found"}

            duplicate_resp = ImportService._build_duplicate_import_response(
                leaderboard_id=leaderboard.id,
                task_id=task.id,
                dataset_id=dataset.id,
                llm_model_id=llm_model.id,
            )
            if duplicate_resp:
                return duplicate_resp

            samples_count = 0
            if isinstance(data, list):
                samples_count = len(data)
            elif isinstance(data, dict):
                samples_count = 1
                data = [data]
            else:
                return {"status": "error", "message": "invalid json format"}

            metric_items = {}
            metrics_norm = {}
            metric_alias_map = {}
            metric_alias_duplicates = {}
            selected_task = None
            if results_text:
                if not results_task_key:
                    return {"status": "error", "message": "results_task_key is required"}
                selected_task = results_task_key
                metrics_all, err = ImportService.extract_metrics_from_results_text(
                    results_text,
                    selected_task,
                    allowed_metrics=None,
                    require_all=False,
                )
                if err:
                    return {"status": "error", "message": err}
                metrics_all = metrics_all or {}

                task_type_name = ""
                try:
                    tt = TaskType.query.get(int(task.task_type_id)) if task and task.task_type_id else None
                    if tt and tt.task_name:
                        task_type_name = str(tt.task_name)
                except Exception:
                    task_type_name = ""

                metrics_norm, metric_alias_map, metric_alias_duplicates = ImportService.normalize_metrics_dict(metrics_all, task_type_name)

                if not dry_run:
                    for m in list(metrics_norm.keys()):
                        ImportService._get_or_create_metric(m)

                config, config_err = ImportService._get_task_dataset_metric_configs(task.id, dataset.id)
                if config_err == "no metric configs for this task and dataset":
                    metric_names = list(metrics_norm.keys())
                    if metric_names:
                        if dry_run:
                            config = {"method": "average", "formula": None, "metric_names": metric_names, "weights": {}}
                            config_err = None
                        else:
                            ImportService._ensure_task_dataset_metric_configs(
                                task_id=task.id,
                                dataset_id=dataset.id,
                                metric_names=metric_names,
                                aggregation_method="average",
                                aggregation_formula=None,
                            )
                            config, config_err = ImportService._get_task_dataset_metric_configs(task.id, dataset.id)
                if config_err:
                    return {"status": "error", "message": config_err}

                metric_names_for_score = [m for m in (config.get("metric_names") or []) if str(m).strip() and str(m).strip() != "avg"]
                metric_items = {m: metrics_norm[m] for m in metric_names_for_score if m in metrics_norm}
                missing_required = [m for m in metric_names_for_score if m not in metric_items]
                if missing_required:
                    return {"status": "error", "message": f"missing metrics: {', '.join(missing_required)}"}

            score = None
            if metric_items:
                method = config["method"]
                if method == "average":
                    score = sum(metric_items[m] for m in metric_names_for_score) / float(len(metric_names_for_score))
                elif method == "weighted_average":
                    weights = config["weights"]
                    if any(weights.get(m) is None for m in metric_names_for_score):
                        return {"status": "error", "message": "weight is required for weighted_average"}
                    total_w = sum(weights[m] for m in metric_names_for_score)
                    if abs(total_w - 1.0) > 1e-6:
                        return {"status": "error", "message": "sum of weights must be 1.0 for weighted_average"}
                    score = sum(metric_items[m] * weights[m] for m in metric_names_for_score)
                elif method == "custom_formula":
                    score = ImportService._safe_eval_formula(config["formula"], metric_items, task_type_name)
                else:
                    return {"status": "error", "message": f"invalid aggregation_method '{method}'"}

            import_mode = "combo" if results_text else "json_only"

            if dry_run:
                return {
                    "status": "success",
                    "dry_run": True,
                    "import_mode": import_mode,
                    "samples_count": samples_count,
                    "metrics": metrics_norm,
                    "metrics_count": len(metrics_norm),
                    "metrics_used_for_score": metric_items,
                    "metrics_used_count": len(metric_items),
                    "score": score,
                    "selected_task_key": selected_task,
                    "metric_alias_map": metric_alias_map,
                    "metric_alias_duplicates": metric_alias_duplicates,
                }
            
            batch_no = datetime.now().strftime("%Y%m%d%H%M%S%f")
            batch = ImportBatch(
                batch_no=batch_no,
                uploader=uploader,
                file_name=file_name,
                file_hash=file_hash,
                status='pending',
                leaderboard_id=leaderboard.id,
                task_id=task.id,
                dataset_id=dataset.id,
                llm_model_id=llm_model.id,
                import_mode=import_mode,
            )
            db.session.add(batch)
            db.session.flush()

            samples_to_add = []
            for item in data:
                doc_id = item.get("doc_id")
                if doc_id is None:
                    doc_id = ""
                sample = Sample(
                    batch_id=batch.id,
                    doc_id=str(doc_id),
                    prompt_0=item.get("prompt_0"),
                    logit_0=item.get("logit_0"),
                    truth=item.get("truth"),
                    raw_json=item,
                )
                samples_to_add.append(sample)

            if samples_to_add:
                db.session.bulk_save_objects(samples_to_add)

            results_to_add = []
            for metric_name, metric_value in (metrics_norm or {}).items():
                mr = ImportService._build_model_result(
                    batch_id=batch.id,
                    llm_model_id=llm_model.id,
                    task_id=task.id,
                    dataset_id=dataset.id,
                    metric_name=metric_name,
                    metric_value=float(metric_value),
                    is_aggregate=True,
                )
                if mr:
                    results_to_add.append(mr)

            if score is not None:
                mr = ImportService._build_model_result(
                    batch_id=batch.id,
                    llm_model_id=llm_model.id,
                    task_id=task.id,
                    dataset_id=dataset.id,
                    metric_name="avg",
                    metric_value=float(score),
                    is_aggregate=True,
                )
                if mr:
                    results_to_add.append(mr)

            if results_to_add:
                db.session.bulk_save_objects(results_to_add)

            batch.status = 'success'
            ImportService._ensure_data_pool_entry(
                batch_id=batch.id,
                owner_user_id=int(user_id) if user_id is not None else None,
                source_kind="file",
            )
            db.session.commit()
            return {
                "status": "success",
                "batch_no": batch_no,
                "import_mode": import_mode,
                "samples_count": len(samples_to_add),
                "metrics": metrics_norm,
                "metrics_count": len(results_to_add),
                "score": score,
                "selected_task_key": selected_task,
                "metric_alias_map": metric_alias_map,
                "metric_alias_duplicates": metric_alias_duplicates,
            }

        except Exception as e:
            db.session.rollback()
            return {"status": "error", "message": str(e)}

    @staticmethod
    def attach_json_local_import(
        json_path,
        uploader="system",
        leaderboard_id=None,
        task_id=None,
        dataset_id=None,
        llm_model_id=None,
        dry_run=False,
        user_id=None,
    ):
        try:
            dry_run = ImportService._parse_bool(dry_run)

            if not json_path or not str(json_path).strip():
                return {"status": "error", "message": "json_path is required"}
            json_path = str(json_path).strip()
            if not os.path.exists(json_path):
                return {"status": "error", "message": "json file not found"}

            if leaderboard_id is None:
                return {"status": "error", "message": "leaderboard_id is required"}
            leaderboard = Leaderboard.query.get(int(leaderboard_id))
            if not leaderboard:
                return {"status": "error", "message": "leaderboard not found"}
            if user_id is not None and leaderboard.creator_id != int(user_id):
                return {"status": "error", "message": "permission denied"}

            if task_id is None or not str(task_id).strip():
                return {"status": "error", "message": "task_id is required"}
            task = Task.query.get(int(task_id))
            if not task:
                return {"status": "error", "message": "task not found"}

            if dataset_id is None or not str(dataset_id).strip():
                return {"status": "error", "message": "dataset_id is required"}
            dataset = Dataset.query.get(int(dataset_id))
            if not dataset:
                return {"status": "error", "message": "dataset not found"}

            if not TaskDatasetConfig.query.filter_by(task_id=task.id, dataset_id=dataset.id).first():
                return {"status": "error", "message": "dataset is not linked to task"}

            if llm_model_id is None or not str(llm_model_id).strip():
                return {"status": "error", "message": "llm_model_id is required"}
            llm_model = LlmModel.query.get(int(llm_model_id))
            if not llm_model:
                return {"status": "error", "message": "llm model not found"}

            duplicate_resp = ImportService._build_duplicate_import_response(
                leaderboard_id=leaderboard.id,
                task_id=task.id,
                dataset_id=dataset.id,
                llm_model_id=llm_model.id,
            )
            if duplicate_resp:
                return duplicate_resp

            with open(json_path, "r", encoding="utf-8", errors="ignore") as f:
                file_content = f.read()

            file_hash = hashlib.sha256(file_content.encode()).hexdigest()
            try:
                data = json.loads(file_content)
            except Exception:
                return {"status": "error", "message": "invalid json format"}

            if isinstance(data, list):
                items = data
            elif isinstance(data, dict):
                items = [data]
            else:
                items = []

            samples_count = 0
            for item in items:
                if isinstance(item, dict):
                    samples_count += 1

            latest = (
                ImportBatch.query.filter_by(
                    leaderboard_id=leaderboard.id,
                    task_id=task.id,
                    dataset_id=dataset.id,
                    llm_model_id=llm_model.id,
                    status="success",
                )
                .order_by(ImportBatch.id.desc())
                .first()
            )

            import_mode = "json_only"
            if latest:
                batch = latest
                if batch.import_mode == "text_only":
                    import_mode = "combo"
                else:
                    import_mode = batch.import_mode or "combo"
            else:
                batch_no = datetime.now().strftime("%Y%m%d%H%M%S%f")
                batch = ImportBatch(
                    batch_no=batch_no,
                    uploader=uploader,
                    file_name=os.path.basename(json_path),
                    file_hash=file_hash,
                    status="pending",
                    leaderboard_id=leaderboard.id,
                    task_id=task.id,
                    dataset_id=dataset.id,
                    llm_model_id=llm_model.id,
                    import_mode=import_mode,
                )
                db.session.add(batch)
                db.session.flush()

            if dry_run:
                return {
                    "status": "success",
                    "dry_run": True,
                    "batch_id": int(batch.id) if batch.id else None,
                    "import_mode": import_mode,
                    "samples_count": samples_count,
                    "local_json_path": json_path,
                }

            batch.local_json_path = json_path
            batch.file_hash = file_hash
            batch.import_mode = import_mode

            Sample.query.filter_by(batch_id=batch.id).delete(synchronize_session=False)

            samples_to_add = []
            for item in items:
                if not isinstance(item, dict):
                    continue
                doc_id = item.get("doc_id")
                if doc_id is None:
                    doc_id = ""
                sample = Sample(
                    batch_id=batch.id,
                    doc_id=str(doc_id),
                    prompt_0=item.get("prompt_0"),
                    logit_0=item.get("logit_0"),
                    truth=item.get("truth"),
                    raw_json=item,
                )
                samples_to_add.append(sample)

            if samples_to_add:
                db.session.bulk_save_objects(samples_to_add)

            batch.status = "success"
            ImportService._ensure_data_pool_entry(
                batch_id=batch.id,
                owner_user_id=int(user_id) if user_id is not None else None,
                source_kind="file",
            )
            db.session.commit()

            return {
                "status": "success",
                "dry_run": False,
                "batch_id": int(batch.id),
                "import_mode": import_mode,
                "samples_count": len(samples_to_add),
                "local_json_path": json_path,
            }
        except Exception as e:
            db.session.rollback()
            return {"status": "error", "message": str(e)}

    @staticmethod
    def process_text_import(
        results_text,
        file_name="results.txt",
        uploader="system",
        leaderboard_id=None,
        task_id=None,
        task_name=None,
        dataset_id=None,
        dataset_name=None,
        llm_model_id=None,
        model_name=None,
        results_task_key=None,
        dry_run=False,
        user_id=None,
        overwrite=False,
    ):
        try:
            dry_run = ImportService._parse_bool(dry_run)
            overwrite = ImportService._parse_bool(overwrite)
            if leaderboard_id is None:
                return {"status": "error", "message": "leaderboard_id is required"}
            leaderboard = Leaderboard.query.get(int(leaderboard_id))
            if not leaderboard:
                return {"status": "error", "message": "leaderboard not found"}
            if user_id is not None and leaderboard.creator_id != int(user_id):
                return {"status": "error", "message": "permission denied"}

            task = None
            if task_id is not None and str(task_id).strip():
                task = Task.query.get(int(task_id))
            elif task_name:
                task = Task.query.filter_by(task_name=str(task_name)).first()
            if not task:
                return {"status": "error", "message": "task not found"}

            dataset = None
            if dataset_id is not None and str(dataset_id).strip():
                dataset = Dataset.query.get(int(dataset_id))
            elif dataset_name:
                dataset = Dataset.query.filter_by(dataset_name=str(dataset_name)).first()
            if not dataset:
                return {"status": "error", "message": "dataset not found"}

            if not TaskDatasetConfig.query.filter_by(task_id=task.id, dataset_id=dataset.id).first():
                return {"status": "error", "message": "dataset is not linked to task"}

            llm_model = None
            if llm_model_id is not None and str(llm_model_id).strip():
                llm_model = LlmModel.query.get(int(llm_model_id))
            elif model_name:
                llm_model = LlmModel.query.filter_by(name=str(model_name)).first()
            if not llm_model:
                return {"status": "error", "message": "llm model not found"}

            overwritten_batches = 0
            if overwrite and not dry_run:
                overwritten_batches = ImportService._delete_existing_imports(
                    leaderboard_id=leaderboard.id,
                    task_id=task.id,
                    dataset_id=dataset.id,
                    llm_model_id=llm_model.id,
                )
            else:
                duplicate_resp = ImportService._build_duplicate_import_response(
                    leaderboard_id=leaderboard.id,
                    task_id=task.id,
                    dataset_id=dataset.id,
                    llm_model_id=llm_model.id,
                )
                if duplicate_resp:
                    return duplicate_resp

            if not results_task_key:
                return {"status": "error", "message": "results_task_key is required"}
            selected_task = results_task_key

            metrics_all, err = ImportService.extract_metrics_from_results_text(
                results_text,
                selected_task,
                allowed_metrics=None,
                require_all=False,
            )
            if err:
                return {"status": "error", "message": err}
            metrics_all = metrics_all or {}

            task_type_name = ""
            try:
                tt = TaskType.query.get(int(task.task_type_id)) if task and task.task_type_id else None
                if tt and tt.task_name:
                    task_type_name = str(tt.task_name)
            except Exception:
                task_type_name = ""

            metrics_norm, metric_alias_map, metric_alias_duplicates = ImportService.normalize_metrics_dict(metrics_all, task_type_name)

            if not dry_run:
                for m in list(metrics_norm.keys()):
                    ImportService._get_or_create_metric(m)

            config, config_err = ImportService._get_task_dataset_metric_configs(task.id, dataset.id)
            need_config = (config_err == "no metric configs for this task and dataset")
            
            parsed_metric_names = list(metrics_norm.keys()) # Define it here

            if need_config:
                return {
                    "status": "success",
                    "need_config": True,
                    "task_id": int(task.id),
                    "dataset_id": int(dataset.id),
                    "parsed_metrics": parsed_metric_names,
                    "current_method": (config or {}).get("method"),
                    "current_formula": (config or {}).get("formula"),
                    "current_weights": (config or {}).get("weights") or {},
                }
            
            if config_err:
                return {"status": "error", "message": config_err}

            metric_names_for_score = [m for m in (config.get("metric_names") or []) if str(m).strip() and str(m).strip() != "avg"]
            metric_items = {m: metrics_norm[m] for m in metric_names_for_score if m in metrics_norm}
            missing_required = [m for m in metric_names_for_score if m not in metric_items]
            if missing_required:
                return {"status": "error", "message": f"missing metrics: {', '.join(missing_required)}"}

            method = config["method"]
            if method == "average":
                score = sum(metric_items[m] for m in metric_names_for_score) / float(len(metric_names_for_score))
            elif method == "weighted_average":
                weights = config["weights"]
                if any(weights.get(m) is None for m in metric_names_for_score):
                    return {"status": "error", "message": "weight is required for weighted_average"}
                total_w = sum(weights[m] for m in metric_names_for_score)
                if abs(total_w - 1.0) > 1e-6:
                    return {"status": "error", "message": "sum of weights must be 1.0 for weighted_average"}
                score = sum(metric_items[m] * weights[m] for m in metric_names_for_score)
            elif method == "custom_formula":
                score = ImportService._safe_eval_formula(config["formula"], metric_items, task_type_name)
            else:
                return {"status": "error", "message": f"invalid aggregation_method '{method}'"}

            if dry_run:
                return {
                    "status": "success",
                    "dry_run": True,
                    "import_mode": "text_only",
                    "metrics": metrics_norm,
                    "metrics_count": len(metrics_norm),
                    "metrics_used_for_score": metric_items,
                    "metrics_used_count": len(metric_items),
                    "score": score,
                    "selected_task_key": selected_task,
                    "metric_alias_map": metric_alias_map,
                    "metric_alias_duplicates": metric_alias_duplicates,
                }

            file_hash = hashlib.sha256(str(results_text).encode()).hexdigest()
            batch_no = datetime.now().strftime("%Y%m%d%H%M%S%f")
            batch = ImportBatch(
                batch_no=batch_no,
                uploader=uploader,
                file_name=file_name,
                file_hash=file_hash,
                status='pending',
                leaderboard_id=leaderboard.id,
                task_id=task.id,
                dataset_id=dataset.id,
                llm_model_id=llm_model.id,
                import_mode="text_only",
            )
            db.session.add(batch)
            db.session.flush()

            results_to_add = []
            for metric_name, metric_value in (metrics_norm or {}).items():
                mr = ImportService._build_model_result(
                    batch_id=batch.id,
                    llm_model_id=llm_model.id,
                    task_id=task.id,
                    dataset_id=dataset.id,
                    metric_name=metric_name,
                    metric_value=float(metric_value),
                    is_aggregate=True,
                )
                if mr:
                    results_to_add.append(mr)
            mr_avg = ImportService._build_model_result(
                batch_id=batch.id,
                llm_model_id=llm_model.id,
                task_id=task.id,
                dataset_id=dataset.id,
                metric_name="avg",
                metric_value=float(score),
                is_aggregate=True,
            )
            if mr_avg:
                results_to_add.append(mr_avg)
            if results_to_add:
                db.session.bulk_save_objects(results_to_add)

            batch.status = "success"
            ImportService._ensure_data_pool_entry(
                batch_id=batch.id,
                owner_user_id=int(user_id) if user_id is not None else None,
                source_kind="file",
            )
            db.session.commit()
            return {
                "status": "success",
                "batch_no": batch_no,
                "import_mode": "text_only",
                "metrics": metrics_norm,
                "metrics_count": len(results_to_add),
                "score": score,
                "selected_task_key": selected_task,
                "metric_alias_map": metric_alias_map,
                "metric_alias_duplicates": metric_alias_duplicates,
                "overwrite": overwrite,
                "overwritten_batches": int(overwritten_batches),
            }

        except Exception as e:
            db.session.rollback()
            return {"status": "error", "message": str(e)}

    @staticmethod
    def process_local_directory_import(
        root_dir,
        dataset_json_name,
        results_task_key,
        leaderboard_id,
        task_id=None,
        task_name=None,
        dataset_id=None,
        dataset_name=None,
        llm_model_id=None,
        model_name=None,
        uploader="system",
        dry_run=False,
        user_id=None,
    ):
        try:
            dry_run = ImportService._parse_bool(dry_run)

            if not root_dir or not str(root_dir).strip():
                return {"status": "error", "message": "root_dir is required"}

            if not results_task_key:
                return {"status": "error", "message": "results_task_key is required"}

            if leaderboard_id is None:
                return {"status": "error", "message": "leaderboard_id is required"}
            leaderboard = Leaderboard.query.get(int(leaderboard_id))
            if not leaderboard:
                return {"status": "error", "message": "leaderboard not found"}
            if user_id is not None and leaderboard.creator_id != int(user_id):
                return {"status": "error", "message": "permission denied"}

            task = None
            if task_id is not None and str(task_id).strip():
                task = Task.query.get(int(task_id))
            elif task_name:
                task = Task.query.filter_by(task_name=str(task_name)).first()
            if not task:
                return {"status": "error", "message": "task not found"}

            dataset = None
            if dataset_id is not None and str(dataset_id).strip():
                dataset = Dataset.query.get(int(dataset_id))
            elif dataset_name:
                dataset = Dataset.query.filter_by(dataset_name=str(dataset_name)).first()
            if not dataset:
                return {"status": "error", "message": "dataset not found"}

            if not TaskDatasetConfig.query.filter_by(task_id=task.id, dataset_id=dataset.id).first():
                return {"status": "error", "message": "dataset is not linked to task"}

            task_type_name = ""
            try:
                tt = TaskType.query.get(int(task.task_type_id)) if task and task.task_type_id else None
                if tt and tt.task_name:
                    task_type_name = str(tt.task_name)
            except Exception:
                task_type_name = ""

            config, config_err = ImportService._get_task_dataset_metric_configs(task.id, dataset.id)
            if config_err and config_err != "no metric configs for this task and dataset":
                return {"status": "error", "message": config_err}
            if config_err == "no metric configs for this task and dataset":
                config = None

            metric_names_for_score = [m for m in (config.get("metric_names") or []) if str(m).strip() and str(m).strip() != "avg"] if config else []

            results = []
            root = str(root_dir)
            for entry in os.scandir(root):
                if not entry.is_dir():
                    continue

                model_dir = entry.path
                model_dir_name = os.path.basename(model_dir)

                is_closed_source = model_dir_name.lower().startswith("gpt")

                results_path = os.path.join(model_dir, "results.txt")
                if not os.path.exists(results_path):
                    results.append({
                        "model_name": model_dir_name,
                        "status": "failed",
                        "error": "results.txt not found",
                        "local_results_path": results_path,
                        "local_json_path": None,
                    })
                    continue

                try:
                    results_text = open(results_path, "r", encoding="utf-8", errors="ignore").read()
                except Exception as e:
                    results.append({
                        "model_name": model_dir_name,
                        "status": "failed",
                        "error": f"failed to read results.txt: {e}",
                        "local_results_path": results_path,
                        "local_json_path": None,
                    })
                    continue

                metrics_all, err = ImportService.extract_metrics_from_results_text(
                    results_text,
                    results_task_key,
                    allowed_metrics=None,
                    require_all=False,
                )
                if err:
                    results.append({
                        "model_name": model_dir_name,
                        "status": "failed",
                        "error": err,
                        "local_results_path": results_path,
                        "local_json_path": None,
                    })
                    continue
                metrics_all = metrics_all or {}

                metrics_norm, metric_alias_map, metric_alias_duplicates = ImportService.normalize_metrics_dict(metrics_all, task_type_name)

                if not dry_run:
                    for m in list(metrics_norm.keys()):
                        ImportService._get_or_create_metric(m)

                if config is None:
                    metric_names_for_score = list(metrics_norm.keys())
                    if not metric_names_for_score:
                        results.append({
                            "model_name": model_dir_name,
                            "status": "failed",
                            "error": "no metrics parsed from results.txt",
                            "local_results_path": results_path,
                            "local_json_path": None,
                        })
                        continue
                    if not dry_run:
                        ImportService._ensure_task_dataset_metric_configs(
                            task_id=task.id,
                            dataset_id=dataset.id,
                            metric_names=metric_names_for_score,
                            aggregation_method="average",
                            aggregation_formula=None,
                        )
                        config, config_err = ImportService._get_task_dataset_metric_configs(task.id, dataset.id)
                        if config_err:
                            results.append({
                                "model_name": model_dir_name,
                                "status": "failed",
                                "error": config_err,
                                "local_results_path": results_path,
                                "local_json_path": None,
                            })
                            continue

                metric_items = {m: metrics_norm[m] for m in metric_names_for_score if m in metrics_norm}
                missing_required = [m for m in metric_names_for_score if m not in metric_items]
                if missing_required:
                    results.append({
                        "model_name": model_dir_name,
                        "status": "failed",
                        "error": f"missing metrics: {', '.join(missing_required)}",
                        "local_results_path": results_path,
                        "local_json_path": None,
                    })
                    continue

                method = (config["method"] if config else "average")
                if method == "average":
                    score = sum(metric_items[m] for m in metric_names_for_score) / float(len(metric_names_for_score))
                elif method == "weighted_average":
                    weights = config["weights"]
                    if any(weights.get(m) is None for m in metric_names_for_score):
                        results.append({
                            "model_name": model_dir_name,
                            "status": "failed",
                            "error": "weight is required for weighted_average",
                            "local_results_path": results_path,
                            "local_json_path": None,
                        })
                        continue
                    total_w = sum(weights[m] for m in metric_names_for_score)
                    if abs(total_w - 1.0) > 1e-6:
                        results.append({
                            "model_name": model_dir_name,
                            "status": "failed",
                            "error": "sum of weights must be 1.0 for weighted_average",
                            "local_results_path": results_path,
                            "local_json_path": None,
                        })
                        continue
                    score = sum(metric_items[m] * weights[m] for m in metric_names_for_score)
                elif method == "custom_formula":
                    score = ImportService._safe_eval_formula(config["formula"], metric_items, task_type_name)
                else:
                    results.append({
                        "model_name": model_dir_name,
                        "status": "failed",
                        "error": f"invalid aggregation_method '{method}'",
                        "local_results_path": results_path,
                        "local_json_path": None,
                    })
                    continue

                local_json_path = None
                if not is_closed_source and dataset_json_name:
                    candidate = os.path.join(model_dir, dataset_json_name)
                    if os.path.exists(candidate):
                        local_json_path = candidate

                if dry_run:
                    results.append({
                        "model_name": model_dir_name,
                        "status": "success",
                        "dry_run": True,
                        "metrics": metrics_norm,
                        "metrics_used_for_score": metric_items,
                        "metric_alias_map": metric_alias_map,
                        "metric_alias_duplicates": metric_alias_duplicates,
                        "score": score,
                        "local_results_path": results_path,
                        "local_json_path": local_json_path,
                        "import_mode": "text_only" if is_closed_source or not local_json_path else "combo",
                    })
                    continue

                llm_model = None
                if llm_model_id is not None and str(llm_model_id).strip():
                    llm_model = LlmModel.query.get(int(llm_model_id))
                elif model_name:
                    llm_model = LlmModel.query.filter_by(name=str(model_name)).first()
                if not llm_model:
                    llm_model = LlmModel.query.filter_by(name=model_dir_name).first()
                if not llm_model:
                    llm_model = LlmModel(name=model_dir_name, params="unknown", release_date=None, cost_description=None)
                    db.session.add(llm_model)
                    db.session.flush()

                duplicate_resp = ImportService._build_duplicate_import_response(
                    leaderboard_id=leaderboard.id,
                    task_id=task.id,
                    dataset_id=dataset.id,
                    llm_model_id=llm_model.id,
                )
                if duplicate_resp:
                    results.append({
                        "model_name": model_dir_name,
                        "status": "failed",
                        "error": duplicate_resp.get("message"),
                        "duplicates": duplicate_resp.get("duplicates") or [],
                        "local_results_path": results_path,
                        "local_json_path": local_json_path,
                    })
                    continue

                file_hash = hashlib.sha256(results_text.encode()).hexdigest()
                batch_no = datetime.now().strftime("%Y%m%d%H%M%S%f")
                import_mode = "text_only" if is_closed_source or not local_json_path else "combo"

                batch = ImportBatch(
                    batch_no=batch_no,
                    uploader=uploader,
                    file_name="results.txt",
                    local_results_path=results_path,
                    local_json_path=local_json_path,
                    file_hash=file_hash,
                    status="pending",
                    leaderboard_id=leaderboard.id,
                    task_id=task.id,
                    dataset_id=dataset.id,
                    llm_model_id=llm_model.id,
                    import_mode=import_mode,
                )
                db.session.add(batch)
                db.session.flush()

                mr = []
                for metric_name, metric_value in (metrics_norm or {}).items():
                    mri = ImportService._build_model_result(
                        batch_id=batch.id,
                        llm_model_id=llm_model.id,
                        task_id=task.id,
                        dataset_id=dataset.id,
                        metric_name=metric_name,
                        metric_value=float(metric_value),
                        is_aggregate=True,
                    )
                    if mri:
                        mr.append(mri)
                mra = ImportService._build_model_result(
                    batch_id=batch.id,
                    llm_model_id=llm_model.id,
                    task_id=task.id,
                    dataset_id=dataset.id,
                    metric_name="avg",
                    metric_value=float(score),
                    is_aggregate=True,
                )
                if mra:
                    mr.append(mra)
                db.session.bulk_save_objects(mr)
                batch.status = "success"
                results.append({
                    "model_name": llm_model.name,
                    "status": "success",
                    "batch_no": batch_no,
                    "metrics": metrics_norm,
                    "metrics_used_for_score": metric_items,
                    "metric_alias_map": metric_alias_map,
                    "metric_alias_duplicates": metric_alias_duplicates,
                    "score": score,
                    "local_results_path": results_path,
                    "local_json_path": local_json_path,
                    "import_mode": import_mode,
                })

            if not dry_run:
                db.session.commit()

            return {
                "status": "success",
                "dry_run": dry_run,
                "count": len(results),
                "results": results,
            }

        except Exception as e:
            db.session.rollback()
            return {"status": "error", "message": str(e)}

    @staticmethod
    def process_excel_import(file_stream, file_name, uploader="system"):
        """
        Process uploaded Excel file and store in database.
        """
        try:
            df = pd.read_excel(file_stream)
            file_stream.seek(0)
            file_hash = hashlib.sha256(file_stream.read()).hexdigest()
            
            # Create import batch
            batch_no = datetime.now().strftime("%Y%m%d%H%M%S%f")
            batch = ImportBatch(
                batch_no=batch_no,
                uploader=uploader,
                file_name=file_name,
                file_hash=file_hash,
                status='pending'
            )
            db.session.add(batch)
            db.session.flush()

            results_to_add = []
            
            id_required_cols = {'model_id', 'task_id', 'dataset_id'}
            legacy_required_cols = {'model_name', 'task_id', 'dataset_key'}
            use_id_mode = id_required_cols.issubset(df.columns)

            if use_id_mode or legacy_required_cols.issubset(df.columns):
                # Check if it's long format or wide format
                if ('metric_id' in df.columns and 'metric_value' in df.columns) or ('metric_name' in df.columns and 'metric_value' in df.columns):
                    # Long format
                    for _, row in df.iterrows():
                        if use_id_mode:
                            llm_model = LlmModel.query.get(int(row['model_id'])) if pd.notnull(row['model_id']) else None
                            task = Task.query.get(int(row['task_id'])) if pd.notnull(row['task_id']) else None
                            dataset = Dataset.query.get(int(row['dataset_id'])) if pd.notnull(row['dataset_id']) else None
                        else:
                            llm_model = ImportService._get_or_create_llm_model(str(row['model_name']))
                            task = Task.query.get(int(row['task_id'])) if pd.notnull(row['task_id']) else None
                            dataset = ImportService._get_or_create_dataset(str(row['dataset_key']), "unknown")

                        if not llm_model or not task or not dataset:
                            continue

                        metric_name = None
                        if 'metric_id' in df.columns and pd.notnull(row['metric_id']):
                            metric_obj = Metric.query.get(int(row['metric_id']))
                            metric_name = metric_obj.metric_name if metric_obj else None
                        if not metric_name and 'metric_name' in df.columns and pd.notnull(row['metric_name']):
                            metric_name = str(row['metric_name'])
                        if not metric_name:
                            continue

                        result = ImportService._build_model_result(
                            batch_id=batch.id,
                            llm_model_id=llm_model.id,
                            task_id=task.id,
                            dataset_id=dataset.id,
                            metric_name=metric_name,
                            metric_value=float(row['metric_value']),
                            is_aggregate=True,
                        )
                        if result:
                            results_to_add.append(result)
                else:
                    # Wide format: other columns are metric names
                    base_cols = id_required_cols if use_id_mode else legacy_required_cols
                    metric_cols = [c for c in df.columns if c not in base_cols]
                    for _, row in df.iterrows():
                        if use_id_mode:
                            llm_model = LlmModel.query.get(int(row['model_id'])) if pd.notnull(row['model_id']) else None
                            task = Task.query.get(int(row['task_id'])) if pd.notnull(row['task_id']) else None
                            dataset = Dataset.query.get(int(row['dataset_id'])) if pd.notnull(row['dataset_id']) else None
                        else:
                            llm_model = ImportService._get_or_create_llm_model(str(row['model_name']))
                            task = Task.query.get(int(row['task_id'])) if pd.notnull(row['task_id']) else None
                            dataset = ImportService._get_or_create_dataset(str(row['dataset_key']), "unknown")
                        if not llm_model or not task or not dataset:
                            continue
                        for m_col in metric_cols:
                            if pd.notnull(row[m_col]) and isinstance(row[m_col], (int, float)):
                                result = ImportService._build_model_result(
                                    batch_id=batch.id,
                                    llm_model_id=llm_model.id,
                                    task_id=task.id,
                                    dataset_id=dataset.id,
                                    metric_name=m_col,
                                    metric_value=float(row[m_col]),
                                    is_aggregate=True,
                                )
                                if result:
                                    results_to_add.append(result)

            if results_to_add:
                db.session.bulk_save_objects(results_to_add)
                batch.status = 'success'
                ImportService._ensure_data_pool_entry(
                    batch_id=batch.id,
                    owner_user_id=int(uploader) if str(uploader).isdigit() else None,
                    source_kind="file",
                )
                db.session.commit()
                return {"status": "success", "batch_no": batch_no, "count": len(results_to_add)}
            else:
                batch.status = 'failed'
                batch.error_msg = "No valid data found in Excel. Required columns: model_id, task_id, dataset_id (preferred) or model_name, task_id, dataset_key"
                db.session.commit()
                return {"status": "error", "message": "No valid data found"}

        except Exception as e:
            db.session.rollback()
            return {"status": "error", "message": str(e)}

    @staticmethod
    def get_import_history():
        batches = ImportBatch.query.order_by(ImportBatch.upload_time.desc()).all()
        return [{
            "batch_no": b.batch_no,
            "upload_time": b.upload_time.isoformat(),
            "uploader": b.uploader,
            "file_name": b.file_name,
            "status": b.status,
            "error_msg": b.error_msg,
            "leaderboard_id": b.leaderboard_id,
            "task_id": b.task_id,
            "dataset_id": b.dataset_id,
            "llm_model_id": b.llm_model_id,
            "import_mode": b.import_mode,
        } for b in batches]
