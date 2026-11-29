// =============================================================================
// sayfalar/favoriler.js – Favori ilanlar ve kayıtlı aramalar
//   GET /api/favoriler          GET/DELETE /api/kayitli-aramalar
// =============================================================================
import { el, icerikDegistir } from '../dom.js';
import { apiGet, apiDelete, hayvanTurleriniGetir } from '../api.js';
import { girisGerekli } from '../auth.js';
import { ustMenuyuYerlestir, altBilgiyiYerlestir } from '../layout.js';
import { yukleniyorGoster, hataGoster, bosDurumGoster, hataMetni, toast, onayIste, butonBekle, tarihFormatla, sekmeKlavyesiBagla } from '../ui.js';
import { hayvanKarti } from '../kartlar.js';
import { filtredenAdres, filtreOzeti } from '../kayitli-arama.js';

const SEKMELER = ['ilanlar', 'aramalar'];
const yuklendi = new Set();
const liste = (v) => (Array.isArray(v) ? v : (v?.kayitlar || []));
const panel = (ad) => document.getElementById(`panel-${ad}`);

ustMenuyuYerlestir();
altBilgiyiYerlestir();
baslat();

async function baslat() {
  const kullanici = await girisGerekli().catch(() => null);
  if (!kullanici) return;
  document.querySelectorAll('.sekme').forEach((s) => s.addEventListener('click', () => sekmeAc(s.dataset.sekme, true)));
  sekmeKlavyesiBagla(document.querySelector('[role="tablist"]'));
  // Yalnızca geçerli bir sekme adı hash olunca sekme değişir (ör. #icerik sekmeyi sıfırlamaz)
  window.addEventListener('hashchange', () => {
    if (SEKMELER.includes(window.location.hash.replace('#', ''))) sekmeAc(hashSekmesi(), false);
  });
  sekmeAc(hashSekmesi(), false);
}

function hashSekmesi() {
  const ad = window.location.hash.replace('#', '');
  return SEKMELER.includes(ad) ? ad : 'ilanlar';
}

function sekmeAc(ad, hashYaz) {
  document.querySelectorAll('.sekme').forEach((s) => {
    const aktif = s.dataset.sekme === ad;
    s.setAttribute('aria-selected', String(aktif));
    s.classList.toggle('aktif', aktif);
    panel(s.dataset.sekme).hidden = !aktif;
  });
  if (hashYaz) window.history.replaceState(null, '', `#${ad}`);
  if (!yuklendi.has(ad)) {
    yuklendi.add(ad);
    ({ ilanlar: favoriIlanlar, aramalar: kayitliAramalar })[ad]();
  }
}

function yeniden(ad) {
  yuklendi.delete(ad);
  sekmeAc(ad, false);
}

// -----------------------------------------------------------------------------
async function favoriIlanlar() {
  const kap = panel('ilanlar');
  yukleniyorGoster(kap, 3, 'metin');
  try {
    const ilanlar = liste(await apiGet('/api/favoriler'));
    document.getElementById('ozet').textContent = ilanlar.length ? `${ilanlar.length} favori ilan` : '';
    if (!ilanlar.length) {
      bosDurumGoster(kap, { baslik: 'Henüz favorin yok', aciklama: 'İlanlardaki kalp simgesiyle beğendiklerini buraya kaydedebilirsin.', ikon: 'kalp' }, { metin: 'Hayvanlara göz at', href: '/hayvanlar.html' });
      return;
    }
    icerikDegistir(kap, el('div', { class: 'izgara' }, ilanlar.map((h) => hayvanKarti(h, { favori: true }))));
  } catch (hata) {
    hataGoster(kap, hataMetni(hata), () => yeniden('ilanlar'));
  }
}

async function kayitliAramalar() {
  const kap = panel('aramalar');
  yukleniyorGoster(kap, 3, 'metin');
  try {
    const [aramalar, turler] = await Promise.all([
      apiGet('/api/kayitli-aramalar').then(liste),
      hayvanTurleriniGetir().catch(() => [])
    ]);
    const turAdlari = Object.fromEntries(turler.map((t) => [t.id, t.ad]));
    if (!aramalar.length) {
      bosDurumGoster(kap, { baslik: 'Kayıtlı aramanın yok', aciklama: 'İlan listesinde filtre seçip "Aramayı kaydet" dersen uyan yeni ilanlar için bildirim alabilirsin.', ikon: 'ara' }, { metin: 'İlanlarda ara', href: '/hayvanlar.html' });
      return;
    }
    icerikDegistir(kap, el('div', { class: 'yigin', style: { gap: '12px' } }, aramalar.map((a) => {
      const sil = el('button', { class: 'btn btn-tehlike', type: 'button' }, ['Sil', el('span', { class: 'gizli-erisim', text: `: ${a.ad || 'arama'}` })]);
      sil.addEventListener('click', async () => {
        if (!(await onayIste('Bu kayıtlı arama silinecek.', { baslik: 'Arama silinsin mi?', onayMetni: 'Sil', tehlike: true }))) return;
        await butonBekle(sil, async () => {
          try {
            await apiDelete(`/api/kayitli-aramalar/${a.id}`);
            toast('Kayıtlı arama silindi.', 'basari');
            yeniden('aramalar');
          } catch (hata) {
            toast(hataMetni(hata), 'hata');
          }
        });
      });
      return el('article', { class: 'kart' }, [
        el('h3', { style: { margin: '0 0 4px' }, text: a.ad || filtreOzeti(a.filtre, turAdlari) }),
        a.ad && el('p', { class: 'metin-ikincil', style: { margin: '0 0 4px' }, text: filtreOzeti(a.filtre, turAdlari) }),
        el('p', { class: 'metin-ikincil metin-kucuk', text: `${a.bildirim_istiyor ? 'Yeni ilanlarda bildirim açık' : 'Bildirim kapalı'} · ${tarihFormatla(a.olusturma_tarihi)}` }),
        el('div', { class: 'satir', style: { gap: '12px', marginTop: '8px' } }, [
          el('a', { class: 'btn btn-ana', href: filtredenAdres(a.filtre), text: 'Sonuçları gör' }),
          sil
        ])
      ]);
    })));
  } catch (hata) {
    hataGoster(kap, hataMetni(hata), () => yeniden('aramalar'));
  }
}
