# Uruchomienie serwera kodów

Haseł i kluczy nie wpisuj na czacie ani w plikach repozytorium. Wpisujesz je sam, tylko w panelu Cloudflare.

## 1. Tpay (najpierw konto testowe)
1. Załóż konto testowe: https://register.sandbox.tpay.com/
2. W panelu, w części Integracje / API, utwórz klucze Open API. Dostaniesz Client ID i Secret.

## 2. Brevo (e-maile z kodem, do 300 dziennie za darmo)
1. Załóż konto na https://www.brevo.com/ i potwierdź adres nadawcy (osobny adres kontaktowy sklepu, nie prywatny).
2. Utwórz klucz API (SMTP & API > API Keys).

## 3. Cloudflare (sam serwer, za darmo)
1. Załóż konto: https://dash.cloudflare.com/sign-up
2. Storage & Databases > D1: utwórz bazę `sztos`. Tabele serwer założy sam.
3. Workers & Pages > Create > Worker, nazwa `sztos`. Po utworzeniu: Edit code, wklej całą zawartość pliku `serwer/worker.js`, Deploy.
4. Bindings: dodaj D1 database, nazwa zmiennej `DB`, baza `sztos`.
5. Settings > Variables and Secrets:

| Nazwa | Typ | Wartość |
|---|---|---|
| ADMIN | Secret | zawartość pliku `serwer-klucz.txt` (leży obok folderu repozytorium) |
| TPAY_ID | Secret | Client ID z Tpay |
| TPAY_SEKRET | Secret | Secret z Tpay |
| TPAY_TRYB | Text | `test` (później `prod`) |
| BREVO_KLUCZ | Secret | klucz API z Brevo |
| MAIL_OD | Text | adres nadawcy potwierdzony w Brevo |
| SPRZEDAZ | Text | `tak` tylko na czas testu, potem `nie` aż do startu sprzedaży |

6. Podaj adres serwera (`https://sztos.<nazwa>.workers.dev`). Trafi do pola `serwer` w `oferta.json`.

## 4. Przed prawdziwą sprzedażą
- Próbny zakup na koncie testowym Tpay: kod na stronie i w e-mailu, drugi telefon, nieudana płatność, zwrot.
- Pisemna zgoda Tpay na typy sportowe, regulamin sprawdzony przez prawnika, dane sprzedawcy w `oferta.json`.
- Treść dla klientów tylko z serwera, bez kodów klienta w `index.html` (6 cyfr da się odgadnąć programem).
- Klucze produkcyjne, `TPAY_TRYB` = `prod`, `SPRZEDAZ` = `tak`, `wlaczone` = `true`.
