#!/usr/bin/env python3
import argparse
import csv
import os
import sqlite3
import subprocess
import sys
import time

DB_SCHEMA = '''
CREATE TABLE IF NOT EXISTS records (
    id INTEGER PRIMARY KEY,
    tag TEXT NOT NULL,
    payload TEXT,
    value REAL,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
'''

INDEXES = [
    'CREATE INDEX IF NOT EXISTS idx_records_tag ON records(tag);',
    'CREATE INDEX IF NOT EXISTS idx_records_value ON records(value);'
]


def authenticate():
    """Run Termux biometric authentication if available."""
    commands = [
        ['termux-biometrics', '--prompt', 'Lütfen kimliğinizi doğrulayın'],
        ['termux-biometrics', '--message', 'Lütfen kimliğinizi doğrulayın'],
        ['termux-fingerprint', 'authenticate', '--prompt', 'Lütfen kimliğinizi doğrulayın']
    ]

    for cmd in commands:
        try:
            result = subprocess.run(cmd, capture_output=True, text=True)
        except FileNotFoundError:
            continue

        if result.returncode == 0:
            print('Kimlik doğrulama başarılı.')
            return True

    print('Termux biyometrik modülü bulunamadı veya doğrulama başarısız.')
    return fallback_pin()


def fallback_pin():
    """Fallback authentication using a PIN prompt for Termux terminal."""
    print('Biyometrik destek yoksa PIN ile devam edebilirsiniz.')
    pin = os.environ.get('BQ_PIN')
    if not pin:
        try:
            pin = input('Lütfen bir PIN belirleyin (en az 4 haneli): ').strip()
        except (KeyboardInterrupt, EOFError):
            print('\nİşlem iptal edildi.')
            return False
        if len(pin) < 4:
            print('PIN en az 4 haneli olmalıdır.')
            return False
        os.environ['BQ_PIN'] = pin

    try:
        entered = input('PIN girin: ').strip()
    except (KeyboardInterrupt, EOFError):
        print('\nİşlem iptal edildi.')
        return False

    if entered == pin:
        print('PIN doğrulaması başarılı.')
        return True

    print('PIN yanlış.')
    return False


def open_db(db_path):
    conn = sqlite3.connect(db_path, timeout=30)
    conn.execute('PRAGMA journal_mode = WAL;')
    conn.execute('PRAGMA synchronous = NORMAL;')
    conn.execute('PRAGMA temp_store = MEMORY;')
    return conn


def initialize_database(db_path):
    conn = open_db(db_path)
    with conn:
        conn.executescript(DB_SCHEMA)
        for index_sql in INDEXES:
            conn.execute(index_sql)
    conn.close()
    print(f'Database hazırlandı: {db_path}')


def import_csv(db_path, csv_path, batch_size=5000):
    if not os.path.exists(csv_path):
        raise FileNotFoundError(f'CSV bulunamadı: {csv_path}')

    conn = open_db(db_path)
    with conn:
        conn.execute(DB_SCHEMA)
        for index_sql in INDEXES:
            conn.execute(index_sql)

        cursor = conn.cursor()
        start = time.time()
        total = 0
        with open(csv_path, newline='', encoding='utf-8') as csvfile:
            reader = csv.DictReader(csvfile)
            rows = []
            for row in reader:
                rows.append((row.get('tag') or '', row.get('payload') or '', cast_float(row.get('value')), row.get('created_at') or None))
                if len(rows) >= batch_size:
                    cursor.executemany('INSERT INTO records(tag, payload, value, created_at) VALUES (?, ?, ?, ?)', rows)
                    total += len(rows)
                    rows.clear()
            if rows:
                cursor.executemany('INSERT INTO records(tag, payload, value, created_at) VALUES (?, ?, ?, ?)', rows)
                total += len(rows)
        conn.commit()
        elapsed = time.time() - start
    conn.close()
    print(f'CSV içe aktarıldı: {total} kayıt ({elapsed:.2f} saniye).')


def cast_float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def query_database(db_path, sql, params=None, limit=100):
    conn = open_db(db_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    if params is None:
        params = []

    if sql.strip().lower().startswith('select'):
        cursor.execute(sql, params)
        rows = cursor.fetchmany(limit)
        print_rows(rows)
        if len(rows) == limit:
            print(f'...ilk {limit} sonuç gösterildi. Daha fazla görmek için LIMIT artırın.')
    else:
        cursor.execute(sql, params)
        conn.commit()
        print(f'Komut başarıyla uygulandı. Etkilenen satır: {cursor.rowcount}')

    conn.close()


def print_rows(rows):
    if not rows:
        print('Kayıt bulunamadı.')
        return
    headers = rows[0].keys()
    print(' | '.join(headers))
    print('-' * (len(headers) * 20))
    for row in rows:
        print(' | '.join(str(row[h]) for h in headers))


def stats(db_path):
    conn = open_db(db_path)
    cursor = conn.cursor()
    cursor.execute('SELECT COUNT(*) AS total FROM records')
    total = cursor.fetchone()[0]
    cursor.execute('SELECT MIN(value), MAX(value), AVG(value) FROM records')
    min_val, max_val, avg_val = cursor.fetchone()
    cursor.execute('SELECT tag, COUNT(*) AS count FROM records GROUP BY tag ORDER BY count DESC LIMIT 10')
    top_tags = cursor.fetchall()
    conn.close()
    print(f'Toplam kayıt: {total}')
    print(f'Min value: {min_val} | Max value: {max_val} | Ortalama: {avg_val}')
    print('En sık kullanılan tagler:')
    for tag, count in top_tags:
        print(f'  {tag or "<boş>"}: {count}')


def build_parser():
    parser = argparse.ArgumentParser(description='Termux için biyometrik ve devasa veri sorgulama aracı')
    parser.add_argument('--db', default='data.db', help='SQLite veritabanı dosyası (varsayılan data.db)')

    subparsers = parser.add_subparsers(dest='command', required=True)

    init_parser = subparsers.add_parser('init', help='Veritabanını hazırla')
    init_parser.add_argument('--force', action='store_true', help='Mevcut veritabanını yeniden oluştur')

    import_parser = subparsers.add_parser('import', help='CSV dosyasını veritabanına aktar')
    import_parser.add_argument('csv_path', help='CSV dosya yolu')
    import_parser.add_argument('--batch', type=int, default=5000, help='Toplu aktarım boyutu')

    query_parser = subparsers.add_parser('query', help='SQL sorgusu çalıştır')
    query_parser.add_argument('sql', help='SQL sorgusu (örn. SELECT * FROM records WHERE tag LIKE ? LIMIT 100)')
    query_parser.add_argument('--params', nargs='*', default=[], help='SQL parametreleri')
    query_parser.add_argument('--limit', type=int, default=100, help='Gösterilecek sonuç sayısı')

    stats_parser = subparsers.add_parser('stats', help='Veritabanı istatistiklerini göster')

    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()

    if not authenticate():
        sys.exit(1)

    db_path = os.path.abspath(args.db)
    if args.command == 'init':
        if args.force and os.path.exists(db_path):
            os.remove(db_path)
        initialize_database(db_path)
    elif args.command == 'import':
        if not os.path.exists(db_path):
            initialize_database(db_path)
        import_csv(db_path, args.csv_path, batch_size=args.batch)
    elif args.command == 'query':
        query_database(db_path, args.sql, params=args.params, limit=args.limit)
    elif args.command == 'stats':
        if not os.path.exists(db_path):
            print('Veritabanı bulunamadı. Önce init komutunu çalıştırın.')
            sys.exit(1)
        stats(db_path)


if __name__ == '__main__':
    main()
