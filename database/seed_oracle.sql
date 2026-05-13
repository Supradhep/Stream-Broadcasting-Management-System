
SET DEFINE OFF;

INSERT INTO channel (channel_name, category, created_date, language)
SELECT 'PixelPlay HQ', 'Gaming', TO_DATE('2025-01-10', 'YYYY-MM-DD'), 'English' FROM dual;
INSERT INTO channel (channel_name, category, created_date, language)
SELECT 'Code & Coffee', 'Technology', TO_DATE('2025-02-01', 'YYYY-MM-DD'), 'English' FROM dual;

-- STREAMERS
INSERT INTO streamer (streamer_name, email, phone, experience_years)
SELECT 'Alex Rivers', 'alex@example.com', '555-0100', 4 FROM dual;
INSERT INTO streamer (streamer_name, email, phone, experience_years)
SELECT 'Jordan Lee', 'jordan@example.com', NULL, 2 FROM dual;

-- VIEWERS
INSERT INTO viewer (viewer_name, email, city, age)
SELECT 'Sam Viewer', 'sam@example.com', 'Chennai', 22 FROM dual;
INSERT INTO viewer (viewer_name, email, city, age)
SELECT 'Taylor Watch', 'taylor@example.com', NULL, 19 FROM dual;

-- STREAMS (use channel subqueries so identity values are irrelevant)
INSERT INTO stream (title, start_time, duration, channel_id)
SELECT
  'Weekly Ranked Grind',
  TO_TIMESTAMP('2026-03-29 18:00:00', 'YYYY-MM-DD HH24:MI:SS'),
  120,
  c.channel_id
FROM channel c
WHERE c.channel_name = 'PixelPlay HQ';

INSERT INTO stream (title, start_time, duration, channel_id)
SELECT
  'Rust for Beginners',
  TO_TIMESTAMP('2026-03-28 14:00:00', 'YYYY-MM-DD HH24:MI:SS'),
  90,
  c.channel_id
FROM channel c
WHERE c.channel_name = 'Code & Coffee';

-- SUBSCRIPTIONS
INSERT INTO subscription (viewer_id, channel_id, start_date, status)
SELECT
  v.viewer_id,
  c.channel_id,
  TO_DATE('2026-01-15', 'YYYY-MM-DD'),
  'Active'
FROM viewer v, channel c
WHERE v.viewer_name = 'Sam Viewer'
  AND c.channel_name = 'PixelPlay HQ';

INSERT INTO subscription (viewer_id, channel_id, start_date, status)
SELECT
  v.viewer_id,
  c.channel_id,
  TO_DATE('2026-02-20', 'YYYY-MM-DD'),
  'Active'
FROM viewer v, channel c
WHERE v.viewer_name = 'Taylor Watch'
  AND c.channel_name = 'Code & Coffee';

-- ADVERTISEMENTS
INSERT INTO advertisement (brand_name, ad_duration, cost)
SELECT 'Nexus Energy', 30, 4999.99 FROM dual;

-- CHANNEL_AD (schedule ad on channel)
INSERT INTO channel_ad (channel_id, ad_id, display_time)
SELECT
  c.channel_id,
  a.ad_id,
  TO_TIMESTAMP('2026-03-29 18:15:00', 'YYYY-MM-DD HH24:MI:SS')
FROM channel c, advertisement a
WHERE c.channel_name = 'PixelPlay HQ'
  AND a.brand_name = 'Nexus Energy';

-- VIEW_HISTORY
INSERT INTO view_history (viewer_id, stream_id, watch_time, device_type)
SELECT
  v.viewer_id,
  s.stream_id,
  45,
  'Desktop'
FROM viewer v, stream s
WHERE v.viewer_name = 'Sam Viewer'
  AND s.title = 'Weekly Ranked Grind';

INSERT INTO view_history (viewer_id, stream_id, watch_time, device_type)
SELECT
  v.viewer_id,
  s.stream_id,
  30,
  'Mobile'
FROM viewer v, stream s
WHERE v.viewer_name = 'Taylor Watch'
  AND s.title = 'Rust for Beginners';

-- STREAM_ASSIGNMENT
INSERT INTO stream_assignment (streamer_id, stream_id, assigned_date, role)
SELECT
  st.streamer_id,
  s.stream_id,
  TO_DATE('2026-03-28', 'YYYY-MM-DD'),
  'Host'
FROM streamer st, stream s
WHERE st.streamer_name = 'Alex Rivers'
  AND s.title = 'Weekly Ranked Grind';

INSERT INTO stream_assignment (streamer_id, stream_id, assigned_date, role)
SELECT
  st.streamer_id,
  s.stream_id,
  TO_DATE('2026-03-27', 'YYYY-MM-DD'),
  'Host'
FROM streamer st, stream s
WHERE st.streamer_name = 'Jordan Lee'
  AND s.title = 'Rust for Beginners';

PROMPT Seed data inserted successfully.

