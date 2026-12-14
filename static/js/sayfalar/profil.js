// =============================================================================
// sayfalar/profil.js – Herkese açık profil: ?id=<kullanıcı>
//   GET /api/users/<id>/public            GET /api/users/<id>/degerlendirmeler
//   GET /api/animals?sahip_id=<id>        POST/DELETE /api/users/<id>/engelle
// E-posta ve telefon bu sayfada hiçbir zaman gösterilmez.
// =============================================================================
import { el, icerikDegistir, sayiParametresi } from '../dom.js';
import { apiGet, apiPost, apiDelete, sayfaliYanit, ApiHatasi } from '../api.js';
import { mevcutKullanici, yayindakiIlanParametresi } from '../auth.js';
import { ustMenuyuYerlestir, altBilgiyiYerlestir } from '../layout.js';
import { hataGoster, hataMetni, toast, onayIste, ayYil, tarihFormatla, sayfaMetasiniGuncelle } from '../ui.js';
import { FOTOGRAF_YOK_KUCUK, hayvanKarti, ekmekKirintisi, sayfaMesaji, kapakUrl, deneyimSatiri, sahiplendirmeDeneyimiMi } from '../kartlar.js';
import { sikayetBaglantisi } from '../sikayet.js';

const kap = document.getElementById('profil-kap');
const id = sayiParametresi('id');
const liste = (v) => (Array.isArray(v) ? v : (v?.kayitlar || []));

ustMenuyuYerlestir();
altBilgiyiYerlestir();
yukle();

async function yukle() {
  if (!id) {
    bulunamadi();
    return;
  }
  icerikDegistir(kap, el('div', { class: 'iskelet', style: { height: '160px', borderRadius: '18px' }, 'aria-hidden': 'true' }));
  let profil;
  try {
    profil = await apiGet(`/api/users/${id}/public`);
  } catch (hata) {
    if (hata instanceof ApiHatasi && hata.durum === 404) bulunamadi();
    else hataGoster(kap, hataMetni(hata), yukle);
    return;
  }
  sayfaMetasiniGuncelle({ baslik: `${profil.ad} – PatiPortal`, aciklama: profil.hakkinda || `${profil.ad} PatiPortal'da hayvan sahiplendiriyor.` });
  const ben = await mevcutKullanici().catch(() => null);
  ciz(profil, ben);
  ilanlariYukle();
  degerlendirmeleriYukle();
}

function bulunamadi() {
  icerikDegistir(kap, sayfaMesaji({
    baslik: 'Kullanıcı bulunamadı', aciklama: 'Profil kaldırılmış ya da bağlantı hatalı olabilir.',
    eylemler: [el('a', { class: 'btn btn-ana', href: '/hayvanlar.html', text: 'Hayvanlara göz at' })]
  }));
}

function ciz(p, ben) {
  const benimProfilim = !!ben && ben.id === p.id;
  // Değerlendirmesi yoksa puan hiç gösterilmez (0 yıldız yok)
  const puan = p.puan_sayisi > 0 ? `★ ${Number(p.puan_ortalamasi).toFixed(1)} / 5 · ${p.puan_sayisi} değerlendirme` : null;
  const eylemler = [];
  if (benimProfilim) {
    eylemler.push(el('a', { class: 'btn btn-cerceve', href: '/hesabim.html#profil', text: 'Profili düzenle' }));
  } else {
    if (ben) eylemler.push(engelDugmesi(p));
    eylemler.push(sikayetBaglantisi('Kullanıcıyı bildir', { hedefTur: 'kullanici', hedefId: p.id, baslik: `${p.ad} kullanıcısını bildir` }));
  }
  icerikDegistir(kap, [
    ekmekKirintisi([['Anasayfa', '/index.html'], ['Hayvanlar', '/hayvanlar.html'], [p.ad]]),
    el('div', { class: 'profil-ust' }, [
      el('img', { src: p.profil_foto_url || FOTOGRAF_YOK_KUCUK, alt: '' }),
      el('div', {}, [
        el('h1', { text: p.ad }),
        el('p', { class: 'metin-ikincil', style: { margin: '2px 0' }, text: [[p.sehir, p.ilce].filter(Boolean).join(', '), p.katilma_tarihi ? `${ayYil(p.katilma_tarihi)} tarihinden beri üye` : null].filter(Boolean).join(' · ') }),
        el('div', { class: 'rozet-grubu' }, [
          p.eposta_dogrulandi && el('span', { class: 'rozet rozet-basari', text: 'E-postası doğrulanmış' }),
          puan && el('span', { class: 'rozet rozet-notr', text: puan })
        ])
      ])
    ]),
    el('div', { class: 'satir', style: { gap: '16px', flexWrap: 'wrap', marginBottom: '16px' } }, eylemler),
    el('div', { class: 'sayac-izgara sayac-izgara-4', style: { marginBottom: '16px' } }, [
      sayac(p.aktif_ilan_sayisi, 'Aktif ilan'),
      sayac(p.tamamlanan_sahiplendirme_sayisi, 'Tamamlanan sahiplendirme')
    ]),
    p.hakkinda && el('section', { class: 'kart', style: { marginBottom: '16px' } }, [el('h2', { text: 'Hakkında' }), el('p', { style: { whiteSpace: 'pre-wrap' }, text: p.hakkinda })]),
    el('div', { class: 'profil-iki-sutun' }, [
      hayvanlari(p),
      // Değerlendirme yoksa bu bölüm hiç görünmez (yüklenince doldurulur)
      el('section', { class: 'kart', 'aria-labelledby': 'deg-baslik', id: 'profil-degerlendirme-bolumu', hidden: true }, [
        el('h2', { id: 'deg-baslik', text: 'Değerlendirmeler' }),
        el('div', { id: 'profil-degerlendirmeleri' })
      ])
    ]),
    el('section', { 'aria-labelledby': 'ilan-baslik', style: { marginBottom: '24px' } }, [el('h2', { id: 'ilan-baslik', text: 'Aktif ilanları' }), el('div', { class: 'izgara', id: 'profil-ilanlari' })])
  ]);
}

