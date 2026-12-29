# Data quality issues

1. **Mixed date formats:** Some rows use `YYYY-MM-DD HH:MM` (e.g. `2024-01-01 09:08`) while others use `DD/MM/YYYY` without a time (e.g. `01/01/2024`).
2. **Unit Price stored as text / mixed currency:** Some values include a `£` sign (`£8.00`) while others are plain numbers (`9.50`).
3. **Inconsistent casing & labels:** `SARDINES` is uppercase vs. `Salmon`/`Cod`; `Sales Channel` mixes `Walk-in` and `walk in`.
4. **Inconsistent phone formatting & missing values:** Spaces vary (`07700 900733` vs `07700900103`), and some rows are missing phone numbers for repeat customers.
5. **No Customer ID / PII in raw sales:** Customers are only tracked by name, email, and phone.
