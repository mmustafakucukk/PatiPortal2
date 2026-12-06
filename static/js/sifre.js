// =============================================================================
// sifre.js – Şifre kuralı (backend ile aynı): en az 8 karakter, en az bir harf ve bir rakam.
// Asıl doğrulama backend'dedir; burada yalnızca kullanıcıya erken geri bildirim verilir.
// =============================================================================
export const SIFRE_MIN_UZUNLUK = 8;

export const harfVarMi = (sifre) => /\p{L}/u.test(sifre);
export const rakamVarMi = (sifre) => /\p{N}/u.test(sifre);

/** Kural bozuksa Türkçe hata metnini, şifre uygunsa null döner. */
export function sifreHatasi(sifre) {
  if (sifre.length < SIFRE_MIN_UZUNLUK) return 'Şifre en az 8 karakter olmalı.';
  if (!harfVarMi(sifre) || !rakamVarMi(sifre)) return 'Şifre en az bir harf ve bir rakam içermeli.';
  return null;
}
