// =============================================================================
// sayfalar/sifre-sifirla.js – Token ile yeni şifre belirleme: ?token=…
//   POST /api/auth/sifre-sifirla { token, yeni_sifre }
// =============================================================================
import { el, ikon, icerikDegistir } from '../dom.js';
import { sifreHatasi } from '../sifre.js';
import { apiPost, ApiHatasi } from '../api.js';
import { ustMenuyuYerlestir, altBilgiyiYerlestir } from '../layout.js';
import { formHatalariniGoster, formHatalariniTemizle, butonBekle, hataMetni, sifreGosterBagla, toast } from '../ui.js';

const kap = document.getElementById('kap');
const form = document.getElementById('form');
const token = (new URLSearchParams(window.location.search).get('token') || '').slice(0, 200);

ustMenuyuYerlestir();
altBilgiyiYerlestir();
sifreGosterBagla(document.getElementById('sifre-goster'), form.elements.yeni_sifre);

if (!token) {
  icerikDegistir(kap, [
    el('h1', { text: 'Bağlantı geçersiz' }),
    el('p', { class: 'sayfa-giris', text: 'Şifre sıfırlama bağlantısı eksik. Yeni bir bağlantı isteyebilirsin.' }),
    el('a', { class: 'btn btn-ana btn-blok', href: '/sifre-sifirla-iste.html', text: 'Yeni bağlantı iste' })
  ]);
}

form.addEventListener('submit', async (olay) => {
  olay.preventDefault();
  formHatalariniTemizle(form);
  const yeni = form.elements.yeni_sifre.value;
  const hatalar = {};
  const sifreHata = sifreHatasi(yeni);
  if (sifreHata) hatalar.yeni_sifre = sifreHata;
  if (yeni !== form.elements.tekrar.value) hatalar.tekrar = 'Şifreler aynı değil.';
  if (Object.keys(hatalar).length) {
    formHatalariniGoster(form, hatalar);
    return;
  }
  await butonBekle(form.querySelector('[type="submit"]'), async () => {
    try {
      await apiPost('/api/auth/sifre-sifirla', { token, yeni_sifre: yeni });
      toast('Şifren değiştirildi. Şimdi giriş yapabilirsin.', 'basari', 6000);
      icerikDegistir(kap, [
        el('div', { class: 'uyari-kutusu uyari-kutusu-basari' }, [ikon('onay'), el('div', { class: 'uyari-kutusu-metin' }, [el('strong', { text: 'Şifren değiştirildi' })])]),
        el('a', { class: 'btn btn-ana btn-blok', style: { marginTop: '16px' }, href: '/giris.html', text: 'Giriş yap' })
      ]);
    } catch (hata) {
      if (hata instanceof ApiHatasi && hata.durum === 400 && Object.keys(hata.alanlar).length) formHatalariniGoster(form, hata.alanlar, '');
      else formHatalariniGoster(form, {}, hata instanceof ApiHatasi && hata.durum === 400 ? `${hata.message} Bağlantının süresi dolmuş olabilir; yeni bir bağlantı iste.` : hataMetni(hata));
    }
  });
});
