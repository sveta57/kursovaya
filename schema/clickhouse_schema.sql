CREATE DATABASE IF NOT EXISTS retail;

-- Table: dim_campaigns
CREATE TABLE retail.dim_campaigns
(
    `campaign_sk` UInt32,
    `campaign_id` String,
    `campaign_name` String,
    `start_date_sk` UInt32,
    `end_date_sk` UInt32,
    `campaign_budget` UInt32
)
ENGINE = MergeTree
ORDER BY campaign_sk
SETTINGS index_granularity = 8192;

-- Table: dim_customers
CREATE TABLE retail.dim_customers
(
    `customer_sk` UInt32,
    `customer_id` String,
    `first_name` String,
    `last_name` String,
    `email` String,
    `residential_location` String,
    `customer_segment` String
)
ENGINE = MergeTree
ORDER BY customer_sk
SETTINGS index_granularity = 8192;

-- Table: dim_dates
CREATE TABLE retail.dim_dates
(
    `full_date` DateTime,
    `date_sk` UInt32,
    `year` UInt16,
    `month` UInt8,
    `day` UInt8,
    `weekday` String,
    `quarter` UInt8
)
ENGINE = MergeTree
ORDER BY date_sk
SETTINGS index_granularity = 8192;

-- Table: dim_products
CREATE TABLE retail.dim_products
(
    `product_sk` UInt32,
    `product_id` String,
    `product_name` String,
    `category` String,
    `brand` String,
    `origin_location` String
)
ENGINE = MergeTree
ORDER BY product_sk
SETTINGS index_granularity = 8192;

-- Table: dim_salespersons
CREATE TABLE retail.dim_salespersons
(
    `salesperson_sk` UInt32,
    `salesperson_id` String,
    `salesperson_name` String,
    `salesperson_role` String
)
ENGINE = MergeTree
ORDER BY salesperson_sk
SETTINGS index_granularity = 8192;

-- Table: dim_stores
CREATE TABLE retail.dim_stores
(
    `store_sk` UInt32,
    `store_id` String,
    `store_name` String,
    `store_type` String,
    `store_location` String,
    `store_manager_sk` UInt32
)
ENGINE = MergeTree
ORDER BY store_sk
SETTINGS index_granularity = 8192;

-- Table: fact_sales_denormalized
CREATE TABLE retail.fact_sales_denormalized
(
    `sales_sk` UInt32,
    `sales_id` String,
    `customer_sk` UInt32,
    `product_sk` UInt32,
    `store_sk` UInt32,
    `salesperson_sk` UInt32,
    `campaign_sk` UInt32,
    `sales_date` DateTime,
    `total_amount` Float64,
    `customer_segment` String,
    `category` String,
    `store_type` String,
    `store_location` String,
    `campaign_name` String
)
ENGINE = MergeTree
ORDER BY sales_sk
SETTINGS index_granularity = 8192;

-- Table: fact_sales_insert_test
CREATE TABLE retail.fact_sales_insert_test
(
    `sales_sk` UInt32,
    `sales_id` String,
    `customer_sk` UInt32,
    `product_sk` UInt32,
    `store_sk` UInt32,
    `salesperson_sk` UInt32,
    `campaign_sk` UInt32,
    `sales_date` DateTime,
    `total_amount` Float64
)
ENGINE = MergeTree
ORDER BY sales_sk
SETTINGS index_granularity = 8192;

-- Table: fact_sales_normalized
CREATE TABLE retail.fact_sales_normalized
(
    `sales_sk` UInt32,
    `sales_id` String,
    `customer_sk` UInt32,
    `product_sk` UInt32,
    `store_sk` UInt32,
    `salesperson_sk` UInt32,
    `campaign_sk` UInt32,
    `sales_date` DateTime,
    `total_amount` Float64
)
ENGINE = MergeTree
ORDER BY sales_sk
SETTINGS index_granularity = 8192;

