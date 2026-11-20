// =============================================================================
// auth.js – Oturum ve rol kontrolü
// Not: Arayüzde buton gizlemek yetki kontrolü değildir; asıl kontrol backend'de.
// Bu dosya yalnızca kullanıcıya yetkisi olmayan ekranları göstermemek içindir.
// =============================================================================
import { apiGet, apiPost, ApiHatasi } from './api.js';
import { el, ikon, icerikDegistir } from './dom.js';

let kullaniciSozu = null;
let sonKullanici = null;

/**
 * Giriş yapmış kullanıcıyı döner (yoksa null). Sonuç sayfa boyunca önbellekte tutulur.
 *   const k = await mevcutKullanici();
 *   await mevcutKullanici({ yenile: true }) → sunucudan yeniden okur
 */
export function mevcutKullanici({ yenile = false } = {}) {
  if (!kullaniciSozu || yenile) {
    kullaniciSozu = apiGet('/api/auth/oturum')
      .then((kullanici) => {
        sonKullanici = kullanici || null;
        return sonKullanici;
      })
      .catch((hata) => {
        if (hata instanceof ApiHatasi && hata.durum === 401) {
          sonKullanici = null;
          return null;
        }
        kullaniciSozu = null; // ağ hatasında bir sonraki çağrı yeniden denesin
        throw hata;
      });
  }
  return kullaniciSozu;
}

/** Önbellekteki kullanıcıyı eşzamanlı okur (mevcutKullanici en az bir kez beklenmiş olmalı). */
export function onbellektekiKullanici() {
  return sonKullanici;
}

/** Giriş/çıkış sonrası önbelleği temizler. */
export function oturumOnbelleginiTemizle() {
  kullaniciSozu = null;
  sonKullanici = null;
}

export const sistemYoneticisiMi = (kullanici = sonKullanici) => !!kullanici && kullanici.rol === 'admin';
export const moderatorMu = (kullanici = sonKullanici) => !!kullanici && (kullanici.rol === 'moderator' || kullanici.rol === 'admin');
export const epostaDogrulandiMi = (kullanici = sonKullanici) => !!kullanici && kullanici.eposta_dogrulandi === true;

/**
 * Herkese açık ilan listelerinde yalnızca yayındaki ilanları göstermek için ek parametre.
 * Backend moderatör ve yöneticiye tüm durumları döner; onlar için durum=yayinda eklenir.
 */
export async function yayindakiIlanParametresi() {
  const kullanici = await mevcutKullanici().catch(() => null);
  return moderatorMu(kullanici) ? { durum: 'yayinda' } : {};
}

/** Giriş sayfası adresi; giriş sonrası verilen sayfaya (varsayılan: bu sayfa) döner. */
export function girisAdresi(donus = window.location.pathname + window.location.search + window.location.hash) {
  return `/giris.html?donus=${encodeURIComponent(donus)}`;
}

/**
 * Giriş sonrası gidilecek adres. ?donus= yalnızca site içi bir yol ise kabul edilir.
 * Sonra: yönetici → yönetim, diğerleri → anasayfa.
 */
export function girisSonrasiAdres(kullanici, donus = new URLSearchParams(window.location.search).get('donus')) {
  if (donus && /^\/[\w\-./]*(\?[^\s]*)?(#[\w\-]*)?$/.test(donus) && !donus.includes('..') && !donus.startsWith('//')
    && !/\/(giris|kayit)\.html/.test(donus)) {
    return donus;
  }
  if (sistemYoneticisiMi(kullanici)) return '/yonetim/index.html';
  return '/index.html';
}

/** Sayfanın ana içeriğini "yetkiniz yok" mesajıyla değiştirir. */
export function yetkisizGoster(mesaj = 'Bu sayfayı görüntüleme yetkiniz yok.') {
  const kap = document.querySelector('main') || document.body;
  document.title = 'Yetkiniz yok – PatiPortal';
  icerikDegistir(kap, el('div', { class: 'konteyner', style: { paddingBlock: '48px' } }, [
    el('div', { class: 'bos-durum bos-durum-hata', role: 'alert' }, [
      el('span', { class: 'bos-durum-ikon' }, [ikon('uyari')]),
      el('h1', { style: { fontSize: '22px', margin: '0' }, text: 'Bu sayfaya erişiminiz yok' }),
      el('p', { text: mesaj }),
      el('a', { class: 'btn btn-ana', href: '/index.html', text: 'Anasayfaya dön' })
    ])
  ]));
}

/** Giriş yoksa giriş sayfasına yönlendirir ve null döner. */
export async function girisGerekli() {
  const kullanici = await mevcutKullanici();
  if (!kullanici) {
    window.location.href = girisAdresi();
    return null;
  }
  return kullanici;
}

/** Giriş yapmış ve e-postası doğrulanmış olmayı gerektirir (ilan açma, başvuru, mesaj). */
export async function dogrulanmisKullaniciGerekli() {
  const kullanici = await girisGerekli();
  if (!kullanici) return null;
  if (!epostaDogrulandiMi(kullanici)) {
    window.location.href = '/eposta-dogrula.html';
    return null;
  }
  return kullanici;
}

/** Moderatör (veya yönetici) olmayı gerektirir. */
export async function moderatorGerekli() {
  const kullanici = await girisGerekli();
  if (!kullanici) return null;
  if (!moderatorMu(kullanici)) {
    yetkisizGoster('Bu sayfa yalnızca moderatörler ve yöneticiler içindir.');
    return null;
  }
  return kullanici;
}

/** Sistem yöneticisi olmayı gerektirir. */
export async function sistemYoneticisiGerekli() {
  const kullanici = await girisGerekli();
  if (!kullanici) return null;
  if (!sistemYoneticisiMi(kullanici)) {
    yetkisizGoster('Bu sayfa yalnızca sistem yöneticileri içindir.');
    return null;
  }
  return kullanici;
}

/** Oturumu kapatır ve anasayfaya döner. */
export async function cikisYap(yonlendir = '/index.html') {
  try {
    await apiPost('/api/auth/logout');
  } finally {
    oturumOnbelleginiTemizle();
    if (yonlendir) window.location.href = yonlendir;
  }
}
