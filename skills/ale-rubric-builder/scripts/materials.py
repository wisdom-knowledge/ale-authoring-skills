"""Read the assistant-owned role map, never interpret a host session.json as our manifest."""
from pathlib import Path
from check_rubric import require, text
from judge_weight_check import read_json

NAME = 'rubric-materials.json'


def load_materials(root, required=False):
    path = Path(root) / NAME
    if not path.exists() and not required:
        return None
    data = read_json(path)
    require(isinstance(data, dict) and set(data) == {'task_id', 'outputs', 'reference_files'}, 'invalid rubric materials fields')
    require(text(data['task_id']), 'material task_id required')
    outputs = data['outputs']
    require(isinstance(outputs, dict) and set(outputs) == {'sota', 'seed'}, 'material roles must be sota/seed')
    require(all(s in ('provided', 'not_produced', 'unknown') for s in outputs.values()), 'invalid material output state')
    files = data['reference_files']
    require(isinstance(files, list) and all(text(f) and not Path(f).is_absolute() for f in files), 'reference_files must contain session-relative paths')
    require(all((root / f).resolve().is_relative_to(root) for f in files), 'reference path outside session')
    return data
