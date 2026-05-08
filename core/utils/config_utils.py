import os
import shutil
import threading

from ruamel.yaml import YAML

CONFIG_PATH = 'config.yaml'
lock = threading.Lock()

yaml = YAML()
yaml.preserve_quotes = True

# -----------------------
# load & update config
# -----------------------

def get_ffmpeg_executable():
    # ------------
    # FFMPEG_PATH (e.g. from .env or shell) overrides config.yaml ffmpeg_path, then PATH.
    # ------------
    env_p = os.environ.get('FFMPEG_PATH', '').strip()
    if env_p and os.path.isfile(env_p) and os.access(env_p, os.X_OK):
        return os.path.abspath(env_p)
    try:
        cfg_p = load_key('ffmpeg_path')
        if isinstance(cfg_p, str) and cfg_p.strip():
            p = cfg_p.strip()
            if os.path.isfile(p) and os.access(p, os.X_OK):
                return os.path.abspath(p)
    except KeyError:
        pass
    found = shutil.which('ffmpeg')
    return found if found else 'ffmpeg'


def load_key(key):
    with lock:
        with open(CONFIG_PATH, 'r', encoding='utf-8') as file:
            data = yaml.load(file)

    keys = key.split('.')
    value = data
    for k in keys:
        if isinstance(value, dict) and k in value:
            value = value[k]
        else:
            raise KeyError(f"Key '{k}' not found in configuration")
    return value

def update_key(key, new_value):
    with lock:
        with open(CONFIG_PATH, 'r', encoding='utf-8') as file:
            data = yaml.load(file)

        keys = key.split('.')
        current = data
        for k in keys[:-1]:
            if isinstance(current, dict) and k in current:
                current = current[k]
            else:
                return False

        if isinstance(current, dict) and keys[-1] in current:
            current[keys[-1]] = new_value
            with open(CONFIG_PATH, 'w', encoding='utf-8') as file:
                yaml.dump(data, file)
            return True
        else:
            raise KeyError(f"Key '{keys[-1]}' not found in configuration")
        
# basic utils
def get_joiner(language):
    if language in load_key('language_split_with_space'):
        return " "
    elif language in load_key('language_split_without_space'):
        return ""
    else:
        raise ValueError(f"Unsupported language code: {language}")

if __name__ == "__main__":
    print(load_key('language_split_with_space'))
