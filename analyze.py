"""Воспроизводимый мини-проект аналитики кафе; Python 3.10+, без pip."""
import argparse
import csv
import html
import random
import sqlite3
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
HEAD = ('order_id','order_date','channel','status','gross_rub','refund_rub')
CHANNELS = ('зал','навынос','доставка')

def write_csv(path, header, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)

def generate(seed=4391):
    rng = random.Random(seed)
    first, end = date(2026,1,1), date(2026,4,1)
    seq = 0
    for offset in range((end-first).days):
        day = first+timedelta(days=offset)
        demand = 27 + (day.month-1)*5 + (12 if day.weekday()>=5 else 0)
        for _ in range(demand+rng.randint(-6,6)):
            seq += 1
            ch = rng.choices(CHANNELS,[50,30,20])[0]
            gross = rng.randint(8,50)*25+(200 if ch=='доставка' else 0)
            cancel = rng.random() < (.12 if ch=='доставка' else .04)
            refund = 0
            if not cancel and rng.random() < (.13 if ch=='доставка' else .035):
                refund = gross if rng.random() < .24 else max(25,(gross//100)*25)
            yield seq,day.isoformat(),ch,'cancelled' if cancel else 'paid',gross,refund

def aggregate(rows,start,end):
    with sqlite3.connect(':memory:') as db:
        db.execute("""CREATE TABLE orders(order_id INTEGER PRIMARY KEY,
          order_date TEXT NOT NULL, channel TEXT NOT NULL CHECK(channel IN ('зал','навынос','доставка')),
          status TEXT NOT NULL CHECK(status IN ('paid','cancelled')),
          gross_rub INTEGER NOT NULL CHECK(gross_rub>0),
          refund_rub INTEGER NOT NULL CHECK(refund_rub BETWEEN 0 AND gross_rub),
          CHECK(status!='cancelled' OR refund_rub=0))""")
        db.executemany('INSERT INTO orders VALUES (?,?,?,?,?,?)', rows)
        cur = db.execute((HERE/'analysis.sql').read_text(encoding='utf-8'), {'start':start,'end':end})
        return [col[0] for col in cur.description],cur.fetchall()

def chart(months,path):
    width,height=750,385
    bars=[]
    limit=max(months.values(),default=1) or 1
    dx=min(164,615/max(1,len(months)))
    for i,(month,value) in enumerate(sorted(months.items())):
        x=72+i*dx
        h=200*value/limit
        bw=dx*.68
        bars.append(f'<rect x="{x}" y="{290-h}" width="{bw}" height="{h}" rx="7" fill="#14877b"/>')
        bars.append(f'<text x="{x+bw/2}" y="{278-h}" text-anchor="middle" fill="#143a39" font-size="17">{value/1000:.0f}</text>')
        bars.append(f'<text x="{x+bw/2}" y="322" text-anchor="middle" fill="#4a6669" font-size="15">{html.escape(month)}</text>')
    path.write_text(f'''<svg viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="title description" font-family="sans-serif">
    <title id="title">Чистая выручка кафе</title><desc id="description">Учебные синтетические данные, значения над столбцами в тысячах рублей</desc>
    <rect width="100%" height="100%" rx="18" fill="#f3f8f7"/>
    <text x="40" y="46" font-weight="700" font-size="28" fill="#153b3e">Чистая выручка кафе</text>
    <text x="40" y="72" font-size="15" fill="#4a6669">По месяцам, тыс. ₽</text>
    <line x1="40" y1="290" x2="700" y2="290" stroke="#90a5a8"/>
    {''.join(bars)}
    <text x="40" y="355" font-size="13" fill="#4a6669">Синтетические данные · оплаченные минус возвраты</text></svg>''',encoding='utf-8')

def report(rows,out,start,end):
    total=[sum(row[i] for row in rows) for i in range(2,8)]
    orders,cancel,paid,gross,refunds,net=total
    months={}
    channels={}
    for month,ch,n,_,_,_,refund,net_ch,_ in rows:
        months[month]=months.get(month,0)+net_ch
        info=channels.setdefault(ch,[0,0,0])
        info[0]+=n; info[1]+=refund; info[2]+=net_ch
    def money(value): return f'{value:,.0f}'.replace(',',' ')+' ₽'
    report_lines=[
        '# Отчёт по продажам кафе',
        '',
        f'Период: с {start} включительно до {end} невключительно. Данные синтетические.',
        '',
        '| Метрика | Значение |','|---|---:|',
        f'| Все заказы | {orders} |', f'| Отменённые | {cancel} |',f'| Оплаченные, включая полностью возвращённые | {paid} |',
        f'| Валовая выручка | {money(gross)} |', f'| Возвраты | {money(refunds)} |', f'| Чистая выручка | {money(net)} |',
        f'| Чистая выручка на оплаченный заказ | {money(net/paid) if paid else "н/д"} |',
        '',
        '![Выручка по месяцам](net_revenue.svg)',
        '',
        '## Что проверить дальше',
    ]
    if channels:
        strongest=max(channels,key=lambda ch:channels[ch][2])
        most_refund=max(channels,key=lambda ch:channels[ch][1])
        report_lines.extend([
            f'- Больше всего чистой выручки принёс канал «{strongest}»: {money(channels[strongest][2])}.',
            f'- Самая большая сумма возвратов у канала «{most_refund}»: {money(channels[most_refund][1])}. Сумма зависит от масштаба канала; далее сравнить долю возвратов от оплаченной выручки и разобрать причины.',
            '- Различия встроены в имитацию. По ним нельзя делать выводы о работе реального кафе.',
        ])
    else:
        report_lines.append('В периоде не оказалось заказов.')
    (out/'report.md').write_text('\n'.join(report_lines)+'\n', encoding='utf-8')
    chart(months, out/'net_revenue.svg')

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--start',type=date.fromisoformat,default=date(2026,1,1))
    parser.add_argument('--end',type=date.fromisoformat,default=date(2026,4,1),help='Правая граница не включается')
    parser.add_argument('--seed',type=int,default=4391)
    parser.add_argument('--out',type=Path,default=HERE/'results')
    args=parser.parse_args()
    if args.start>=args.end:
        parser.error('--start должен быть раньше --end')
    rows=list(generate(args.seed))
    write_csv(args.out/'orders.csv',HEAD,rows)
    header,result=aggregate(rows,args.start.isoformat(),args.end.isoformat())
    write_csv(args.out/'monthly_by_channel.csv',header,result)
    report(result,args.out,args.start.isoformat(),args.end.isoformat())
    print(f'Заказы: {len(rows)}; строк сводки: {len(result)}; результаты: {args.out}')

if __name__=='__main__':
    main()
