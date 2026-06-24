import os, sys
sys.path.insert(0, 'src')
from app import app

with app.app_context():
    from models.llm_model import LlmModel
    models = LlmModel.query.all()
    print(f"\nTotal models: {len(models)}\n")
    for m in models:
        org = getattr(m, 'organization', None)
        print(f"- {m.name}: organization={org}")
