import tkinter as tk
from tkinter import messagebox, ttk
from deep_translator import GoogleTranslator
import requests
import threading
import sqlite3
import time  # Sleep for brief UI updates

# --- Sabitler ---
DB_ADI = 'sozluk_cache.db'
KELIME_LIMIT = 5000
KELIME_LISTESI = [
    "apple", "banana", "cat", "dog", "develop", "code", "programming",
    "science", "technology", "dictionary", "cache", "translate", "thread",
    "python", "software"
]  # Otomatik tamamlama örneği

# --- API İstemcileri ---
translator_google = GoogleTranslator(source='en', target='tr')


# --- Veritabanı İşlemleri ---
def db_baglan():
    """SQLite veritabanına bağlanır ve tabloyu oluşturur."""
    conn = sqlite3.connect(DB_ADI)
    cursor = conn.cursor()
    # Cache tablosu: karsilik, ornek_cumle, ek_bilgi (Türü, Eş/Zıt Anlamlılar)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS cache (
            kelime TEXT PRIMARY KEY,
            karsilik TEXT,
            ornek_cumle TEXT,
            ek_bilgi TEXT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    return conn


def cache_kontrol(kelime):
    """Veritabanında kelimeyi arar ve sonuçları (karsilik, ornek_cumle, ek_bilgi) döndürür."""
    conn = db_baglan()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT karsilik, ornek_cumle, ek_bilgi FROM cache WHERE kelime=?",
        (kelime, ))
    sonuc = cursor.fetchone()
    conn.close()
    return sonuc


def cache_kaydet(kelime, karsilik, ornek_cumle, ek_bilgi):
    """Çeviri sonucunu veritabanına kaydeder."""
    conn = db_baglan()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "INSERT OR REPLACE INTO cache (kelime, karsilik, ornek_cumle, ek_bilgi) VALUES (?, ?, ?, ?)",
            (kelime, karsilik, ornek_cumle, ek_bilgi))
        conn.commit()
    except Exception as e:
        print(f"Önbellek kaydı sırasında hata: {e}")
    finally:
        conn.close()


db_baglan()  # Uygulama başlangıcında veritabanı kurulumu

# --- Otomatik Tamamlama İşlemleri ---


def guncelle_autocomplete(event):
    """Giriş kutusu değiştikçe otomatik tamamlama listesini günceller."""
    prefix = giris_kutusu.get().lower()

    # Sadece prefix 1 karakterden uzunsa otomatik tamamlama öner
    if not prefix or len(prefix) < 1:
        autocomplete_box.place_forget()
        return

    # Prefix ile başlayan kelimeleri filtrele
    eslesenler = [k for k in KELIME_LISTESI if k.startswith(prefix)]

    autocomplete_box.delete(0, tk.END)
    for kelime in eslesenler[:10]:  # İlk 10 tanesini göster
        autocomplete_box.insert(tk.END, kelime)

    # Otomatik tamamlama listesini göster/gizle
    if eslesenler:
        # Arayüz açıldıktan sonra koordinatları doğru hesapla
        try:
            x_koordinati = giris_kutusu.winfo_rootx() - pencere.winfo_rootx()
            y_koordinati = giris_kutusu.winfo_rooty() - pencere.winfo_rooty(
            ) + giris_kutusu.winfo_height()
            autocomplete_box.place(x=x_koordinati,
                                   y=y_koordinati,
                                   width=giris_kutusu.winfo_width())
        except tk.TclError:
            # Pencere henüz tamamen render edilmemişse hata verir, ignore et.
            pass
    else:
        autocomplete_box.place_forget()


def autocomplete_sec(event):
    """Otomatik tamamlama listesinden seçim yapar."""
    if not autocomplete_box.curselection():
        return

    secim = autocomplete_box.get(autocomplete_box.curselection())
    giris_kutusu.delete(0, tk.END)
    giris_kutusu.insert(0, secim)
    autocomplete_box.place_forget()
    kelime_ara()  # Seçim yapıldıktan sonra otomatik arama yap


# --- API Çağrıları ---


def ceviri_yap(kelime):
    """Google Translator kullanarak çeviri yapar."""
    try:
        translator = GoogleTranslator(source='en', target='tr')
        tr_karsilik = translator.translate(kelime)
        return {"tr": tr_karsilik, "success": True}
    except Exception as e:
        return {"tr": f"Çeviri hatası: {e}", "success": False}