function sayac(deger, etiket) {
  return el('div', { class: 'sayac' }, [el('span', { class: 'sayac-deger', text: String(deger ?? 0) }), el('span', { class: 'sayac-etiket', text: etiket })]);
}

/** Baktığı hayvanlar: PatiPortal'dan sahiplendikleri (fotoğraflı) ve kendi girdiği bakım deneyimleri. */
function hayvanlari(p) {
  const sahiplendikleri = p.sahiplendigi_hayvanlar || [];
  const digerleri = (p.deneyimler || []).filter((d) => !sahiplendirmeDeneyimiMi(d));
  if (!sahiplendikleri.length && !digerleri.length) return null;
  return el('section', { class: 'kart', 'aria-labelledby': 'bakim-baslik' }, [
    el('h2', { id: 'bakim-baslik', text: 'Hayvan bakım deneyimi' }),
    sahiplendikleri.length > 0 && el('ul', { class: 'sahiplenilen-liste' }, sahiplendikleri.map((h) => el('li', {}, [
      el('img', { src: kapakUrl(h) || FOTOGRAF_YOK_KUCUK, alt: '', width: '56', height: '56', loading: 'lazy' }),
      el('div', {}, [
        el('strong', { text: h.ad }),
        el('span', { class: 'metin-ikincil metin-kucuk', text: [[h.tur, h.cins].filter(Boolean).join(' / '), 'PatiPortal\'dan sahiplendi', h.teslim_tarihi ? ayYil(h.teslim_tarihi) : null].filter(Boolean).join(' · ') })
      ])
    ]))),
    digerleri.length > 0 && el('ul', { class: 'liste-yalin deneyim-listesi' }, digerleri.map(deneyimSatiri))
  ]);
}

function engelDugmesi(p) {
  const dugme = el('button', { class: 'btn btn-cerceve', type: 'button', text: 'Engelle' });
  let engelli = false;
  apiGet('/api/users/me/engeller').then((l) => {
    engelli = liste(l).some((x) => x.id === p.id);
    dugme.textContent = engelli ? 'Engeli kaldır' : 'Engelle';
  }).catch(() => {});
  dugme.addEventListener('click', async () => {
    if (!engelli && !(await onayIste(`${p.ad} sana mesaj atamaz ve ilanlarına başvuramaz; sen de ona aynı şekilde yazamazsın.`, { baslik: 'Kullanıcı engellensin mi?', onayMetni: 'Engelle', tehlike: true }))) return;
    dugme.disabled = true;
    try {
      if (engelli) await apiDelete(`/api/users/${p.id}/engelle`);
      else await apiPost(`/api/users/${p.id}/engelle`);
      engelli = !engelli;
      dugme.textContent = engelli ? 'Engeli kaldır' : 'Engelle';
      toast(engelli ? 'Kullanıcı engellendi.' : 'Engel kaldırıldı.', 'basari');
    } catch (hata) {
      toast(hataMetni(hata), 'hata');
    } finally {
      dugme.disabled = false;
    }
  });
  return dugme;
}

async function ilanlariYukle() {
  const k = document.getElementById('profil-ilanlari');
  try {
    const s = sayfaliYanit(await apiGet('/api/animals', { sahip_id: id, limit: 12, ...(await yayindakiIlanParametresi()) }));
    icerikDegistir(k, s.kayitlar.length ? s.kayitlar.map((h) => hayvanKarti(h, { favori: true })) : el('p', { class: 'metin-ikincil', text: 'Şu an yayında ilanı yok.' }));
  } catch (hata) {
    hataGoster(k, hataMetni(hata), ilanlariYukle);
  }
}

async function degerlendirmeleriYukle() {
  const k = document.getElementById('profil-degerlendirmeleri');
  try {
    const l = liste(await apiGet(`/api/users/${id}/degerlendirmeler`));
    const bolum = document.getElementById('profil-degerlendirme-bolumu');
    if (!l.length) {
      if (bolum) bolum.hidden = true;
      return;
    }
    if (bolum) bolum.hidden = false;
    icerikDegistir(k, el('div', { class: 'degerlendirme-listesi' }, l.map((d) => el('article', { class: 'degerlendirme' }, [
      el('strong', { class: 'yildizlar', text: `${'★'.repeat(d.puan)}${'☆'.repeat(5 - d.puan)}` }),
      el('span', { class: 'sr-yalniz gizli-erisim', text: ` ${d.puan} / 5` }),
      d.yorum && el('p', { style: { margin: '4px 0', whiteSpace: 'pre-wrap' }, text: d.yorum }),
      el('small', { class: 'metin-ikincil', text: `${d.degerlendiren?.ad || 'Kullanıcı'} · ${tarihFormatla(d.tarih)}` })
    ]))));
  } catch {
    // Değerlendirmeler isteğe bağlı: hata olursa bölüm gizli kalır
  }
}
