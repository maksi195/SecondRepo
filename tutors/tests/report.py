# Формирование единого HTML-протокола reports/report.html
import os, html
from datetime import datetime

OUT = os.path.join(os.path.dirname(os.path.dirname(__file__)), "reports")


def write_report(results, used, operations, session):
    os.makedirs(OUT, exist_ok=True)
    tests_total = session.testscollected
    failed = session.testsfailed
    pos = sum(1 for r in results if r["kind"] == "Положительный")
    neg = len(results) - pos
    match = sum(1 for r in results if r["ok"])
    api_ops = [(m, p) for m, p, _ in operations]
    cards = [("Всего автотестов", tests_total), ("Пройдено", tests_total - failed), ("Не пройдено", failed),
             ("Сравнений", len(results)), ("Положительные", pos), ("Отрицательные", neg),
             ("Совпали", match), ("Не совпали", len(results) - match),
             ("Операций API", f"{len(used)} из {len(api_ops)}")]
    rows = "".join(
        f"<tr><td>{i}</td><td class='{'pos' if r['kind'] == 'Положительный' else 'neg'}'>{r['kind']}</td>"
        f"<td>{html.escape(r['name'])}</td><td>{r['method']}</td><td>{html.escape(r['url'])}</td>"
        f"<td>{html.escape(r['expected'])}</td><td>{html.escape(r['got'])}</td>"
        f"<td class='{'ok' if r['ok'] else 'bad'}'>{'СОВПАЛО' if r['ok'] else 'НЕ СОВПАЛО'}</td></tr>"
        for i, r in enumerate(results, 1))
    missing = [f"{m} {p}" for m, p in api_ops if (m, p) not in used]
    page = f"""<!DOCTYPE html><html lang="ru"><head><meta charset="utf-8"><title>Протокол тестирования API</title>
<style>body{{font-family:Arial,sans-serif;margin:24px;color:#1E2A35;background:#F4F6F8}}h1{{margin:0 0 4px}}
.cards{{display:flex;flex-wrap:wrap;gap:12px;margin:16px 0}}.card{{background:#fff;border:1px solid #D5DCE3;border-radius:8px;padding:10px 16px;min-width:130px}}
.card span{{font-size:12px;color:#6B7785}}.card b{{display:block;font-size:22px}}
table{{border-collapse:collapse;width:100%;background:#fff;font-size:12px}}th{{background:#2C3E50;color:#fff;text-align:left;padding:6px}}
td{{padding:6px;border-bottom:1px solid #E3E8ED}}.pos{{color:#1D6F42}}.neg{{color:#9A5B00}}.ok{{color:#1D6F42;font-weight:bold}}.bad{{color:#C0392B;font-weight:bold}}</style></head>
<body><h1>Платформа репетиторства · Практическая работа №11</h1>
<div style="color:#6B7785">Единый протокол тестирования API · {datetime.now():%d.%m.%Y %H:%M} · Отрицательный сценарий успешен, если получен ожидаемый отказ.</div>
<div class="cards">{''.join(f"<div class='card'><span>{k}</span><b>{v}</b></div>" for k, v in cards)}</div>
<h2>Ожидаемые и фактические результаты</h2>
<table><tr><th>№</th><th>Тип</th><th>Название проверки</th><th>HTTP</th><th>Маршрут</th><th>Ожидалось</th><th>Получено</th><th>Результат</th></tr>{rows}</table>
<p>Не задействованные операции API: {', '.join(missing) if missing else 'нет'}</p></body></html>"""
    with open(os.path.join(OUT, "report.html"), "w", encoding="utf-8") as f:
        f.write(page)