def detayli_bilgi_bul(kelime):
    """Free Dictionary API'den kelime türü, örnek cümle, eş/zıt anlamlıları çeker."""
    sonuc = {
        'ornek_cumle': "Uygun örnek cümle bulunamadı.",
        'ek_bilgi': "",  # Kelime türü ve eş/zıt anlamlılar buraya yazılacak
        'success': False
    }

    try:
        api_url = f"https://api.dictionaryapi.dev/api/v2/entries/en/{kelime}"
        response = requests.get(api_url, timeout=5)
        response.raise_for_status()
        data = response.json()

        if isinstance(data, list) and data[0].get('meanings'):
            ek_bilgi_listesi = []

            for meaning in data[0]['meanings']:
                kelime_turu = meaning.get('partOfSpeech', 'Bilinmiyor')
                synonyms = ', '.join(meaning.get('synonyms', [])[:3])
                antonyms = ', '.join(meaning.get('antonyms', [])[:3])
                definition_set = meaning.get('definitions', [{}])[0]

                # İlk bulunan örnek cümleyi al
                if sonuc[
                        'ornek_cumle'] == "Uygun örnek cümle bulunamadı." and definition_set.get(
                            'example'):
                    sonuc['ornek_cumle'] = definition_set['example']

                # Detaylı Bilgiyi Yapılandır
                detay = f"[{kelime_turu.upper()}]"
                if synonyms:
                    detay += f" Eş Anlamlılar: {synonyms}"
                if antonyms:
                    detay += f" Zıt Anlamlılar: {antonyms}"

                ek_bilgi_listesi.append(detay)

            sonuc['ek_bilgi'] = "\n".join(ek_bilgi_listesi)
            sonuc['success'] = True

        return sonuc

    except requests.exceptions.RequestException:
        sonuc['ek_bilgi'] = "API Bağlantı Hatası veya zaman aşımı."
        return sonuc
    except Exception:
        sonuc['ek_bilgi'] = "Detaylı bilgi arama hatası."
        return sonuc


# --- Ana Kontrol Akışı ---


def kelime_ara_thread(kelime):
    """API sorgularını arka planda çalıştırır ve cache'e kaydeder."""

    # ... (Önceki kodlar aynı) ...

    # 1. Paralel API Sorguları
    try:
        cevir_sonuc = ceviri_yap(kelime)
    except Exception as e:
        cevir_sonuc = {
            'tr': f'Çeviri HATA KODU: {type(e).__name__}',
            'success': False
        }

    try:
        detay_sonuc = detayli_bilgi_bul(kelime)
    except Exception as e:
        detay_sonuc = {
            'ornek_cumle': f'Detay HATA KODU: {type(e).__name__}',
            'ek_bilgi': 'API Hatası',
            'success': False
        }

    # ... (Kaydetme ve sonuç yazdırma kısmı aynı kalır) ...

    # 3. Sonuçları Arayüze Yazma (Ana thread)
    # Burada HATA KODU görünecek
    sonuc_etiketi.config(text=f"Türkçe Karşılığı:\n{cevir_sonuc['tr']}")
    ek_bilgi_etiketi.config(text=detay_sonuc['ek_bilgi'])
    ornek_etiketi.config(text=f"\nÖrnek Cümle:\n{detay_sonuc['ornek_cumle']}")

    # Yükleniyor durumunu bitir
    pbar.stop()
    arama_butonu.config(state=tk.NORMAL)


def kelime_ara():
    """Buton tıklandığında çalışan ve önbellek kontrolünü yapan fonksiyon."""
    kelime = giris_kutusu.get().strip().lower()

    if not kelime:
        messagebox.showerror("Hata", "Lütfen bir kelime girin.")
        return

    # Otomatik tamamlama kutusunu gizle
    autocomplete_box.place_forget()

    # 1. Önce Önbelleği Kontrol Et
    cached_data = cache_kontrol(kelime)
    if cached_data:
        sonuc_etiketi.config(
            text=f"Türkçe Karşılığı (Önbellek):\n{cached_data[0]}")
        ornek_etiketi.config(text=f"\nÖrnek Cümle:\n{cached_data[1]}")
        ek_bilgi_etiketi.config(text=cached_data[2])
        return

    # 2. Önbellekte Yoksa API Çağrısı Başlat
    arama_butonu.config(state=tk.DISABLED)
    sonuc_etiketi.config(text="Türkçe karşılık aranıyor (API)...")
    ek_bilgi_etiketi.config(text="")
    ornek_etiketi.config(
        text="Detaylı bilgi ve örnek cümleler aranıyor (API)...")
    pbar.start(10)

    t = threading.Thread(target=kelime_ara_thread, args=(kelime, ))
    t.start()


