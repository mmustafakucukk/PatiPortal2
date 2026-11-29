// =============================================================================
// favori.js – Favori (kalp) düğmesi
//   GET /api/favoriler → favori ilanlar     POST/DELETE /api/animals/<id>/favori
// Favori kimlikleri sayfa boyunca bir kez okunup önbellekte tutulur.
// Giriş yapılmamışsa tıklayınca giriş sayfasına gidilir.
// =============================================================================
import { el, ikon } from './dom.js';
import { apiGet, apiPost, apiDelete } from './api.js';
import { mevcutKullanici, girisAdresi } from './auth.js';
import { toast, hataMetni } from './ui.js';

let kimliklerSozu = null;

/** Favori ilan kimliklerinin kümesi (giriş yoksa boş küme). */
export function favoriKimlikleri() {
  if (!kimliklerSozu) {
    kimliklerSozu = mevcutKullanici()
      .then((k) => (k ? apiGet('/api/favoriler', {}, { girisYonlendirmesi: false }) : []))
      .then((liste) => new Set((Array.isArray(liste) ? liste : (liste?.kayitlar || [])).map((h) => h.id)))
      .catch(() => new Set());
  }
  return kimliklerSozu;
}

/**
 * Kalp düğmesi. { satir: true } ile metinli, kart üstüne oturmayan biçim olur.
 *   favoriDugmesi(hayvan.id, { ad: hayvan.ad })
 */
export function favoriDugmesi(hayvanId, { ad = '', satir = false } = {}) {
  const dugme = el('button', {
    class: ['favori-dugme', satir && 'favori-dugme-satir'], type: 'button',
    'aria-pressed': 'false', 'aria-label': `${ad ? `${ad} ilanını ` : ''}favorilere ekle`
  }, [ikon('kalp'), satir && el('span', { text: 'Favori' })]);

  const guncelle = (favori) => {
    dugme.setAttribute('aria-pressed', String(favori));
    dugme.setAttribute('aria-label', `${ad ? `${ad} ilanını ` : ''}${favori ? 'favorilerden çıkar' : 'favorilere ekle'}`);
  };
  favoriKimlikleri().then((k) => guncelle(k.has(hayvanId)));

  dugme.addEventListener('click', async (olay) => {
    olay.preventDefault();
    olay.stopPropagation();
    const kullanici = await mevcutKullanici().catch(() => null);
    if (!kullanici) {
      window.location.href = girisAdresi();
      return;
    }
    const kimlikler = await favoriKimlikleri();
    const simdiFavori = kimlikler.has(hayvanId);
    dugme.disabled = true;
    try {
      if (simdiFavori) {
        await apiDelete(`/api/animals/${hayvanId}/favori`);
        kimlikler.delete(hayvanId);
      } else {
        await apiPost(`/api/animals/${hayvanId}/favori`);
        kimlikler.add(hayvanId);
        toast('Favorilere eklendi.', 'basari', 2500);
      }
      guncelle(!simdiFavori);
    } catch (hata) {
      toast(hataMetni(hata), 'hata');
    } finally {
      dugme.disabled = false;
    }
  });
  return dugme;
}
