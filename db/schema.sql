-- QuickKart Compare — PostgreSQL DDL generated from SQLAlchemy models.
-- Source of truth: services/api/app/models/. Regenerate: python scripts/dump_schema.py

CREATE TABLE categories (
	id UUID NOT NULL, 
	name VARCHAR(120) NOT NULL, 
	slug VARCHAR(140) NOT NULL, 
	display_order INTEGER NOT NULL, 
	parent_id UUID, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (name), 
	UNIQUE (slug), 
	FOREIGN KEY(parent_id) REFERENCES categories (id)
);

CREATE TABLE platforms (
	id UUID NOT NULL, 
	name VARCHAR(60) NOT NULL, 
	base_url VARCHAR(255), 
	is_external BOOLEAN NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (name)
);

CREATE TABLE users (
	id UUID NOT NULL, 
	name VARCHAR(120) NOT NULL, 
	email VARCHAR(255) NOT NULL, 
	password_hash VARCHAR(255) NOT NULL, 
	role VARCHAR(20) NOT NULL, 
	phone VARCHAR(20), 
	is_active BOOLEAN NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_users_role CHECK (role IN ('customer', 'vendor', 'admin', 'delivery'))
);

CREATE TABLE admin_audit_logs (
	id UUID NOT NULL, 
	admin_user_id UUID NOT NULL, 
	action VARCHAR(60) NOT NULL, 
	entity_type VARCHAR(40) NOT NULL, 
	entity_id VARCHAR(64) NOT NULL, 
	detail JSON, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(admin_user_id) REFERENCES users (id)
);

CREATE TABLE carts (
	id UUID NOT NULL, 
	user_id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (user_id), 
	FOREIGN KEY(user_id) REFERENCES users (id)
);

CREATE TABLE orders (
	id UUID NOT NULL, 
	user_id UUID NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	total_amount NUMERIC(12, 2) NOT NULL, 
	delivery_fee NUMERIC(12, 2) NOT NULL, 
	refunded_amount NUMERIC(12, 2) NOT NULL, 
	payment_status VARCHAR(20) NOT NULL, 
	address_snapshot JSON, 
	placed_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_orders_status CHECK (status IN ('placed', 'confirmed', 'shipped', 'delivered', 'cancelled')), 
	CONSTRAINT ck_orders_payment_status CHECK (payment_status IN ('pending', 'paid', 'refunded')), 
	FOREIGN KEY(user_id) REFERENCES users (id)
);

CREATE TABLE price_fetch_jobs (
	id UUID NOT NULL, 
	platform_id UUID NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	items_found INTEGER NOT NULL, 
	items_matched INTEGER NOT NULL, 
	error TEXT, 
	started_at TIMESTAMP WITH TIME ZONE, 
	finished_at TIMESTAMP WITH TIME ZONE, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_fetch_jobs_status CHECK (status IN ('queued', 'running', 'done', 'failed')), 
	FOREIGN KEY(platform_id) REFERENCES platforms (id)
);

CREATE TABLE user_addresses (
	id UUID NOT NULL, 
	user_id UUID NOT NULL, 
	label VARCHAR(40) NOT NULL, 
	name VARCHAR(120) NOT NULL, 
	phone VARCHAR(20) NOT NULL, 
	line1 VARCHAR(255) NOT NULL, 
	city VARCHAR(80) NOT NULL, 
	pincode VARCHAR(10) NOT NULL, 
	is_default BOOLEAN NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id)
);

CREATE TABLE user_checkout_details (
	user_id UUID NOT NULL, 
	name VARCHAR(120) NOT NULL, 
	phone VARCHAR(20) NOT NULL, 
	line1 VARCHAR(255) NOT NULL, 
	city VARCHAR(80) NOT NULL, 
	pincode VARCHAR(10) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (user_id), 
	FOREIGN KEY(user_id) REFERENCES users (id)
);

