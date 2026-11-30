CREATE TABLE users (
	public_code VARCHAR(24) NOT NULL, 
	username VARCHAR(160) NOT NULL, 
	password_hash TEXT NOT NULL, 
	status VARCHAR(16) NOT NULL, 
	id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CHECK (status IN ('active','disabled')), 
	UNIQUE (public_code), 
	UNIQUE (username)
);

CREATE TABLE roles (
	name VARCHAR(30) NOT NULL, 
	PRIMARY KEY (name)
);

CREATE TABLE courses (
	code VARCHAR(60) NOT NULL, 
	title VARCHAR(200) NOT NULL, 
	description TEXT NOT NULL, 
	cover TEXT NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CHECK (status IN ('draft','published','archived')), 
	UNIQUE (code)
);

CREATE TABLE channel_shops (
	channel VARCHAR(30) NOT NULL, 
	external_shop_id VARCHAR(100) NOT NULL, 
	mode VARCHAR(24) NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (channel, external_shop_id), 
	CHECK (mode IN ('manual','not_connected')), 
	CHECK (status IN ('active','disabled'))
);

CREATE TABLE rate_buckets (
	key VARCHAR(64) NOT NULL, 
	"window" BIGINT NOT NULL, 
	count INTEGER NOT NULL, 
	PRIMARY KEY (key)
);

CREATE TABLE user_roles (
	user_id VARCHAR(36) NOT NULL, 
	role VARCHAR(30) NOT NULL, 
	PRIMARY KEY (user_id, role), 
	FOREIGN KEY(user_id) REFERENCES users (id), 
	FOREIGN KEY(role) REFERENCES roles (name)
);

CREATE TABLE auth_sessions (
	user_id VARCHAR(36) NOT NULL, 
	token_hash VARCHAR(64) NOT NULL, 
	expires_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	revoked_at TIMESTAMP WITH TIME ZONE, 
	last_seen_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id), 
	UNIQUE (token_hash)
);

CREATE INDEX ix_auth_sessions_user_id ON auth_sessions (user_id);

CREATE TABLE video_assets (
	provider VARCHAR(30) NOT NULL, 
	private_object_key TEXT NOT NULL, 
	provider_file_id TEXT, 
	sha256 VARCHAR(64) NOT NULL, 
	size_bytes BIGINT NOT NULL, 
	mime VARCHAR(60) NOT NULL, 
	state VARCHAR(20) NOT NULL, 
	uploaded_by VARCHAR(36) NOT NULL, 
	id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CHECK (state IN ('uploaded','ready','failed')), 
	CHECK (size_bytes > 0), 
	FOREIGN KEY(uploaded_by) REFERENCES users (id)
);

CREATE TABLE product_mappings (
	shop_id VARCHAR(36) NOT NULL, 
	external_sku VARCHAR(100) NOT NULL, 
	course_id VARCHAR(36) NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (shop_id, external_sku), 
	CHECK (status IN ('active','disabled')), 
	FOREIGN KEY(shop_id) REFERENCES channel_shops (id), 
	FOREIGN KEY(course_id) REFERENCES courses (id)
);

CREATE TABLE orders (
	shop_id VARCHAR(36) NOT NULL, 
	external_order_id VARCHAR(120) NOT NULL, 
	source VARCHAR(16) NOT NULL, 
	status VARCHAR(24) NOT NULL, 
	amount BIGINT NOT NULL, 
	currency VARCHAR(3) NOT NULL, 
	verified_by VARCHAR(36), 
	paid_at TIMESTAMP WITH TIME ZONE, 
	id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (shop_id, external_order_id), 
	CHECK (amount >= 0), 
	CHECK (source IN ('manual','demo')), 
	CHECK (status IN ('pending','paid_verified','partially_refunded','refunded','cancelled')), 
	FOREIGN KEY(shop_id) REFERENCES channel_shops (id), 
	FOREIGN KEY(verified_by) REFERENCES users (id)
);

CREATE TABLE audit_logs (
	actor_id VARCHAR(36), 
	action VARCHAR(100) NOT NULL, 
	target_type VARCHAR(60) NOT NULL, 
	target_id VARCHAR(100) NOT NULL, 
	result VARCHAR(20) NOT NULL, 
	reason TEXT NOT NULL, 
	request_id VARCHAR(36) NOT NULL, 
	id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(actor_id) REFERENCES users (id)
);

CREATE INDEX ix_audit_logs_request_id ON audit_logs (request_id);

CREATE INDEX ix_audit_logs_action ON audit_logs (action);

CREATE TABLE integration_events (
	shop_id VARCHAR(36) NOT NULL, 
	external_event_id VARCHAR(150) NOT NULL, 
	event_type VARCHAR(60) NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	received_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	payload_digest VARCHAR(64) NOT NULL, 
	id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (shop_id, external_event_id), 
	FOREIGN KEY(shop_id) REFERENCES channel_shops (id)
);

CREATE TABLE lessons (
	course_id VARCHAR(36) NOT NULL, 
	title VARCHAR(200) NOT NULL, 
	sort_order INTEGER NOT NULL, 
	asset_id VARCHAR(36), 
	duration INTEGER NOT NULL, 
	status VARCHAR(16) NOT NULL, 
	id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (course_id, sort_order), 
	CHECK (sort_order > 0 AND duration >= 0), 
	CHECK (status IN ('active','archived')), 
	FOREIGN KEY(course_id) REFERENCES courses (id), 
	FOREIGN KEY(asset_id) REFERENCES video_assets (id)
);

