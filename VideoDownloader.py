import sys
import os
import yt_dlp
import ctypes
from PyQt6 import QtGui, QtCore
from PyQt6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QLineEdit, 
                             QPushButton, QLabel, QComboBox, QTextEdit, QHBoxLayout, QFileDialog, QCheckBox)
from PyQt6.QtCore import QThread, pyqtSignal

# ============================================================
# SİBER GÜVENLİK TEMALI DARK MODE TASARIMI (QSS)
# ============================================================
DARK_STYLE = """
    QWidget {
        background-color: #121212;
        color: #e0e0e0;
        font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
    }
    QLabel {
        color: #00d4ff;
        font-size: 13px;
        margin-bottom: 5px;
    }
    QLineEdit {
        background-color: #1e1e1e;
        border: 2px solid #333;
        border-radius: 8px;
        padding: 8px;
        color: #ffffff;
        selection-background-color: #00d4ff;
    }
    QLineEdit:focus {
        border: 2px solid #00d4ff;
    }
    QComboBox {
        background-color: #1e1e1e;
        border: 2px solid #333;
        border-radius: 8px;
        padding: 5px;
        color: #ffffff;
        min-width: 100px;
    }
    QComboBox:disabled {
        background-color: #1a1a1a;
        border: 2px solid #252525;
        color: #555555; 
    }
    QComboBox::drop-down {
        border: none;
    }
    QTextEdit {
        background-color: #0a0a0a;
        border: 1px solid #222;
        border-radius: 10px;
        color: #00ff41; 
        font-family: 'Consolas', monospace;
        font-size: 11px;
    }
    QPushButton {
        background-color: #00d4ff;
        color: #000000;
        border-radius: 12px;
        font-weight: bold;
        font-size: 14px;
        padding: 12px;
        margin-top: 10px;
    }
    QPushButton:hover {
        background-color: #00b8e6;
    }
    /* İŞTE BURASI: İndirme sırasındaki aktif/kilitli buton tasarımı */
    QPushButton:disabled {
        background-color: #d35400; /* Göze batan işlem turuncusu */
        color: #ffffff;
    }
    QCheckBox {
        color: #00ff41;
        font-size: 13px;
    }
"""

def resource_path(relative_path):
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base_path, relative_path)

class DownloadThread(QThread):
    finished = pyqtSignal(str)
    progress = pyqtSignal(str)

    def __init__(self, url, choice, resolution, download_path, browser_cookie=None):
        super().__init__()
        self.url = url
        self.choice = choice
        self.resolution = resolution
        self.download_path = download_path
        self.browser_cookie = browser_cookie
        self.is_cancelled = False
        self.temp_files = set()

    def run(self):
        ffmpeg_path = resource_path("ffmpeg.exe")
        ydl_opts = {
            'ffmpeg_location': ffmpeg_path,
            'quiet': True, 'no_warnings': True, 'nocolor': True,
            'concurrent_fragment_downloads': 10,
            'outtmpl': os.path.join(self.download_path, '%(title)s (Developer David).%(ext)s'),
            'progress_hooks': [self.hook_wrapper]
        }
        
        if self.browser_cookie:
            ydl_opts['cookiesfrombrowser'] = (self.browser_cookie.lower(), None, None, None)

        if self.choice == 'Video (MP4)':
            res_map = {
                '4K (2160p)': '2160', '2K (1440p)': '1440', '1080p (FHD)': '1080', 
                '720p (HD)': '720', '480p (SD)': '480', '360p': '360', '144p (En Düşük)': '144'
            }
            res_val = res_map.get(self.resolution, '1080')
            # KESİN ÇÖZÜM: YouTube'un en yüksek kaliteli formatını kendi algoritmasıyla bulmasını sağlar.
            # 'res' filtresi hem Shorts hem yatay videolar için kaliteyi korur.
            ydl_opts['format'] = f'bestvideo[res<={res_val}][ext=mp4]+bestaudio[ext=m4a]/bestvideo[res<={res_val}]+bestaudio/bestvideo+bestaudio/best'
            ydl_opts['merge_output_format'] = 'mp4'
        else:
            codec = 'mp3' if 'MP3' in self.choice else 'wav'
            quality = '192' if codec == 'mp3' else '320'
            ydl_opts.update({
                'format': 'bestaudio/best',
                'postprocessors': [{'key': 'FFmpegExtractAudio', 'preferredcodec': codec, 'preferredquality': quality}]
            })

        ydl_opts['noplaylist'] = True # Playlist kazalarını önle
        
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([self.url])
            self.finished.emit("\n[+] İŞLEM BAŞARIYLA TAMAMLANDI. ✅")
        except Exception as e:
            if self.is_cancelled:
                self.cleanup_temp_files()
                self.finished.emit("\n[-] İşlem kullanıcı tarafından durduruldu. 🗑️")
            else:
                error_message = str(e)
                if "Could not copy Chrome cookie database" in error_message or "database is locked" in error_message:
                    self.finished.emit(f"\n[!] TARAYICI HATASI: Seçtiğiniz tarayıcı ({self.browser_cookie}) şu an açık olduğu için çerezler okunamıyor.\n\nLütfen tarayıcıyı tamamen kapatıp tekrar deneyin veya başka bir tarayıcı seçin.")
                else:
                    self.finished.emit(f"\n[!] HATA: {error_message}")

    def cleanup_temp_files(self):
        import time
        import glob
        time.sleep(0.5)
        
        for f in list(self.temp_files):
            for path_to_remove in [f, f + '.part', f + '.ytdl']:
                if path_to_remove and os.path.exists(path_to_remove):
                    try:
                        os.remove(path_to_remove)
                    except:
                        pass
                        
        if os.path.exists(self.download_path):
            search_pattern_part = os.path.join(self.download_path, "*(Developer David)*.part")
            search_pattern_ytdl = os.path.join(self.download_path, "*(Developer David)*.ytdl")
            for p in glob.glob(search_pattern_part) + glob.glob(search_pattern_ytdl):
                try:
                    os.remove(p)
                except:
                    pass

    def hook_wrapper(self, d):
        if 'filename' in d:
            self.temp_files.add(d['filename'])
        if 'tmpfilename' in d:
            self.temp_files.add(d['tmpfilename'])
            
        if self.is_cancelled:
            raise Exception("İndirme kullanıcı tarafından iptal edildi.")

        if d['status'] == 'downloading':
            p = d.get('_percent_str', 'N/A')
            s = d.get('_speed_str', 'N/A')
            self.progress.emit(f"[SYS_LOG] İlerleme: {p} | Hız: {s}")