CREATE TABLE vendors (
	id UUID NOT NULL, 
	user_id UUID NOT NULL, 
	store_name VARCHAR(160) NOT NULL, 
	description TEXT, 
	status VARCHAR(20) NOT NULL, 
	commission_rate NUMERIC(5, 2) NOT NULL, 
	bank_ref VARCHAR(120), 
	address_line TEXT, 
	city VARCHAR(80), 
	pincode VARCHAR(10), 
	gstin VARCHAR(15), 
	fssai_licence VARCHAR(14), 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_vendors_status CHECK (status IN ('pending', 'approved', 'rejected')), 
	UNIQUE (user_id), 
	FOREIGN KEY(user_id) REFERENCES users (id)
);

CREATE TABLE payments (
	id UUID NOT NULL, 
	order_id UUID NOT NULL, 
	method VARCHAR(20) NOT NULL, 
	amount NUMERIC(12, 2) NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	provider_ref VARCHAR(120), 
	paid_at TIMESTAMP WITH TIME ZONE, 
	provider VARCHAR(30), 
	provider_payment_id VARCHAR(120), 
	provider_status VARCHAR(40), 
	status_history JSON, 
	instrument_label VARCHAR(60), 
	error_message VARCHAR(255), 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_payments_method CHECK (method IN ('card', 'upi', 'cod', 'test')), 
	CONSTRAINT ck_payments_status CHECK (status IN ('initiated', 'processing', 'success', 'failed')), 
	FOREIGN KEY(order_id) REFERENCES orders (id)
);

CREATE TABLE products (
	id UUID NOT NULL, 
	vendor_id UUID, 
	category_id UUID, 
	name VARCHAR(200) NOT NULL, 
	brand VARCHAR(120), 
	description TEXT, 
	image_url VARCHAR(500), 
	quantity_value NUMERIC(10, 2), 
	quantity_unit VARCHAR(10), 
	is_active BOOLEAN NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(vendor_id) REFERENCES vendors (id), 
	FOREIGN KEY(category_id) REFERENCES categories (id)
);

CREATE TABLE vendor_sub_orders (
	id UUID NOT NULL, 
	order_id UUID NOT NULL, 
	vendor_id UUID NOT NULL, 
	subtotal NUMERIC(12, 2) NOT NULL, 
	commission_amount NUMERIC(12, 2) NOT NULL, 
	vendor_payout NUMERIC(12, 2) NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_sub_orders_status CHECK (status IN ('placed', 'confirmed', 'shipped', 'delivered', 'cancelled')), 
	FOREIGN KEY(order_id) REFERENCES orders (id), 
	FOREIGN KEY(vendor_id) REFERENCES vendors (id)
);

CREATE TABLE cart_items (
	id UUID NOT NULL, 
	cart_id UUID NOT NULL, 
	product_id UUID NOT NULL, 
	qty INTEGER NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_cart_item_product UNIQUE (cart_id, product_id), 
	CONSTRAINT ck_cart_items_qty_positive CHECK (qty > 0), 
	FOREIGN KEY(cart_id) REFERENCES carts (id), 
	FOREIGN KEY(product_id) REFERENCES products (id)
);

CREATE TABLE commissions (
	id UUID NOT NULL, 
	sub_order_id UUID NOT NULL, 
	vendor_id UUID NOT NULL, 
	rate_applied NUMERIC(5, 2) NOT NULL, 
	gross_amount NUMERIC(12, 2) NOT NULL, 
	commission_amount NUMERIC(12, 2) NOT NULL, 
	payout_amount NUMERIC(12, 2) NOT NULL, 
	settled BOOLEAN NOT NULL, 
	settled_at TIMESTAMP WITH TIME ZONE, 
	reversed_at TIMESTAMP WITH TIME ZONE, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (sub_order_id), 
	FOREIGN KEY(sub_order_id) REFERENCES vendor_sub_orders (id), 
	FOREIGN KEY(vendor_id) REFERENCES vendors (id)
);

