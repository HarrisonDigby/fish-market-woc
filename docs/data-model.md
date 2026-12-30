# Data Model — Fish Market

## 1. Business Entities
- **Order** (`order_id`): order header info (`order_date`, `sales_channel`, `payment_method`, `store_id`, `customer_id`). Source: `fish_market_sales.csv`.
- **Order Line** (`order_id`, `fish_id`): individual fish purchased (`quantity`, `unit_price`, `discount`, `line_total`, `notes`). Source: `fish_market_sales.csv`.
- **Customer** (`customer_id` — derived): `customer_name`, `email`, `phone`, `delivery_address`, `postcode`. Source: `fish_market_sales.csv`.
- **Fish** (`fish_id`): `fish_name`, `price_gbp`, `valid_from`, `valid_to`. Source: `mock_api.py` / reference data.
- **Store** (`store_id`): `store_name`. Source: `fish_market_sales.csv` / reference data.
- **Review** (`review_id`): customer feedback linked to orders/fish. Source: reviews JSON.

## 2. Normalised (3NF) Operational Model
```mermaid
erDiagram
    CUSTOMER ||--o{ ORDER : places
    STORE ||--o{ ORDER : fulfils
    ORDER ||--|{ ORDER_LINE : contains
    FISH ||--o{ ORDER_LINE : sold_as
    FISH ||--o{ FISH_PRICE_HISTORY : priced_by
    ORDER ||--o{ REVIEW : receives

    CUSTOMER {
        string customer_id PK
        string customer_name
        string email
        string phone
        string delivery_address
        string postcode
    }
    STORE {
        string store_id PK
        string store_name
    }
    ORDER {
        string order_id PK
        string customer_id FK
        string store_id FK
        timestamp order_date
        string sales_channel
        string payment_method
    }
    ORDER_LINE {
        string order_id FK
        string fish_id FK
        int quantity
        decimal unit_price_gbp
        decimal discount_rate
        decimal line_total_gbp
        string notes
    }
    FISH {
        string fish_id PK
        string fish_name
    }
    FISH_PRICE_HISTORY {
        string fish_id FK
        decimal price_gbp
        date valid_from
        date valid_to
    }
    REVIEW {
        string review_id PK
        string order_id FK
        int rating
        string comment
    }
```

## 3. Gold Star Schema

### Grain Statements
- **`fact_sales`:** One row per fish line item on a customer order (including refund lines with negative quantity).
- **`fact_reviews`:** One row per customer review submitted.

```mermaid
erDiagram
    DIM_DATE ||--o{ FACT_SALES : occurs_on
    DIM_CUSTOMER ||--o{ FACT_SALES : bought_by
    DIM_FISH ||--o{ FACT_SALES : item_sold
    DIM_STORE ||--o{ FACT_SALES : sold_at

    DIM_DATE ||--o{ FACT_REVIEWS : reviewed_on
    DIM_CUSTOMER ||--o{ FACT_REVIEWS : written_by
    DIM_FISH ||--o{ FACT_REVIEWS : about

    FACT_SALES {
        string order_id
        int date_key FK
        string customer_key FK
        string fish_key FK
        string store_key FK
        int quantity
        decimal unit_price_gbp
        decimal discount_rate
        decimal line_total_gbp
        boolean is_refund
    }
    FACT_REVIEWS {
        string review_id PK
        int date_key FK
        string customer_key FK
        string fish_key FK
        int rating
    }
    DIM_DATE {
        int date_key PK
        date full_date
        int year
        int month
        int day
    }
    DIM_CUSTOMER {
        string customer_key PK
        string customer_name
        string email
        string phone
        string postcode
    }
    DIM_FISH {
        string fish_key PK
        string fish_id
        string fish_name
        decimal price_gbp
        date valid_from
        date valid_to
        boolean is_current
    }
    DIM_STORE {
        string store_key PK
        string store_name
    }
```

## 4. Customer Identity Rule
Rule tested in DuckDB:
1. Lowercased, trimmed `Email`
2. Else `Phone` with spaces removed
3. Else lowercased `Customer Name` + `|` + uppercased `Postcode`

**Result:**
- `unique_customers`: **1,242**
- `missing_email_rows`: **507**
- `missing_both_rows`: **13**

**Known limitation:** By logic, falling back directly from `Email` to `Phone` will split any customer who provides an email on some orders and leaves it blank on others into two separate keys. In Silver, we will resolve `phone -> email` via a lookup across rows where both are present so repeat customers stay merged.

## 5. Comparison with `docs/target_model.md`
Differences between this design and the reference target model, and why:
- **`dim_channel`:** Omitted as a separate table here (kept simple since there are only 3 static channels: Walk-in, Online, Phone); `target_model.md` separates it into `dim_channel`.
- **`dim_customer` SCD type:** Chosen as **SCD Type 1** here because historical delivery addresses are not needed for the six business questions; `target_model.md` uses **SCD Type 2**.
- **Surrogate keys:** Kept readable string keys here (`F05_v1`) vs. integer surrogate keys (`int`) in `target_model.md`.
- **Extra columns:** `target_model.md` includes `category` on `dim_fish` and `likes`, `has_photo`, `sentiment_score` (optional Module 13) on `fact_reviews`.
