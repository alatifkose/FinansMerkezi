# Kişisel Finans Merkezi - EXE Derleme Kılavuzu

## Kurulum

```bash
pip install -r requirements.txt
```

## EXE oluşturma

```bash
build_exe.bat
```

Build tamamlandığında uygulama şu konumda oluşur:

```
dist/KisiselFinansMerkezi/KisiselFinansMerkezi.exe
```

## Hata ayıklamalı EXE

Konsol penceresi açık kalır; hata mesajları doğrudan görülebilir:

```bash
build_exe_console.bat
```

## Veritabanı konumu

EXE veya normal Python çalıştırmasında veritabanı uygulama klasöründe değil, kullanıcı AppData dizininde tutulur:

```
C:\Users\<kullanıcı>\AppData\Local\KisiselFinansMerkezi\finance.db
```

İlk açılışta klasör ve veritabanı otomatik oluşturulur. EXE yeniden derlendiğinde AppData içindeki `finance.db` silinmez; şema güncellemeleri uygulama açılışında otomatik migration ile uygulanır.

## Normal geliştirme modu

EXE oluşturmadan doğrudan çalıştırmak için:

```bash
python main.py
```
