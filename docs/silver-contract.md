# Silver Data Contract — `silver_sales`

| Column | Type | Nullable | Allowed Values / Rule |
| :--- | :--- | :--- | :--- |
| `order_id` | STRING | No | Pattern `FM-XXXXXX`, trimmed |
| `order_timestamp` | TIMESTAMP | No | Parse `YYYY-MM-DD HH:MM`, `DD/MM/YYYY`, `D Mon YYYY` to ISO |
| `customer_key` | STRING | No | Derived from normalised email/phone fallback (with phone-to-email lookup) |
| `customer_name` | STRING | No | Trimmed, Title Case |
| `email` | STRING | Yes | Trimmed, lowercase |
| `phone` | STRING | Yes | Digits only / spaces removed |
| `delivery_address` | STRING | Yes | Trimmed |
| `postcode` | STRING | Yes | Trimmed, uppercase |
| `fish_name` | STRING | No | Mapped to 10 canonical names (fix typos, casing, trim whitespace) |
| `quantity` | INT | No | Non-zero integer (`< 0` allowed only for refunds) |
| `unit_price_gbp` | DECIMAL(10,2) | No | Strip `£`, cast to decimal, `>= 0` |
| `discount_rate` | DECIMAL(5,4) | Yes | Parse `10%` to `0.1000`; `NULL` if no discount |
| `line_total_gbp` | DECIMAL(10,2) | No | Decimal (negative allowed for refunds) |
| `sales_channel` | STRING | No | Canonical values only: `Walk-in`, `Online`, `Phone` |
| `store_name` | STRING | No | `Archway Shop`, `City Stall`, `Riverside Shop` |
| `payment_method` | STRING | No | `Card`, `Cash`, `Invoice` |
| `is_refund` | BOOLEAN | No | `true` when `quantity < 0` or `notes = 'Refund'` |
| `notes` | STRING | Yes | Trimmed |
