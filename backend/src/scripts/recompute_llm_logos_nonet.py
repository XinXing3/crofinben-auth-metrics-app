"""
Standalone script to recompute and update llm_models.logo_url using fallback heuristics only.
Run from repository root with the project's Python environment.
"""

if __name__ == '__main__':
    import os
    import sys
    # Add backend/src to sys.path so packages like `config` and other modules import correctly
    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
    if repo_root not in sys.path:
        sys.path.insert(0, repo_root)

    try:
        from app import app
    except Exception as e:
        print('Failed to import Flask app:', e)
        sys.exit(1)

    with app.app_context():
        from services.import_service import ImportService
        from models.llm_model import LlmModel
        from extensions import db

        models = LlmModel.query.all()
        print(f'Found {len(models)} models')
        found = 0
        for m in models:
            name = m.name if m and hasattr(m, 'name') else None
            org = getattr(m, 'organization', None)
            if not org:
                print(f'SKIP {name}: no organization')
                continue
            logo = ImportService.resolve_logo_from_organization(org, name)
            print(f'{name} ({org}) -> {logo}')
            if logo:
                found += 1
        print(f'Found {found} models with resolvable logos (no DB writes performed).')