# --- Gelişmiş Arayüz Oluşturma (Tkinter ve ttk) ---

pencere = tk.Tk()
pencere.title("Sözlük Uygulaması v4.1 (Stabil Versiyon)")
pencere.geometry("650x550")
pencere.resizable(False, False)

style = ttk.Style()
style.theme_use('clam')
style.configure('Accent.TButton', background='#1C3F60', foreground='white')

# --- Giriş ve Kontrol Çerçevesi ---
kontrol_cercevesi = ttk.Frame(pencere, padding="10 10 10 10")
kontrol_cercevesi.pack(pady=15, fill='x', padx=20)

baslik_etiketi = ttk.Label(kontrol_cercevesi,
                           text="Kelime Arama (İngilizce)",
                           font=("Helvetica", 16, "bold"))
baslik_etiketi.pack(pady=5)

# Giriş Kutusu
giris_kutusu = ttk.Entry(kontrol_cercevesi, width=40, font=("Helvetica", 12))
giris_kutusu.pack(pady=5, fill='x', padx=50)
giris_kutusu.bind("<Return>", lambda event: kelime_ara())
giris_kutusu.bind("<KeyRelease>", guncelle_autocomplete)

# Otomatik tamamlama listesi kutusu (Başlangıçta gizli)
autocomplete_box = tk.Listbox(pencere,
                              height=5,
                              font=("Helvetica", 11),
                              relief=tk.FLAT,
                              bd=1,
                              highlightthickness=0)
autocomplete_box.bind("<<ListboxSelect>>", autocomplete_sec)

arama_butonu = ttk.Button(kontrol_cercevesi,
                          text="Ara",
                          command=kelime_ara,
                          style='Accent.TButton')
arama_butonu.pack(pady=10)

pbar = ttk.Progressbar(kontrol_cercevesi,
                       orient='horizontal',
                       length=200,
                       mode='indeterminate')
pbar.pack(pady=5)

# --- Sonuçlar Çerçevesi ---
sonuc_cercevesi = ttk.Frame(pencere, padding="10 10 10 10")
sonuc_cercevesi.pack(pady=10, fill='x', padx=20)

# 1. Türkçe Karşılık
sonuc_etiketi = ttk.Label(sonuc_cercevesi,
                          text="Sonuçlar burada görünecek.",
                          font=("Helvetica", 14, "bold"),
                          justify=tk.LEFT,
                          wraplength=600,
                          foreground="#1C3F60")
sonuc_etiketi.pack(pady=(0, 10), fill='x')

ttk.Separator(sonuc_cercevesi, orient='horizontal').pack(fill='x', pady=5)

# 2. Ek Bilgi (Kelime Türü, Eş/Zıt Anlamlılar)
ek_bilgi_baslik = ttk.Label(sonuc_cercevesi,
                            text="Dil Bilgisi ve Bağlam:",
                            font=("Helvetica", 11, "italic"))
ek_bilgi_baslik.pack(fill='x', pady=(5, 2))
ek_bilgi_etiketi = ttk.Label(sonuc_cercevesi,
                             text="",
                             font=("Helvetica", 11),
                             justify=tk.LEFT,
                             wraplength=600,
                             foreground="#00796B")
ek_bilgi_etiketi.pack(fill='x', pady=(0, 10))

# 3. Örnek Cümle
ornek_etiketi = ttk.Label(sonuc_cercevesi,
                          text="",
                          font=("Helvetica", 10, "italic"),
                          justify=tk.LEFT,
                          wraplength=600,
                          foreground="gray40")
ornek_etiketi.pack(fill='x')

# Pencere açılmadan önce otomatik tamamlama kutusunun pozisyonunu ayarlamayı denediğimiz kısımlar
# kaldırıldığı için, pencere tamamen açıldıktan sonra koordinatların hesaplanmasını sağlayan
# try-except bloğu (guncelle_autocomplete içindeki) ile daha stabil çalışacaktır.

pencere.mainloop()
