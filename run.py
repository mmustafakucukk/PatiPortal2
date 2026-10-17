import os

from app import create_app

app = create_app()

if __name__ == "__main__":
    # Geliştirme sunucusu varsayılan olarak yalnızca bu bilgisayardan erişilir; hata ayıklayıcı
    # ağa açılmasın. Canlıda bu dosya değil, bir WSGI sunucusu kullanılır:
    #   waitress-serve --port=8000 run:app      (Windows)
    #   gunicorn -w 1 --threads 8 -b 0.0.0.0:8000 run:app   (Linux)
    # Not: "yazıyor…" göstergesi ve hız sınırı işlem belleğinde tutulur; tek işlem + çok iş
    # parçacığı (-w 1 --threads N) kullanın. Çok işlem gerekirse bunları Redis'e taşıyın.
    app.run(host=os.getenv("HOST", "127.0.0.1"), port=int(os.getenv("PORT", "5000")))
