-- BOOSTORA schema + seed data (generated from the running app; the app creates this itself on first run)
BEGIN TRANSACTION;
CREATE TABLE credentials(user_id INTEGER PRIMARY KEY, pw_hash TEXT NOT NULL, verified INTEGER NOT NULL DEFAULT 0,
  role TEXT NOT NULL DEFAULT 'user', failed INTEGER NOT NULL DEFAULT 0, locked_until REAL NOT NULL DEFAULT 0);
CREATE TABLE deposits(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, method TEXT NOT NULL,
  amount INTEGER NOT NULL CHECK(amount>0), reference TEXT NOT NULL, proof_path TEXT,
  status TEXT NOT NULL DEFAULT 'pending', reviewed_by TEXT, UNIQUE(method, reference));
CREATE TABLE ledger(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, delta INTEGER NOT NULL,
  kind TEXT NOT NULL, ref_type TEXT NOT NULL, ref_id INTEGER NOT NULL, balance_after INTEGER NOT NULL,
  UNIQUE(kind, ref_type, ref_id));
CREATE TABLE notifications(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, text TEXT NOT NULL, read INTEGER NOT NULL DEFAULT 0);
CREATE TABLE orders(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, service_id INTEGER NOT NULL,
  target TEXT NOT NULL, qty INTEGER NOT NULL, cost INTEGER NOT NULL, status TEXT NOT NULL DEFAULT 'pending');
CREATE TABLE points_ledger(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, delta INTEGER NOT NULL,
  reason TEXT NOT NULL, ref TEXT NOT NULL, UNIQUE(user_id, reason, ref));
CREATE TABLE receipts(id INTEGER PRIMARY KEY, deposit_id INTEGER UNIQUE NOT NULL, number TEXT NOT NULL,
  user_id INTEGER NOT NULL, amount INTEGER NOT NULL, method TEXT NOT NULL, reference TEXT NOT NULL);
CREATE TABLE service_meta(service_id INTEGER PRIMARY KEY, category TEXT NOT NULL, description TEXT, eta TEXT);
INSERT INTO "service_meta" VALUES(1,'instagram','Placeholder service - edit price and details in Admin > Services.','0-24 hours');
INSERT INTO "service_meta" VALUES(2,'tiktok','Placeholder service - edit price and details in Admin > Services.','0-24 hours');
INSERT INTO "service_meta" VALUES(3,'youtube','Placeholder service - edit price and details in Admin > Services.','0-24 hours');
INSERT INTO "service_meta" VALUES(4,'facebook','Placeholder service - edit price and details in Admin > Services.','0-24 hours');
INSERT INTO "service_meta" VALUES(5,'x','Placeholder service - edit price and details in Admin > Services.','0-24 hours');
INSERT INTO "service_meta" VALUES(6,'snapchat','Placeholder service - edit price and details in Admin > Services.','0-24 hours');
INSERT INTO "service_meta" VALUES(7,'telegram','Placeholder service - edit price and details in Admin > Services.','0-24 hours');
INSERT INTO "service_meta" VALUES(8,'twitch','Placeholder service - edit price and details in Admin > Services.','0-24 hours');
INSERT INTO "service_meta" VALUES(9,'kick','Placeholder service - edit price and details in Admin > Services.','0-24 hours');
INSERT INTO "service_meta" VALUES(10,'spotify','Placeholder service - edit price and details in Admin > Services.','0-24 hours');
INSERT INTO "service_meta" VALUES(11,'soundcloud','Placeholder service - edit price and details in Admin > Services.','0-24 hours');
INSERT INTO "service_meta" VALUES(12,'whatsapp','Placeholder service - edit price and details in Admin > Services.','0-24 hours');
INSERT INTO "service_meta" VALUES(13,'discord','Placeholder service - edit price and details in Admin > Services.','0-24 hours');
INSERT INTO "service_meta" VALUES(14,'reddit','Placeholder service - edit price and details in Admin > Services.','0-24 hours');
INSERT INTO "service_meta" VALUES(15,'pinterest','Placeholder service - edit price and details in Admin > Services.','0-24 hours');
INSERT INTO "service_meta" VALUES(16,'linkedin','Placeholder service - edit price and details in Admin > Services.','0-24 hours');
INSERT INTO "service_meta" VALUES(17,'threads','Placeholder service - edit price and details in Admin > Services.','0-24 hours');
INSERT INTO "service_meta" VALUES(18,'websites','Placeholder service - edit price and details in Admin > Services.','0-24 hours');
INSERT INTO "service_meta" VALUES(19,'apps','Placeholder service - edit price and details in Admin > Services.','0-24 hours');
INSERT INTO "service_meta" VALUES(20,'offers','Placeholder service - edit price and details in Admin > Services.','0-24 hours');
CREATE TABLE services(id INTEGER PRIMARY KEY, name TEXT NOT NULL,
  price_per_1000 INTEGER NOT NULL, min_qty INTEGER NOT NULL, max_qty INTEGER NOT NULL, active INTEGER NOT NULL DEFAULT 1);
INSERT INTO "services" VALUES(1,'Instagram Starter',150,100,10000,1);
INSERT INTO "services" VALUES(2,'TikTok Starter',150,100,10000,1);
INSERT INTO "services" VALUES(3,'YouTube Starter',150,100,10000,1);
INSERT INTO "services" VALUES(4,'Facebook Starter',150,100,10000,1);
INSERT INTO "services" VALUES(5,'X / Twitter Starter',150,100,10000,1);
INSERT INTO "services" VALUES(6,'Snapchat Starter',150,100,10000,1);
INSERT INTO "services" VALUES(7,'Telegram Starter',150,100,10000,1);
INSERT INTO "services" VALUES(8,'Twitch Starter',150,100,10000,1);
INSERT INTO "services" VALUES(9,'Kick Starter',150,100,10000,1);
INSERT INTO "services" VALUES(10,'Spotify Starter',150,100,10000,1);
INSERT INTO "services" VALUES(11,'SoundCloud Starter',150,100,10000,1);
INSERT INTO "services" VALUES(12,'WhatsApp Starter',150,100,10000,1);
INSERT INTO "services" VALUES(13,'Discord Starter',150,100,10000,1);
INSERT INTO "services" VALUES(14,'Reddit Starter',150,100,10000,1);
INSERT INTO "services" VALUES(15,'Pinterest Starter',150,100,10000,1);
INSERT INTO "services" VALUES(16,'LinkedIn Starter',150,100,10000,1);
INSERT INTO "services" VALUES(17,'Threads Starter',150,100,10000,1);
INSERT INTO "services" VALUES(18,'Websites Starter',150,100,10000,1);
INSERT INTO "services" VALUES(19,'Applications Starter',150,100,10000,1);
INSERT INTO "services" VALUES(20,'Exclusive offers Starter',150,100,10000,1);
CREATE TABLE settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE ticket_messages(id INTEGER PRIMARY KEY, ticket_id INTEGER NOT NULL, author_id INTEGER NOT NULL,
  staff INTEGER NOT NULL, body TEXT NOT NULL);
CREATE TABLE tickets(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, category TEXT NOT NULL, subject TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'open', priority TEXT NOT NULL DEFAULT 'normal', assigned_to INTEGER);
CREATE TABLE tokens(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, purpose TEXT NOT NULL,
  token_hash TEXT UNIQUE NOT NULL, expires REAL NOT NULL, used INTEGER NOT NULL DEFAULT 0);
CREATE TABLE users(id INTEGER PRIMARY KEY, email TEXT UNIQUE NOT NULL,
  balance INTEGER NOT NULL DEFAULT 0 CHECK(balance>=0));
COMMIT;