CREATE INDEX ix_lessons_course_id ON lessons (course_id);

CREATE TABLE order_items (
	order_id VARCHAR(36) NOT NULL, 
	external_line_id VARCHAR(100) NOT NULL, 
	sku VARCHAR(100) NOT NULL, 
	course_id VARCHAR(36) NOT NULL, 
	quantity INTEGER NOT NULL, 
	amount BIGINT NOT NULL, 
	status VARCHAR(24) NOT NULL, 
	id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (order_id, external_line_id), 
	CHECK (quantity = 1), 
	CHECK (amount >= 0), 
	CHECK (status IN ('pending','paid_verified','refunded','cancelled')), 
	FOREIGN KEY(order_id) REFERENCES orders (id), 
	FOREIGN KEY(course_id) REFERENCES courses (id)
);

CREATE INDEX ix_order_items_order_id ON order_items (order_id);

CREATE TABLE redeem_codes (
	order_item_id VARCHAR(36) NOT NULL, 
	course_id VARCHAR(36) NOT NULL, 
	code_hmac VARCHAR(64) NOT NULL, 
	key_version VARCHAR(16) NOT NULL, 
	status VARCHAR(16) NOT NULL, 
	expires_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	redeemed_by VARCHAR(36), 
	redeemed_at TIMESTAMP WITH TIME ZONE, 
	id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CHECK (status IN ('unused','redeemed','void','expired')), 
	FOREIGN KEY(order_item_id) REFERENCES order_items (id), 
	FOREIGN KEY(course_id) REFERENCES courses (id), 
	UNIQUE (code_hmac), 
	FOREIGN KEY(redeemed_by) REFERENCES users (id)
);

CREATE INDEX ix_redeem_codes_order_item_id ON redeem_codes (order_item_id);

CREATE UNIQUE INDEX uq_live_code_item ON redeem_codes (order_item_id) WHERE status IN ('unused','redeemed');

CREATE TABLE learning_progress (
	user_id VARCHAR(36) NOT NULL, 
	lesson_id VARCHAR(36) NOT NULL, 
	position_seconds INTEGER NOT NULL, 
	completed BOOLEAN NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (user_id, lesson_id), 
	CHECK (position_seconds >= 0), 
	FOREIGN KEY(user_id) REFERENCES users (id), 
	FOREIGN KEY(lesson_id) REFERENCES lessons (id)
);

CREATE TABLE refunds (
	order_item_id VARCHAR(36) NOT NULL, 
	external_refund_id VARCHAR(150) NOT NULL, 
	amount BIGINT NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	confirmed_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	operator_id VARCHAR(36) NOT NULL, 
	id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CHECK (amount >= 0), 
	CHECK (status = 'confirmed'), 
	UNIQUE (order_item_id), 
	FOREIGN KEY(order_item_id) REFERENCES order_items (id), 
	UNIQUE (external_refund_id), 
	FOREIGN KEY(operator_id) REFERENCES users (id)
);

CREATE TABLE entitlements (
	user_id VARCHAR(36) NOT NULL, 
	course_id VARCHAR(36) NOT NULL, 
	order_item_id VARCHAR(36) NOT NULL, 
	redeem_code_id VARCHAR(36) NOT NULL, 
	status VARCHAR(16) NOT NULL, 
	granted_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	expires_at TIMESTAMP WITH TIME ZONE, 
	revoked_at TIMESTAMP WITH TIME ZONE, 
	reason TEXT, 
	id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CHECK (status IN ('active','revoked','expired')), 
	FOREIGN KEY(user_id) REFERENCES users (id), 
	FOREIGN KEY(course_id) REFERENCES courses (id), 
	UNIQUE (order_item_id), 
	FOREIGN KEY(order_item_id) REFERENCES order_items (id), 
	UNIQUE (redeem_code_id), 
	FOREIGN KEY(redeem_code_id) REFERENCES redeem_codes (id)
);

CREATE INDEX ix_entitlements_user_id ON entitlements (user_id);

CREATE INDEX ix_entitlements_course_id ON entitlements (course_id);

CREATE TABLE play_sessions (
	user_id VARCHAR(36) NOT NULL, 
	auth_session_id VARCHAR(36) NOT NULL, 
	entitlement_id VARCHAR(36) NOT NULL, 
	lesson_id VARCHAR(36) NOT NULL, 
	token_hash VARCHAR(64) NOT NULL, 
	status VARCHAR(16) NOT NULL, 
	expires_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	last_heartbeat_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	revoked_at TIMESTAMP WITH TIME ZONE, 
	id VARCHAR(36) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CHECK (status IN ('active','expired','revoked')), 
	FOREIGN KEY(user_id) REFERENCES users (id), 
	FOREIGN KEY(auth_session_id) REFERENCES auth_sessions (id), 
	FOREIGN KEY(entitlement_id) REFERENCES entitlements (id), 
	FOREIGN KEY(lesson_id) REFERENCES lessons (id), 
	UNIQUE (token_hash)
);

CREATE INDEX ix_play_sessions_user_id ON play_sessions (user_id);