CREATE TABLE deliveries (
	id UUID NOT NULL, 
	sub_order_id UUID NOT NULL, 
	order_id UUID NOT NULL, 
	partner_id UUID, 
	status VARCHAR(20) NOT NULL, 
	eta_minutes INTEGER NOT NULL, 
	estimated_delivery_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	assigned_at TIMESTAMP WITH TIME ZONE, 
	picked_up_at TIMESTAMP WITH TIME ZONE, 
	out_for_delivery_at TIMESTAMP WITH TIME ZONE, 
	delivered_at TIMESTAMP WITH TIME ZONE, 
	cod_amount NUMERIC(12, 2) NOT NULL, 
	cod_collected BOOLEAN NOT NULL, 
	cod_remitted_at TIMESTAMP WITH TIME ZONE, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_deliveries_status CHECK (status IN ('awaiting_assignment', 'assigned', 'picked_up', 'out_for_delivery', 'delivered', 'cancelled')), 
	CONSTRAINT uq_deliveries_sub_order UNIQUE (sub_order_id), 
	FOREIGN KEY(sub_order_id) REFERENCES vendor_sub_orders (id), 
	FOREIGN KEY(order_id) REFERENCES orders (id), 
	FOREIGN KEY(partner_id) REFERENCES users (id)
);

CREATE TABLE favourites (
	id UUID NOT NULL, 
	user_id UUID NOT NULL, 
	product_id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_favourites_user_product UNIQUE (user_id, product_id), 
	FOREIGN KEY(user_id) REFERENCES users (id), 
	FOREIGN KEY(product_id) REFERENCES products (id)
);

CREATE TABLE inventory (
	id UUID NOT NULL, 
	product_id UUID NOT NULL, 
	stock_qty INTEGER NOT NULL, 
	low_stock_threshold INTEGER NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (product_id), 
	FOREIGN KEY(product_id) REFERENCES products (id)
);

CREATE TABLE order_items (
	id UUID NOT NULL, 
	order_id UUID NOT NULL, 
	sub_order_id UUID NOT NULL, 
	product_id UUID NOT NULL, 
	qty INTEGER NOT NULL, 
	unit_price NUMERIC(10, 2) NOT NULL, 
	line_total NUMERIC(12, 2) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(order_id) REFERENCES orders (id), 
	FOREIGN KEY(sub_order_id) REFERENCES vendor_sub_orders (id), 
	FOREIGN KEY(product_id) REFERENCES products (id)
);

CREATE TABLE product_prices (
	id UUID NOT NULL, 
	product_id UUID NOT NULL, 
	platform_id UUID NOT NULL, 
	price NUMERIC(10, 2) NOT NULL, 
	mrp NUMERIC(10, 2), 
	in_stock BOOLEAN NOT NULL, 
	delivery_eta_minutes INTEGER, 
	image_url VARCHAR(1000), 
	source_url VARCHAR(1000), 
	source VARCHAR(20) NOT NULL, 
	fetched_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_price_product_platform UNIQUE (product_id, platform_id), 
	CONSTRAINT ck_prices_source CHECK (source IN ('seed', 'scraper', 'vendor', 'live')), 
	FOREIGN KEY(product_id) REFERENCES products (id), 
	FOREIGN KEY(platform_id) REFERENCES platforms (id)
);

CREATE TABLE refunds (
	id UUID NOT NULL, 
	order_id UUID NOT NULL, 
	payment_id UUID, 
	sub_order_id UUID, 
	amount NUMERIC(12, 2) NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	provider VARCHAR(30) NOT NULL, 
	provider_refund_id VARCHAR(120), 
	reason VARCHAR(255), 
	breakdown JSON, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_refunds_status CHECK (status IN ('succeeded', 'processing', 'failed', 'pending_manual')), 
	FOREIGN KEY(order_id) REFERENCES orders (id), 
	FOREIGN KEY(payment_id) REFERENCES payments (id), 
	FOREIGN KEY(sub_order_id) REFERENCES vendor_sub_orders (id)
);

CREATE TABLE product_price_history (
	id UUID NOT NULL, 
	product_id UUID NOT NULL, 
	platform_id UUID NOT NULL, 
	price_row_id UUID, 
	price NUMERIC(10, 2) NOT NULL, 
	mrp NUMERIC(10, 2), 
	in_stock BOOLEAN NOT NULL, 
	source VARCHAR(20) NOT NULL, 
	changed_by_user_id UUID, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(product_id) REFERENCES products (id), 
	FOREIGN KEY(platform_id) REFERENCES platforms (id), 
	FOREIGN KEY(price_row_id) REFERENCES product_prices (id), 
	FOREIGN KEY(changed_by_user_id) REFERENCES users (id)
);
