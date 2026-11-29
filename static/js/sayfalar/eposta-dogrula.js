// =============================================================================
// sayfalar/eposta-dogrula.js – E-posta doğrulama
//   ?token=…  → POST /api/auth/eposta-dogrula { token }
//   token yok → durum ekranı + POST /api/auth/eposta-dogrula-gonder (yeni bağlantı)
// Geliştirme/test ortamında backend yanıtta dogrulama_tokeni döner; canlıda token
// yalnızca e-postayla gider.
// =============================================================================
import { el, ikon, icerikDegistir } from '../dom.js';
import { apiPost, ApiHatasi } from '../api.js';
import { mevcutKullanici, girisAdresi, girisSonrasiAdres, oturumOnbelleginiTemizle } from '../auth.js';
import { ustMenuyuYerlestir, altBilgiyiYerlestir } from '../layout.js';
import { hataMetni, toast, butonBekle } from '../ui.js';

const kap = document.getElementById('dogrulama-kap');
const parametreler = new URLSearchParams(window.location.search);
const token = (parametreler.get('token') || '').slice(0, 200);
const donus = parametreler.get('donus');

ustMenuyuYerlestir();
altBilgiyiYerlestir();
baslat();

async function baslat() {
  if (token) {
    await tokenIleDogrula();
    return;
  }
  let kullanici = null;
  try {
    kullanici = await mevcutKullanici();
  } catch {
    // ağ hatasında aşağıdaki giriş ekranı gösterilir
  }
  if (!kullanici) {
    icerikDegistir(kap, [
      el('h2', { text: 'E-postanı doğrula' }),
      el('p', { class: 'sayfa-giris', text: 'Devam etmek için önce giriş yapmalısın.' }),
      el('a', { class: 'btn btn-ana btn-blok', href: girisAdresi('/eposta-dogrula.html'), text: 'Giriş yap' })
    ]);
    return;
  }
  if (kullanici.eposta_dogrulandi) {
    icerikDegistir(kap, [
      el('div', { class: 'uyari-kutusu uyari-kutusu-basari' }, [
        ikon('onay'),
        el('div', { class: 'uyari-kutusu-metin' }, [el('strong', { text: 'E-postan zaten doğrulanmış' }), el('p', { text: 'İlan açabilir, başvuru yapabilir ve mesajlaşabilirsin.' })])
      ]),
      el('a', { class: 'btn btn-ana btn-blok', style: { marginTop: '16px' }, href: girisSonrasiAdres(kullanici, donus), text: 'Devam et' })
    ]);
    return;
  }
  bekleniyorEkrani(kullanici);
}

async function tokenIleDogrula() {
  icerikDegistir(kap, el('p', { role: 'status', text: 'E-postan doğrulanıyor…' }));
  try {
    await apiPost('/api/auth/eposta-dogrula', { token }, { girisYonlendirmesi: false });
  } catch (hata) {
    icerikDegistir(kap, [
      el('div', { class: 'uyari-kutusu uyari-kutusu-acil', role: 'alert' }, [
        ikon('uyari'),
        el('div', { class: 'uyari-kutusu-metin' }, [
          el('strong', { text: 'E-posta doğrulanamadı' }),
          el('p', { text: hata instanceof ApiHatasi && hata.durum !== 0 ? 'Bağlantı geçersiz ya da süresi dolmuş olabilir. Yeni bir bağlantı isteyebilirsin.' : hataMetni(hata) })
        ])
      ]),
      el('a', { class: 'btn btn-ana btn-blok', style: { marginTop: '16px' }, href: '/eposta-dogrula.html', text: 'Yeni bağlantı iste' })
    ]);
    return;
  }
  oturumOnbelleginiTemizle();
  toast('E-postan doğrulandı.', 'basari');
  let kullanici = null;
  try {
    kullanici = await mevcutKullanici({ yenile: true });
  } catch {
    // oturum yoksa anasayfaya gidilir
  }
  icerikDegistir(kap, [
    el('div', { class: 'uyari-kutusu uyari-kutusu-basari' }, [
      ikon('onay'),
      el('div', { class: 'uyari-kutusu-metin' }, [el('strong', { text: 'E-postan doğrulandı' }), el('p', { text: 'Artık ilan açabilir, başvuru yapabilir ve mesajlaşabilirsin.' })])
    ]),
    el('a', { class: 'btn btn-ana btn-blok', style: { marginTop: '16px' }, href: kullanici ? girisSonrasiAdres(kullanici, donus) : '/giris.html', text: 'Devam et' })
  ]);
}

function bekleniyorEkrani(kullanici) {
  const sonuc = el('div', { 'aria-live': 'polite' });
  const gonder = el('button', { class: 'btn btn-ana btn-blok', type: 'button', text: 'Doğrulama bağlantısı gönder' });
  gonder.addEventListener('click', () => butonBekle(gonder, async () => {
    try {
      const yanit = await apiPost('/api/auth/eposta-dogrula-gonder');
      const devToken = yanit?.dogrulama_tokeni;
      icerikDegistir(sonuc, [
        el('p', { class: 'form-yardim', text: 'Doğrulama bağlantısı e-posta adresine gönderildi. Gelen kutunu ve spam klasörünü kontrol et.' }),
        // Yalnızca geliştirme ortamında dolu gelir
        devToken && el('a', { class: 'baglanti', href: `/eposta-dogrula.html?token=${encodeURIComponent(devToken)}${donus ? `&donus=${encodeURIComponent(donus)}` : ''}`, text: 'Geliştirme ortamı: bağlantıyı aç' })
      ]);
    } catch (hata) {
      icerikDegistir(sonuc, el('p', { class: 'form-hata', role: 'alert', text: hataMetni(hata) }));
    }
  }));
  icerikDegistir(kap, [
    el('h2', { text: 'E-postanı doğrula' }),
    el('p', { class: 'sayfa-giris', text: `${kullanici.email} adresine bir doğrulama bağlantısı göndereceğiz. İlan açmak, başvuru yapmak ve mesajlaşmak için doğrulama gerekir.` }),
    gonder,
    sonuc
  ]);
}