class DavidProGUI(QWidget):
    def __init__(self):
        super().__init__()
        self.initUI()

    def initUI(self):
        myappid = 'david.downloader.pro.v2.0'
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(myappid)
        
        self.setStyleSheet(DARK_STYLE)
        self.setWindowTitle('Video İndirici v2.0 - Pro Model')
        self.setFixedSize(480, 560)
        
        icon_path = resource_path('logo.ico')
        if os.path.exists(icon_path):
            self.setWindowIcon(QtGui.QIcon(icon_path))

        layout = QVBoxLayout()
        layout.setContentsMargins(25, 25, 25, 25)
        layout.setSpacing(15)

        self.header = QLabel('DEVELOPER DAVİD // SECURE MEDIA DOWNLOADER')
        self.header.setStyleSheet("font-weight: bold; letter-spacing: 1px; color: #00d4ff;")
        layout.addWidget(self.header)

        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText('Hedef medya bağlantısını buraya girin...')
        layout.addWidget(self.url_input)

        # KLASÖR SEÇİMİ
        folder_layout = QHBoxLayout()
        self.folder_input = QLineEdit()
        self.folder_input.setReadOnly(True)
        self.folder_input.setText(os.path.join(os.path.expanduser("~"), "Downloads"))
        folder_layout.addWidget(self.folder_input)
        
        self.folder_btn = QPushButton("📂 Klasör Seç")
        self.folder_btn.setCursor(QtGui.QCursor(QtCore.Qt.CursorShape.PointingHandCursor))
        self.folder_btn.setStyleSheet("""
            QPushButton { background-color: #2b2b2b; color: #00d4ff; padding: 8px; border-radius: 8px; margin-top: 0px; }
            QPushButton:hover { background-color: #3b3b3b; }
        """)
        self.folder_btn.clicked.connect(self.select_folder)
        folder_layout.addWidget(self.folder_btn)
        layout.addLayout(folder_layout)

        h_layout = QHBoxLayout()
        self.format_choice = QComboBox()
        self.format_choice.addItems(['Video (MP4)', 'Ses (MP3)', 'Stüdyo Kalitesi (WAV)'])
        self.format_choice.currentTextChanged.connect(self.check_format)
        h_layout.addWidget(self.format_choice)

        self.res_choice = QComboBox()
        self.res_choice.addItems(['4K (2160p)', '2K (1440p)', '1080p (FHD)', '720p (HD)', '480p (SD)', '360p', '144p (En Düşük)'])
        self.res_choice.setCurrentText('1080p (FHD)')
        h_layout.addWidget(self.res_choice)
        layout.addLayout(h_layout)

        cookie_layout = QHBoxLayout()
        self.cookie_cb = QCheckBox("Bot Korumasını Aş (Çerez Kullan)")
        self.cookie_cb.setToolTip("YouTube'un 'Bot musun?' engelini aşmak için tarayıcınızdaki hesabı kullanır.")
        self.cookie_cb.stateChanged.connect(self.toggle_browser_combo)
        cookie_layout.addWidget(self.cookie_cb)
        
        self.browser_combo = QComboBox()
        self.browser_combo.addItems(['Chrome', 'Edge', 'Brave', 'Firefox', 'Opera'])
        self.browser_combo.setEnabled(False)
        cookie_layout.addWidget(self.browser_combo)
        layout.addLayout(cookie_layout)

        self.log_output = QTextEdit()
        self.log_output.setReadOnly(True)
        self.log_output.setPlaceholderText("İşlem günlükleri bekleniyor...")
        layout.addWidget(self.log_output)

        btn_layout = QHBoxLayout()
        self.btn = QPushButton('İNDİRMEYİ BAŞLAT 🚀')
        self.btn.setCursor(QtGui.QCursor(QtCore.Qt.CursorShape.PointingHandCursor))
        self.btn.clicked.connect(self.start_download_task)
        btn_layout.addWidget(self.btn)

        self.cancel_btn = QPushButton('İPTAL ET ❌')
        self.cancel_btn.setCursor(QtGui.QCursor(QtCore.Qt.CursorShape.PointingHandCursor))
        self.cancel_btn.setStyleSheet("""
            QPushButton { background-color: #e74c3c; color: white; margin-top: 10px; }
            QPushButton:hover { background-color: #c0392b; }
            QPushButton:disabled { background-color: #7f8c8d; color: #bdc3c7; }
        """)
        self.cancel_btn.setEnabled(False)
        self.cancel_btn.clicked.connect(self.cancel_download)
        btn_layout.addWidget(self.cancel_btn)

        layout.addLayout(btn_layout)

        self.setLayout(layout)

    def check_format(self, text):
        if 'Ses' in text or 'WAV' in text:
            self.res_choice.setEnabled(False)
            self.res_choice.setToolTip("Ses formatlarında çözünürlük seçimi yapılamaz.")
        else:
            self.res_choice.setEnabled(True)
            self.res_choice.setToolTip("Video kalitesini buradan seçebilirsiniz.")

    def start_download_task(self):
        url = self.url_input.text().strip()
        if not url: return
        
        self.log_output.clear()
        self.log_output.append("[*] Sunucuya bağlanılıyor...")
        
        # BUTONU KİLİTLE VE RENGİNİ/YAZISINI DEĞİŞTİR
        self.btn.setEnabled(False) 
        self.btn.setText("BAĞLANILIYOR... 📡")
        self.cancel_btn.setEnabled(True)
        
        dl_path = self.folder_input.text().strip()
        if not dl_path or not os.path.isdir(dl_path):
            dl_path = os.path.join(os.path.expanduser("~"), "Downloads")
            
        browser_choice = self.browser_combo.currentText() if self.cookie_cb.isChecked() else None
            
        self.thread = DownloadThread(url, self.format_choice.currentText(), self.res_choice.currentText(), dl_path, browser_choice)
        self.thread.progress.connect(self.update_log)
        self.thread.finished.connect(self.download_finished)
        self.thread.start()

    def update_log(self, text):
        # Gelen mesajı filtreliyoruz (Siber Güvenlikteki Packet Filtering mantığı)
        if "[SYS_LOG] İlerleme:" in text:
            try:
                # Log ekranına YAZMA, sadece cımbızla yüzdeyi çek ve butona bas
                yuzde = text.split('İlerleme:')[1].split('|')[0].strip()
                self.btn.setText(f"İNDİRİLİYOR... {yuzde} ⏳")
            except:
                pass
        else:
            # Eğer mesajda yüzde yoksa (Yani hata veya operasyon tamamlandı yazısıysa) log'a yaz!
            self.log_output.append(text)

    def download_finished(self, message):
        self.log_output.append(message)
        # İŞLEM BİTİNCE BUTONU ESKİ NEON MAVİ HALİNE GETİR
        self.btn.setText('İNDİRMEYİ BAŞLAT 🚀')
        self.btn.setEnabled(True)
        self.cancel_btn.setEnabled(False)

    def select_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "İndirilecek Klasörü Seç", self.folder_input.text())
        if folder:
            self.folder_input.setText(folder)

    def toggle_browser_combo(self):
        self.browser_combo.setEnabled(self.cookie_cb.isChecked())

    def cancel_download(self):
        if hasattr(self, 'thread') and self.thread.isRunning():
            self.thread.is_cancelled = True
            self.log_output.append("[!] İptal ediliyor... Lütfen bekleyin.")
            self.cancel_btn.setEnabled(False)

if __name__ == '__main__':
    app = QApplication(sys.argv)
    ex = DavidProGUI()
    ex.show()
    sys.exit(app.exec())