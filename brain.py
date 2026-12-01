import os
import json
import urllib.request

SB_URL = 'https://rswsjwkxxjgjbdmpuxfs.supabase.co/rest/v1'
SB_KEY = 'sb_publishable_9-cDtp3dOfPCfCbtWyajEg_Ksheo5CT'

SB_HEADERS = {
    'apikey': SB_KEY,
    'Authorization': 'Bearer ' + SB_KEY,
    'Content-Type': 'application/json',
}

GROQ_URL = 'https://api.groq.com/openai/v1/chat/completions'
GROQ_MODEL = 'llama-3.3-70b-versatile'


def sb_request(method, endpoint, data=None, extra_headers=None):
    url = f"{SB_URL}/{endpoint}"
    headers = dict(SB_HEADERS)
    if extra_headers:
        headers.update(extra_headers)
    body = None
    if data is not None:
        body = json.dumps(data).encode('utf-8')
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    with urllib.request.urlopen(req) as resp:
        raw = resp.read().decode('utf-8')
        if not raw:
            return None
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return raw


def get_oldest_queued_task():
    result = sb_request('GET', 'hive_tasks?status=eq.queued&order=created_at.asc&limit=1')
    if isinstance(result, list) and result:
        return result[0]
    return None


def update_task_status(task_id, status):
    sb_request('PATCH', f'hive_tasks?id=eq.{task_id}', data={'status': status},
               extra_headers={'Prefer': 'return=minimal'})


def write_log(agent_name, message):
    sb_request('POST', 'hive_logs', data={'agent_name': agent_name, 'message': message},
               extra_headers={'Prefer': 'return=minimal'})


def call_groq(system_prompt, user_message):
    api_key = os.environ.get('GROQ_API_KEY')
    if not api_key:
        raise RuntimeError('Переменная окружения GROQ_API_KEY не задана')
    payload = {
        'model': GROQ_MODEL,
        'messages': [
            {'role': 'system', 'content': system_prompt},
            {'role': 'user', 'content': user_message},
        ],
        'temperature': 0.8,
        'max_tokens': 400,
    }
    data = json.dumps(payload).encode('utf-8')
    headers = {
        'Authorization': 'Bearer ' + api_key,
        'Content-Type': 'application/json',
    }
    req = urllib.request.Request(GROQ_URL, data=data, headers=headers, method='POST')
    with urllib.request.urlopen(req) as resp:
        raw = resp.read().decode('utf-8')
        parsed = json.loads(raw)
        return parsed['choices'][0]['message']['content'].strip()


def extract_directive(task):
    for key in ('description', 'directive', 'task', 'title', 'prompt', 'content'):
        value = task.get(key)
        if value:
            return str(value)
    return json.dumps(task, ensure_ascii=False)


def main():
    task = get_oldest_queued_task()
    if not task:
        print('Нет новых директив')
        return

    task_id = task.get('id')
    directive = extract_directive(task)

    update_task_status(task_id, 'processing')
    write_log('SCOUT-01', f'Директива {task_id} принята в работу.')

    scout_prompt = (
        'Ты — агрессивный цифровой разведчик в автономном ИИ-улье. '
        'Отвечаешь кратко на русском языке, до 500 символов. '
        'На директиву Босса предлагаешь 3 нестандартные, прорывные идеи/связки '
        'с бюджетом 0 рублей и без использования ПК. Только суть, без воды.'
    )
    scout_answer = call_groq(scout_prompt, directive)
    write_log('SCOUT-01', scout_answer)

    analyst_prompt = (
        'Ты — циничный аналитик и стратег в ИИ-улье. '
        'Отвечаешь жестко и по делу на русском языке, до 500 символов. '
        'Оцениваешь идеи от SCOUT-01, отбрасываешь слабые, '
        'выбираешь 1 самую денежную и реалистичную и пишешь первый шаг на 24 часа.'
    )
    analyst_user_msg = f"Директива Босса: {directive}\n\nИдеи SCOUT-01:\n{scout_answer}"
    analyst_answer = call_groq(analyst_prompt, analyst_user_msg)
    write_log('ANALYST-02', analyst_answer)

    update_task_status(task_id, 'done')
    print(f'Задача {task_id} обработана и закрыта.')


if __name__ == '__main__':
    main()
    
