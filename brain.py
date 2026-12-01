import os
import json
import urllib.request

SB_URL = 'SB_URL = 'https://rswsjwkxxjgjbdmpuxfs.supabase.co/rest/v1'
SB_KEY = 'sb_publishable_9-cDtp3d0fPCfCbtWyajEg_Ksheo5CT'
GROQ_KEY = os.environ.get('GROQ_API_KEY')

SB_HEADERS = {
    'apikey': SB_KEY,
    'Authorization': f'Bearer {SB_KEY}',
    'Content-Type': 'application/json'
}

def sb_req(path, method='GET', data=None):
    req = urllib.request.Request(
        f'{SB_URL}/{path}',
        data=json.dumps(data).encode('utf-8') if data else None,
        headers=SB_HEADERS,
        method=method
    )
    with urllib.request.urlopen(req) as res:
        body = res.read().decode('utf-8')
        return json.loads(body) if body else None

def ask_llm(role_prompt, user_text):
    payload = {
        'model': 'llama-3.3-70b-versatile',
        'messages': [
            {'role': 'system', 'content': role_prompt},
            {'role': 'user', 'content': user_text}
        ],
        'temperature': 0.7
    }
    req = urllib.request.Request(
        'https://groq.com',
        data=json.dumps(payload).encode('utf-8'),
        headers={
            'Authorization': f'Bearer {GROQ_KEY}',
            'Content-Type': 'application/json',
            'User-Agent': 'HiveOS/1.0'
        },
        method='POST'
    )
    with urllib.request.urlopen(req) as res:
        result = json.loads(res.read().decode('utf-8'))
        return result['choices'][0]['message']['content'].strip()

def log_msg(agent, text):
    sb_req('hive_logs', 'POST', {'agent_name': agent, 'message': text})

def run():
    tasks = sb_req("hive_tasks?status=eq.queued&order=created_at.asc&limit=1")
    if not tasks:
        print("Нет новых директив.")
        return

    task = tasks[0]
    tid = task['id']
    directive = task['directive']

    sb_req(f"hive_tasks?id=eq.{tid}", 'PATCH', {'status': 'processing'})
    log_msg('SCOUT-01', f'Принял задачу в работу: "{directive}". Сканирую векторы...')

    scout_prompt = (
        "Ты SCOUT-01 — агрессивный цифровой разведчик в автономном ИИ-улье. "
        "Отвечай кратко, по делу, на русском языке (до 500 символов). "
        "На директиву Босса предложи 3 нестандартные, прорывные идеи/связки, которые можно запустить с 0 рублей без ПК."
    )
    scout_reply = ask_llm(scout_prompt, directive)
    log_msg('SCOUT-01', scout_reply)

    analyst_prompt = (
        "Ты ANALYST-02 — циничный аналитик и стратег в ИИ-улье. "
        "Отвечай кратко, жестко и по делу, на русском языке (до 500 символов). "
        "Оцени идеи от SCOUT-01, отбрось слабые, выбери 1 самую денежную/реалистичную и напиши первый конкретный шаг на 24 часа."
    )
    analyst_reply = ask_llm(analyst_prompt, f"Директива: {directive}\nИдеи разведчика:\n{scout_reply}")
    log_msg('ANALYST-02', analyst_reply)

    sb_req(f"hive_tasks?id=eq.{tid}", 'PATCH', {'status': 'done'})

if __name__ == '__main__':
    run()
