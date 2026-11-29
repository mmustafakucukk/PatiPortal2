// =============================================================================
// sikayet.js – Şikayet penceresi (ilan, kullanıcı veya mesaj için)
//   POST /api/reports { hedef_tur, hedef_id, neden, aciklama }
// =============================================================================
import { el, icerikDegistir } from './dom.js';
import { apiPost, ApiHatasi } from './api.js';
import { mevcutKullanici, girisAdresi } from './auth.js';
import { toast, hataMetni, modalAc, butonBekle } from './ui.js';

export const SIKAYET_NEDENLERI = [
  ['satis_ucret', 'Hayvan satışı, ücret veya kapora isteniyor'],
  ['sahte_ilan', 'Sahte veya yanıltıcı ilan'],
  ['kotu_muamele', 'Hayvana kötü muamele'],
  ['taciz', 'Taciz veya hakaret'],
  ['spam', 'Spam veya reklam'],
  ['diger', 'Diğer']
];

/**
 * Şikayet penceresini açar. Giriş yoksa giriş sayfasına yönlendirir.
 *   sikayetEt({ hedefTur: 'ilan', hedefId: 5, baslik: 'Pamuk ilanını bildir' })
 */
export async function sikayetEt({ hedefTur, hedefId, baslik = 'Şikayet et' }) {
  const kullanici = await mevcutKullanici().catch(() => null);
  if (!kullanici) {
    window.location.href = girisAdresi();
    return;
  }
  const secenekler = SIKAYET_NEDENLERI.map(([deger, metin]) => el('label', { class: 'secim-kutusu secim-kutusu-ust' }, [
    el('input', { type: 'radio', name: 'sikayet_neden', value: deger }),
    el('span', { text: metin })
  ]));
  const aciklama = el('textarea', { rows: '3', maxlength: '1000', 'aria-label': 'Açıklama (isteğe bağlı)', placeholder: 'Ne olduğunu kısaca anlat (isteğe bağlı).' });
  const hata = el('p', { class: 'form-hata', role: 'alert', hidden: true });
  const iptal = el('button', { class: 'btn btn-cerceve', type: 'button', text: 'Vazgeç' });
  const gonder = el('button', { class: 'btn btn-tehlike-dolu', type: 'button', text: 'Şikayet et' });
  const modal = modalAc([
    el('fieldset', { class: 'form-alan' }, [el('legend', { class: 'form-etiket', text: 'Neden?' }), ...secenekler]),
    el('div', { class: 'form-alan' }, [aciklama]),
    hata
  ], { baslik, alt: [iptal, gonder] });
  iptal.addEventListener('click', () => modal.kapat());
  gonder.addEventListener('click', async () => {
    const neden = modal.govde.querySelector('input[name="sikayet_neden"]:checked')?.value;
    if (!neden) {
      hata.textContent = 'Bir neden seç.';
      hata.hidden = false;
      return;
    }
    await butonBekle(gonder, async () => {
      try {
        const metin = aciklama.value.trim();
        await apiPost('/api/reports', { hedef_tur: hedefTur, hedef_id: hedefId, neden, ...(metin ? { aciklama: metin } : {}) });
        modal.kapat();
        toast('Şikayetin alındı, moderatörler inceleyecek. Teşekkürler.', 'basari', 6000);
      } catch (e) {
        hata.textContent = e instanceof ApiHatasi && e.durum === 429 ? 'Çok fazla şikayet gönderdin, biraz sonra tekrar dene.' : hataMetni(e);
        hata.hidden = false;
      }
    });
  });
}

/** Küçük "Bildir" bağlantısı düğmesi. */
export function sikayetBaglantisi(metin, secenekler) {
  const d = el('button', { class: 'baglanti baglanti-sade', type: 'button', text: metin });
  d.addEventListener('click', () => sikayetEt(secenekler));
  return d;
}
