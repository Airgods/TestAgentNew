import os

exclude_dirs = {'.venv', '__pycache__', '.pytest_cache', '.ruff_cache', '.git'}
py_files = []

for root, dirs, files in os.walk('.'):
    # 过滤掉排除的目录
    dirs[:] = [d for d in dirs if d not in exclude_dirs]
    for file in files:
        if file.endswith('.py'):
            full_path = os.path.join(root, file)
            py_files.append(full_path)

print(f"Total .py files: {len(py_files)}")
print("\n文件列表:")
for f in sorted(py_files):
    print(f"  {f}")
