--
-- PostgreSQL database dump
--

\restrict ndrMZRAJ01cack28zyHKidd771IOPTaT1OM1kilBJbxd8muax1OJAVnaXoH8F6M

-- Dumped from database version 16.15 (Postgres.app)
-- Dumped by pg_dump version 16.15 (Postgres.app)

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: dim_campaigns; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.dim_campaigns (
    campaign_sk integer,
    campaign_id character varying(50),
    campaign_name character varying(200),
    start_date_sk integer,
    end_date_sk integer,
    campaign_budget integer
);


--
-- Name: dim_customers; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.dim_customers (
    customer_sk integer,
    customer_id character varying(50),
    first_name character varying(100),
    last_name character varying(100),
    email character varying(200),
    residential_location character varying(200),
    customer_segment character varying(100)
);


--
-- Name: dim_dates; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.dim_dates (
    full_date date,
    date_sk integer,
    year integer,
    month integer,
    day integer,
    weekday character varying(50),
    quarter integer
);


--
-- Name: dim_products; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.dim_products (
    product_sk integer,
    product_id character varying(50),
    product_name character varying(200),
    category character varying(100),
    brand character varying(100),
    origin_location character varying(200)
);


--
-- Name: dim_salespersons; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.dim_salespersons (
    salesperson_sk integer,
    salesperson_id character varying(50),
    salesperson_name character varying(200),
    salesperson_role character varying(100)
);


--
-- Name: dim_stores; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.dim_stores (
    store_sk integer,
    store_id character varying(50),
    store_name character varying(200),
    store_type character varying(100),
    store_location character varying(200),
    store_manager_sk integer
);


--
-- Name: fact_sales_denormalized; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.fact_sales_denormalized (
    sales_sk integer,
    sales_id character varying(50),
    customer_sk integer,
    product_sk integer,
    store_sk integer,
    salesperson_sk integer,
    campaign_sk integer,
    sales_date timestamp without time zone,
    total_amount numeric(12,2),
    customer_segment character varying(100),
    category character varying(100),
    store_type character varying(100),
    store_location character varying(200),
    campaign_name character varying(200)
);


--
-- Name: fact_sales_insert_test; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.fact_sales_insert_test (
    sales_sk integer,
    sales_id character varying(50),
    customer_sk integer,
    product_sk integer,
    store_sk integer,
    salesperson_sk integer,
    campaign_sk integer,
    sales_date timestamp without time zone,
    total_amount numeric(12,2)
);


--
-- Name: fact_sales_normalized; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.fact_sales_normalized (
    sales_sk integer,
    sales_id character varying(50),
    customer_sk integer,
    product_sk integer,
    store_sk integer,
    salesperson_sk integer,
    campaign_sk integer,
    sales_date timestamp without time zone,
    total_amount numeric(12,2)
);


--
-- Name: fact_sales_insert_test_campaign_sk_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX fact_sales_insert_test_campaign_sk_idx ON public.fact_sales_insert_test USING btree (campaign_sk);


--
-- Name: fact_sales_insert_test_customer_sk_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX fact_sales_insert_test_customer_sk_idx ON public.fact_sales_insert_test USING btree (customer_sk);


--
-- Name: fact_sales_insert_test_product_sk_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX fact_sales_insert_test_product_sk_idx ON public.fact_sales_insert_test USING btree (product_sk);


--
-- Name: fact_sales_insert_test_sales_sk_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX fact_sales_insert_test_sales_sk_idx ON public.fact_sales_insert_test USING btree (sales_sk);


--
-- Name: fact_sales_insert_test_salesperson_sk_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX fact_sales_insert_test_salesperson_sk_idx ON public.fact_sales_insert_test USING btree (salesperson_sk);


--
-- Name: fact_sales_insert_test_store_sk_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX fact_sales_insert_test_store_sk_idx ON public.fact_sales_insert_test USING btree (store_sk);


--
-- Name: idx_denorm_campaign_sk; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_denorm_campaign_sk ON public.fact_sales_denormalized USING btree (campaign_sk);


--
-- Name: idx_denorm_customer_sk; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_denorm_customer_sk ON public.fact_sales_denormalized USING btree (customer_sk);


--
-- Name: idx_denorm_product_sk; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_denorm_product_sk ON public.fact_sales_denormalized USING btree (product_sk);


--
-- Name: idx_denorm_salesperson_sk; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_denorm_salesperson_sk ON public.fact_sales_denormalized USING btree (salesperson_sk);


--
-- Name: idx_denorm_store_sk; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_denorm_store_sk ON public.fact_sales_denormalized USING btree (store_sk);


--
-- Name: idx_fact_campaign_sk; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_fact_campaign_sk ON public.fact_sales_normalized USING btree (campaign_sk);


--
-- Name: idx_fact_customer_sk; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_fact_customer_sk ON public.fact_sales_normalized USING btree (customer_sk);


--
-- Name: idx_fact_product_sk; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_fact_product_sk ON public.fact_sales_normalized USING btree (product_sk);


--
-- Name: idx_fact_salesperson_sk; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_fact_salesperson_sk ON public.fact_sales_normalized USING btree (salesperson_sk);


--
-- Name: idx_fact_store_sk; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_fact_store_sk ON public.fact_sales_normalized USING btree (store_sk);


--
-- Name: idx_sales_sk; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_sales_sk ON public.fact_sales_normalized USING btree (sales_sk);


--
-- PostgreSQL database dump complete
--

\unrestrict ndrMZRAJ01cack28zyHKidd771IOPTaT1OM1kilBJbxd8muax1OJAVnaXoH8F6M

