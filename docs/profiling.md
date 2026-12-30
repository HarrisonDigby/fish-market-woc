# Data Profiling: `fish_market_sales.csv`

Profiled using DuckDB.

- **Total rows:** 17,005
- **Columns:** 16

## Distinct Data Quality Problems

1. **Mixed date formats (`Order Date`):** Contains `DD/MM/YYYY` (`01/01/2024`), `D Mon YYYY` (`9 Sep 2025`), and `YYYY-MM-DD HH:MM` timestamps.
2. **Inconsistent customer name casing (`Customer Name`):** Mixes Title Case (`Adam Hughes`) and lowercase (`zara wilson`).
3. **Missing contact info (`Email`, `Phone`):** `Email` is null in 2.98% of rows; `Phone` is null in 2.02% of rows.
4. **Inconsistent phone formatting (`Phone`):** Mixes spaced (`07700 900000`) and unspaced (`07700900899`) UK formats.
5. **Postcode casing & expected/missing nulls (`Delivery Address`, `Postcode`):** Postcodes mix uppercase (`E1 1NZ`) and lowercase (`se16 8zf`). Both columns are null in 55.03% of rows (expected walk-in orders).
6. **Inconsistent fish names (`Fish` — 47 distinct values for 10 fish):**
   - Casing: `Cod`, `cod`, `COD`
   - Typos: `Samon`, `Makerel`, `Hadock`
   - Alternate names: `Seabass`, `Tuna fish`, `Sardine`
   - Duplicate labels caused by leading/trailing whitespace (e.g., multiple `Salmon`, `Cod`, `Trout` entries)
7. **Currency symbols mixed into numeric column (`Unit Price`):** Mixes plain decimals (`10.00`) and `£`-prefixed strings (`£9.98`).
8. **Discount stored as text percentage (`Discount`):** Stores discount as text instead of a numeric rate.
9. **Inconsistent sales channels (`Sales Channel` — 11 distinct values for 3 channels):**
    - Walk-in: `Walk-in`, `walk in`, `WALK-IN`, `Store`
    - Online: `Online`, `online`, `Website`, `web`
    - Phone: `Phone`, `phone order`, `Telephone`
