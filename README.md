# Termux Biyometrik ve Devasa Veri Sorgulama Uygulaması

Bu proje, Termux üzerinde çalışacak bir Python CLI uygulaması sunar. Uygulama:

- Termux biyometrik doğrulama ile kullanıcının kimliğini sınar.
- SQLite kullanarak büyük veri kümelerini depolar.
- CSV dosyalarını parçalar halinde içe aktarır.
- SQL sorgularını hızlı bir şekilde çalıştırır.

## Gereksinimler

- Termux
- `pkg install python termux-api`
- Termux `termux-api` eklentisi

## Kurulum

1. Termux üzerinde aşağıyı çalıştırın:

```bash
pkg update && pkg install python termux-api
```

2. Proje dizinine kopyalayın veya bu dizini Termux ortamında kullanın.

3. Python betiğini çalıştırın:

```bash
python biometric_query.py --db data.db init
```

## Kullanım

- `init`: Veritabanını hazırlar
- `import <csv_path>`: CSV dosyasını `records` tablosuna aktarır
- `query <sql>`: SQL sorgusu çalıştırır
- `stats`: Veri kümesi istatistiklerini gösterir

Örnekler:

```bash
python biometric_query.py --db data.db init
python biometric_query.py --db data.db import large_dataset.csv --batch 10000
python biometric_query.py --db data.db query "SELECT * FROM records WHERE tag LIKE ? LIMIT 50" --params "%sensor%"
python biometric_query.py --db data.db stats
```

> Not: Biyometrik doğrulama Termux ortamında `termux-biometrics` veya `termux-fingerprint` komutlarından biriyle sağlanır. Destek yoksa PIN ile yedek doğrulama yapılır.
