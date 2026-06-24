"""
Debug script to correctly fetch LLM model logos from hf-mirror.com
"""

import os
import sys
sys.path.insert(0, os.path.abspath('src'))

import requests
from bs4 import BeautifulSoup

def fetch_hf_mirror_logo(model_name):
    """
    Fetch logo URL from hf-mirror.com for a given model name.
    Try common org patterns and direct URLs.
    """
    try:
        # Try common organization patterns for each model
        org_candidates = []
        lower = model_name.lower()
        
        # Map model name to likely organization
        if 'baichuan' in lower:
            org_candidates = ['baichuan-inc', 'baichuan', 'Baichuan']
        elif 'chatglm' in lower or 'glm' in lower:
            org_candidates = ['THUDM', 'thudm']
        elif 'qwen' in lower:
            org_candidates = ['Qwen', 'qwen', 'Qwenn']
        elif 'llama' in lower:
            org_candidates = ['meta-llama', 'meta', 'Meta']
        elif 'deepseek' in lower:
            org_candidates = ['deepseek-ai', 'deepseek', 'DeepSeek']
        elif 'mistral' in lower:
            org_candidates = ['mistralai', 'mistral', 'Mistral']
        elif 'bloomz' in lower or 'bloom' in lower:
            org_candidates = ['bigscience', 'BigScience']
        elif 'internlm' in lower:
            org_candidates = ['internlm', 'InternLM']
        elif 'seahorse' in lower or 'sealm' in lower or 'sealllm' in lower:
            org_candidates = ['SeaLLMs', 'sealms']
        elif 'typhoon' in lower:
            org_candidates = ['scb10x', 'Typhoon']
        elif 'polylm' in lower:
            org_candidates = ['polylm', 'polyAI']
        elif 'phogpt' in lower or 'pho' in lower:
            org_candidates = ['vinai', 'VinAI']
        elif 'cfgpt' in lower:
            org_candidates = ['WisdomShell']
        elif 'finma' in lower:
            org_candidates = ['FinMA', 'finma']
        elif 'disc-finllm' in lower:
            org_candidates = ['DISC', 'disc-finllm']
        else:
            # For unknown models, try exact name and some variations
            org_candidates = [model_name, model_name.lower(), model_name.upper()]
        
        for org in org_candidates:
            try:
                # Try direct model page URL
                model_page_url = f"https://hf-mirror.com/{org}/{model_name}"
                print(f"  Trying: {model_page_url}")
                
                resp = requests.get(model_page_url, timeout=5)
                if resp.status_code == 200:
                    model_soup = BeautifulSoup(resp.content, 'html.parser')
                    
                    # Find the avatar image - look for img with rounded-sm class
                    avatar_img = model_soup.find('img', {
                        'crossorigin': 'anonymous',
                        'class': lambda x: x and 'rounded-sm' in x if x else False
                    })
                    
                    if avatar_img and avatar_img.get('src'):
                        avatar_url = avatar_img.get('src')
                        if avatar_url.startswith('http'):
                            print(f"    [OK] Found logo: {avatar_url}")
                            return avatar_url
                    
                    # Fallback: look for any img with avatar in src or class
                    all_imgs = model_soup.find_all('img', src=True)
                    for img in all_imgs:
                        src = img.get('src', '')
                        classes = img.get('class', [])
                        if isinstance(classes, list):
                            classes = ' '.join(classes)
                        if ('cdn-avatars' in src or 'avatar' in src.lower() or 'avatar' in classes.lower()) and src.startswith('http'):
                            print(f"    [OK] Found fallback logo: {src}")
                            return src
                    
            except requests.exceptions.Timeout:
                continue
            except Exception as e:
                continue
        
        print(f"    [FAIL] No logo found for any org candidate")
        return None
        
    except Exception as e:
        print(f"    [FAIL] Error: {e}")
        return None


if __name__ == '__main__':
    from app import app
    
    with app.app_context():
        from models.llm_model import LlmModel
        
        models = LlmModel.query.all()
        print(f"\nFetching logos for {len(models)} models...\n")
        
        results = {}
        for m in models:
            if m and m.name:
                print(f"Model: {m.name}")
                logo_url = fetch_hf_mirror_logo(m.name)
                results[m.name] = logo_url
        
        print("\n\n=== PYTHON DICT FOR HARDCODING ===\n")
        for name, url in sorted(results.items()):
            if url:
                print(f'    "{name}": "{url}",')
            else:
                print(f'    # "{name}": None,  # Not found')
