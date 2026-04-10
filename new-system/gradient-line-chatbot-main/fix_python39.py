import os
import re

def fix_file(filepath):
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()
    original = content

    # Fix X | None → Optional[X]
    types = ['KolProcess', 'KolCampaign', 'KolLine', 'ChatStep', 'KolOrder',
             'KolVideo', 'Kol', 'str', 'int', 'dict', 'list', 'bool', 'float',
             'Session', 'Brand', 'BrandInfo', 'BrandCampaign', 'DateTime', 'datetime']
    for t in types:
        content = re.sub(rf'\b{t} \| None\b', f'Optional[{t}]', content)

    # Fix -> X | None: return types
    content = re.sub(r'-> ([\w\[\]]+) \| None:', r'-> Optional[\1]:', content)

    # Fix X | Y (union types not involving None)
    content = re.sub(r'\bstr \| int\b', 'Union[str, int]', content)

    # If Optional was used but not imported, add it
    needs_optional = 'Optional[' in content
    needs_union = 'Union[' in content

    # Check existing typing import
    if needs_optional or needs_union:
        # Find existing typing import line
        typing_match = re.search(r'^from typing import (.+)$', content, re.MULTILINE)
        if typing_match:
            existing = typing_match.group(1)
            additions = []
            if needs_optional and 'Optional' not in existing:
                additions.append('Optional')
            if needs_union and 'Union' not in existing:
                additions.append('Union')
            if additions:
                new_imports = existing + ', ' + ', '.join(additions)
                content = content.replace(
                    f'from typing import {existing}',
                    f'from typing import {new_imports}'
                )
        else:
            # No typing import exists — add one at top
            imports_to_add = []
            if needs_optional:
                imports_to_add.append('Optional')
            if needs_union:
                imports_to_add.append('Union')
            new_line = f'from typing import {", ".join(imports_to_add)}\n'
            content = new_line + content

    if content != original:
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(content)
        print(f"Fixed: {filepath}")

for root, dirs, files in os.walk('app'):
    dirs[:] = [d for d in dirs if d not in ['venv', '__pycache__']]
    for file in files:
        if file.endswith('.py'):
            fix_file(os.path.join(root, file))

print("All done!")