// =============================================================================
// sayfalar/sifre-sifirla-iste.js – Şifre sıfırlama bağlantısı iste
//   POST /api/auth/sifre-sifirla-iste { email }
// Hesap olsun olmasın aynı mesaj gösterilir (hesap varlığı sızdırılmaz).
// Geliştirme ortamında yanıtla gelen sifirlama_tokeni bağlantı olarak sunulur.
// =============================================================================
import { el, icerikDegistir } from '../dom.js';
import { apiPost } from '../api.js';
import { ustMenuyuYerlestir, altBilgiyiYerlestir } from '../layout.js';
import { formHatalariniGoster, formHatalariniTemizle, butonBekle, hataMetni, epostaGecerliMi } from '../ui.js';

const form = document.getElementById('form');
const sonuc = document.getElementById('sonuc');

ustMenuyuYerlestir();
altBilgiyiYerlestir();

form.addEventListener('submit', async (olay) => {
  olay.preventDefault();
  formHatalariniTemizle(form);
  const email = form.elements.email.value.trim();
  if (!epostaGecerliMi(email)) {
    formHatalariniGoster(form, { email: 'Geçerli bir e-posta adresi gir.' });
    return;
  }
  await butonBekle(form.querySelector('[type="submit"]'), async () => {
    try {
      const yanit = await apiPost('/api/auth/sifre-sifirla-iste', { email });
      const token = yanit?.sifirlama_tokeni;
      icerikDegistir(sonuc, [
        el('div', { class: 'uyari-kutusu uyari-kutusu-basari', role: 'status', style: { marginTop: '16px' } }, [
          el('div', { class: 'uyari-kutusu-metin' }, [el('strong', { text: 'Bağlantı gönderildi' }), el('p', { text: 'Bu e-posta ile kayıtlı bir hesap varsa şifre sıfırlama bağlantısı gönderildi. Gelen kutunu ve spam klasörünü kontrol et.' })])
        ]),
        token && el('a', { class: 'baglanti', href: `/sifre-sifirla.html?token=${encodeURIComponent(token)}`, text: 'Geliştirme ortamı: sıfırlama bağlantısını aç' })
      ]);
    } catch (hata) {
      formHatalariniGoster(form, {}, hataMetni(hata));
    }
  });
});
