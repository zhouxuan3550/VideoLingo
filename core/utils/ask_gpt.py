import os
import json
import hashlib
from threading import Lock
import json_repair
from openai import OpenAI
from core.utils.config_utils import load_key
from rich import print as rprint
from core.utils.decorator import except_handler

# ------------
# cache gpt response
# ------------

LOCK = Lock()
GPT_LOG_FOLDER = 'output/gpt_log'
CACHE_MISS = object()
_CACHE_BY_LOG = {}


def _cache_key(prompt, resp_type):
    raw = json.dumps(
        {"prompt": prompt, "resp_type": resp_type},
        ensure_ascii=False,
        sort_keys=True,
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _jsonl_path(log_title):
    return os.path.join(GPT_LOG_FOLDER, f"{log_title}.jsonl")


def _legacy_json_path(log_title):
    return os.path.join(GPT_LOG_FOLDER, f"{log_title}.json")


def _log_file_state(log_title):
    paths = (_legacy_json_path(log_title), _jsonl_path(log_title))
    state = []
    for path in paths:
        if os.path.exists(path):
            stat = os.stat(path)
            state.append((path, stat.st_mtime_ns, stat.st_size))
    return tuple(state)


def _load_log_cache_unlocked(log_title):
    state = _log_file_state(log_title)
    cached = _CACHE_BY_LOG.get(log_title)
    if cached and cached["state"] == state:
        return cached["items"]

    cache = {}

    legacy_file = _legacy_json_path(log_title)
    if os.path.exists(legacy_file):
        with open(legacy_file, 'r', encoding='utf-8') as f:
            for item in json.load(f):
                cache[_cache_key(item["prompt"], item["resp_type"])] = item["resp"]

    jsonl_file = _jsonl_path(log_title)
    if os.path.exists(jsonl_file):
        with open(jsonl_file, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                item = json.loads(line)
                key = item.get("cache_key") or _cache_key(
                    item["prompt"],
                    item["resp_type"],
                )
                cache[key] = item["resp"]

    _CACHE_BY_LOG[log_title] = {"state": state, "items": cache}
    return cache


def _save_cache(
    model,
    prompt,
    resp_content,
    resp_type,
    resp,
    message=None,
    log_title="default",
):
    with LOCK:
        file = _jsonl_path(log_title)
        os.makedirs(os.path.dirname(file), exist_ok=True)
        cache_key = _cache_key(prompt, resp_type)
        item = {
            "cache_key": cache_key,
            "model": model,
            "prompt": prompt,
            "resp_content": resp_content,
            "resp_type": resp_type,
            "resp": resp,
            "message": message,
        }
        with open(file, 'a', encoding='utf-8') as f:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")
        cache = _load_log_cache_unlocked(log_title)
        cache[cache_key] = resp
        _CACHE_BY_LOG[log_title]["state"] = _log_file_state(log_title)

def _load_cache(prompt, resp_type, log_title):
    with LOCK:
        cache = _load_log_cache_unlocked(log_title)
        return cache.get(_cache_key(prompt, resp_type), CACHE_MISS)


# ------------
# ask gpt once
# ------------

@except_handler("GPT request failed", retry=5)
def ask_gpt(prompt, resp_type=None, valid_def=None, log_title="default"):
    if not load_key("api.key"):
        raise ValueError("API key is not set")
    # check cache
    cached = _load_cache(prompt, resp_type, log_title)
    if cached is not CACHE_MISS:
        rprint("use cache response")
        return cached

    model = load_key("api.model")
    base_url = load_key("api.base_url")
    if 'ark' in base_url:
        base_url = "https://ark.cn-beijing.volces.com/api/v3" # huoshan base url
    elif 'v1' not in base_url:
        base_url = base_url.strip('/') + '/v1'
    client = OpenAI(api_key=load_key("api.key"), base_url=base_url)
    response_format = (
        {"type": "json_object"}
        if resp_type == "json" and load_key("api.llm_support_json")
        else None
    )

    messages = [{"role": "user", "content": prompt}]

    params = dict(
        model=model,
        messages=messages,
        response_format=response_format,
        timeout=300
    )
    resp_raw = client.chat.completions.create(**params)

    # process and return full result
    resp_content = resp_raw.choices[0].message.content
    if resp_type == "json":
        resp = json_repair.loads(resp_content)
    else:
        resp = resp_content
    
    # check if the response format is valid
    if valid_def:
        valid_resp = valid_def(resp)
        if valid_resp['status'] != 'success':
            _save_cache(
                model,
                prompt,
                resp_content,
                resp_type,
                resp,
                log_title="error",
                message=valid_resp['message'],
            )
            raise ValueError(f"❎ API response error: {valid_resp['message']}")

    _save_cache(model, prompt, resp_content, resp_type, resp, log_title=log_title)
    return resp


if __name__ == '__main__':
    from rich import print as rprint
    
    result = ask_gpt("""test respond ```json\n{\"code\": 200, \"message\": \"success\"}\n```""", resp_type="json")
    rprint(f"Test json output result: {result}")
