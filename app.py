"""
Stream Broadcasting Management System — web app with Oracle SQL persistence.

Implements entities from the Product Description Document and UI fields from design.docx.
"""

import os
from datetime import date, datetime
from pathlib import Path

import oracledb
from flask import Flask, flash, g, redirect, render_template, request, url_for

BASE_DIR = Path(__file__).resolve().parent
SCHEMA_ORACLE = BASE_DIR / "database" / "schema_oracle.sql"
SEED_ORACLE = BASE_DIR / "database" / "seed_oracle.sql"

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "sbms-dev-key-change-in-production")


def _oracle_config():
    user = os.environ.get("ORACLE_USER")
    password = os.environ.get("ORACLE_PASSWORD")
    dsn = os.environ.get("ORACLE_DSN")
    missing = [k for k, v in [("ORACLE_USER", user), ("ORACLE_PASSWORD", password), ("ORACLE_DSN", dsn)] if not v]
    if missing:
        raise RuntimeError(
            "Missing Oracle connection env vars: "
            + ", ".join(missing)
            + ". Set ORACLE_USER, ORACLE_PASSWORD, ORACLE_DSN."
        )
    return user, password, dsn


def get_db():
    if "conn" not in g:
        user, password, dsn = _oracle_config()
        g.conn = oracledb.connect(user=user, password=password, dsn=dsn)
    return g.conn


@app.teardown_appcontext
def close_db(_exc):
    conn = g.pop("conn", None)
    if conn is not None:
        conn.close()


def _rows_to_dict_list(cur):
    cols = [d[0].lower() for d in cur.description] if cur.description else []
    out = []
    for row in cur.fetchall():
        out.append({cols[i]: row[i] for i in range(len(cols))})
    return out


def query_all(sql, params=None):
    cur = get_db().cursor()
    cur.execute(sql, params or {})
    return _rows_to_dict_list(cur)


def query_one(sql, params=None):
    cur = get_db().cursor()
    cur.execute(sql, params or {})
    row = cur.fetchone()
    if not row:
        return None
    cols = [d[0].lower() for d in cur.description]
    return {cols[i]: row[i] for i in range(len(cols))}


def execute(sql, params=None):
    cur = get_db().cursor()
    cur.execute(sql, params or {})
    return cur


def commit():
    get_db().commit()


def parse_dt(value: str | None):
    """
    Convert HTML `datetime-local` value to Python `datetime`.
    Expected formats:
      - 'YYYY-MM-DDTHH:MM'
      - (optionally) 'YYYY-MM-DDTHH:MM:SS'
    """
    if not value:
        return None
    s = value.replace("T", " ")
    if len(s) == 16:
        # No seconds: YYYY-MM-DD HH:MM
        s += ":00"
    return datetime.strptime(s, "%Y-%m-%d %H:%M:%S")


def parse_date(value: str | None):
    if not value:
        return None
    return datetime.strptime(value, "%Y-%m-%d").date()


def fmt_datetime_local(dt: datetime | None):
    if not dt:
        return ""
    if isinstance(dt, str):
        return dt
    return dt.strftime("%Y-%m-%dT%H:%M")


def fmt_date_input(d: date | None):
    if not d:
        return ""
    if isinstance(d, str):
        return d
    return d.strftime("%Y-%m-%d")


def maybe_init_oracle():
    """
    Optional schema/seed initialization.
    Enable by setting: SBMS_INIT_ORACLE=1
    """
    if os.environ.get("SBMS_INIT_ORACLE") != "1":
        return
    if not (SCHEMA_ORACLE.exists() and SEED_ORACLE.exists()):
        raise RuntimeError("Missing schema_oracle.sql or seed_oracle.sql in database/.")

    with open(SCHEMA_ORACLE, encoding="utf-8") as f:
        schema_sql = f.read()
    with open(SEED_ORACLE, encoding="utf-8") as f:
        seed_sql = f.read()

    # oracledb can execute multiple statements in one call depending on mode,
    # so we do a simple split for safety.
    conn = get_db()
    cur = conn.cursor()
    for raw in schema_sql.split(";"):
        statement = raw.strip()
        if not statement:
            continue
        u = statement.lstrip().upper()
        if u.startswith("SET ") or u.startswith("PROMPT ") or u.startswith("--"):
            continue
        cur.execute(statement)

    for raw in seed_sql.split(";"):
        statement = raw.strip()
        if not statement:
            continue
        u = statement.lstrip().upper()
        if u.startswith("SET ") or u.startswith("PROMPT ") or u.startswith("--"):
            continue
        cur.execute(statement)
    conn.commit()


@app.route("/")
def index():
    stats = {
        "channels": query_one("SELECT COUNT(*) AS cnt FROM channel")["cnt"],
        "streams": query_one("SELECT COUNT(*) AS cnt FROM stream")["cnt"],
        "streamers": query_one("SELECT COUNT(*) AS cnt FROM streamer")["cnt"],
        "viewers": query_one("SELECT COUNT(*) AS cnt FROM viewer")["cnt"],
    }
    live_streams = query_all(
        """
        SELECT
          s.stream_id,
          s.title,
          s.start_time,
          c.channel_name
        FROM stream s
        JOIN channel c ON c.channel_id = s.channel_id
        ORDER BY s.start_time DESC
        FETCH FIRST 12 ROWS ONLY
        """
    )
    return render_template(
        "index.html",
        title="Dashboard",
        stats=stats,
        live_streams=live_streams,
    )


# --- Channels ---
@app.route("/channels", methods=["GET", "POST"])
def channels():
    if request.method == "POST":
        execute(
            """
            INSERT INTO channel (channel_name, category, created_date, language)
            VALUES (:channel_name, :category, :created_date, :language)
            """,
            {
                "channel_name": request.form["channel_name"].strip(),
                "category": request.form["category"].strip(),
                "created_date": parse_date(request.form["created_date"]),
                "language": request.form["language"].strip(),
            },
        )
        commit()
        flash("Channel saved to the database.", "success")
        return redirect(url_for("channels"))
    rows = query_all("SELECT * FROM channel ORDER BY channel_id DESC")
    cols = list(rows[0].keys()) if rows else [
        "channel_id", "channel_name", "category", "created_date", "language",
    ]
    return render_template(
        "channels.html",
        title="Channels",
        rows=rows,
        columns=cols,
        pk_field="channel_id",
        edit_endpoint="channels_edit",
        delete_endpoint="channels_delete",
    )


@app.route("/channels/<int:channel_id>/edit", methods=["GET", "POST"])
def channels_edit(channel_id: int):
    if request.method == "POST":
        execute(
            """
            UPDATE channel
            SET channel_name = :channel_name,
                category = :category,
                created_date = :created_date,
                language = :language
            WHERE channel_id = :channel_id
            """,
            {
                "channel_id": channel_id,
                "channel_name": request.form["channel_name"].strip(),
                "category": request.form["category"].strip(),
                "created_date": parse_date(request.form["created_date"]),
                "language": request.form["language"].strip(),
            },
        )
        commit()
        flash("Channel updated successfully.", "success")
        return redirect(url_for("channels"))

    record = query_one(
        """
        SELECT channel_id, channel_name, category, created_date, language
        FROM channel
        WHERE channel_id = :channel_id
        """,
        {"channel_id": channel_id},
    )
    if not record:
        flash("Channel not found.", "error")
        return redirect(url_for("channels"))
    record["created_date"] = fmt_date_input(record.get("created_date"))
    return render_template("edit_channel.html", title="Edit Channel", record=record)


@app.route("/channels/<int:channel_id>/delete", methods=["POST"])
def channels_delete(channel_id: int):
    execute("DELETE FROM channel WHERE channel_id = :channel_id", {"channel_id": channel_id})
    commit()
    flash("Channel deleted.", "success")
    return redirect(url_for("channels"))


# --- Streamers ---
@app.route("/streamers", methods=["GET", "POST"])
def streamers():
    if request.method == "POST":
        phone = request.form.get("phone") or None
        execute(
            """
            INSERT INTO streamer (streamer_name, email, phone, experience_years)
            VALUES (:streamer_name, :email, :phone, :experience_years)
            """,
            {
                "streamer_name": request.form["streamer_name"].strip(),
                "email": request.form["email"].strip(),
                "phone": phone,
                "experience_years": int(request.form["experience_years"]),
            },
        )
        commit()
        flash("Streamer saved to the database.", "success")
        return redirect(url_for("streamers"))
    rows = query_all("SELECT * FROM streamer ORDER BY streamer_id DESC")
    cols = list(rows[0].keys()) if rows else [
        "streamer_id", "streamer_name", "email", "phone", "experience_years",
    ]
    return render_template(
        "streamers.html",
        title="Streamers",
        rows=rows,
        columns=cols,
        pk_field="streamer_id",
        edit_endpoint="streamers_edit",
        delete_endpoint="streamers_delete",
    )


@app.route("/streamers/<int:streamer_id>/edit", methods=["GET", "POST"])
def streamers_edit(streamer_id: int):
    if request.method == "POST":
        execute(
            """
            UPDATE streamer
            SET streamer_name = :streamer_name,
                email = :email,
                phone = :phone,
                experience_years = :experience_years
            WHERE streamer_id = :streamer_id
            """,
            {
                "streamer_id": streamer_id,
                "streamer_name": request.form["streamer_name"].strip(),
                "email": request.form["email"].strip(),
                "phone": request.form.get("phone") or None,
                "experience_years": int(request.form["experience_years"]),
            },
        )
        commit()
        flash("Streamer updated successfully.", "success")
        return redirect(url_for("streamers"))

    record = query_one(
        """
        SELECT streamer_id, streamer_name, email, phone, experience_years
        FROM streamer
        WHERE streamer_id = :streamer_id
        """,
        {"streamer_id": streamer_id},
    )
    if not record:
        flash("Streamer not found.", "error")
        return redirect(url_for("streamers"))
    return render_template("edit_streamer.html", title="Edit Streamer", record=record)


@app.route("/streamers/<int:streamer_id>/delete", methods=["POST"])
def streamers_delete(streamer_id: int):
    execute("DELETE FROM streamer WHERE streamer_id = :streamer_id", {"streamer_id": streamer_id})
    commit()
    flash("Streamer deleted.", "success")
    return redirect(url_for("streamers"))


# --- Viewers ---
@app.route("/viewers", methods=["GET", "POST"])
def viewers():
    if request.method == "POST":
        city = request.form.get("city") or None
        execute(
            """
            INSERT INTO viewer (viewer_name, email, city, age)
            VALUES (:viewer_name, :email, :city, :age)
            """,
            {
                "viewer_name": request.form["viewer_name"].strip(),
                "email": request.form["email"].strip(),
                "city": city,
                "age": int(request.form["age"]),
            },
        )
        commit()
        flash("Viewer saved to the database.", "success")
        return redirect(url_for("viewers"))
    rows = query_all("SELECT * FROM viewer ORDER BY viewer_id DESC")
    cols = list(rows[0].keys()) if rows else [
        "viewer_id", "viewer_name", "email", "city", "age",
    ]
    return render_template(
        "viewers.html",
        title="Viewers",
        rows=rows,
        columns=cols,
        pk_field="viewer_id",
        edit_endpoint="viewers_edit",
        delete_endpoint="viewers_delete",
    )


@app.route("/viewers/<int:viewer_id>/edit", methods=["GET", "POST"])
def viewers_edit(viewer_id: int):
    if request.method == "POST":
        execute(
            """
            UPDATE viewer
            SET viewer_name = :viewer_name,
                email = :email,
                city = :city,
                age = :age
            WHERE viewer_id = :viewer_id
            """,
            {
                "viewer_id": viewer_id,
                "viewer_name": request.form["viewer_name"].strip(),
                "email": request.form["email"].strip(),
                "city": request.form.get("city") or None,
                "age": int(request.form["age"]),
            },
        )
        commit()
        flash("Viewer updated successfully.", "success")
        return redirect(url_for("viewers"))

    record = query_one(
        """
        SELECT viewer_id, viewer_name, email, city, age
        FROM viewer
        WHERE viewer_id = :viewer_id
        """,
        {"viewer_id": viewer_id},
    )
    if not record:
        flash("Viewer not found.", "error")
        return redirect(url_for("viewers"))
    return render_template("edit_viewer.html", title="Edit Viewer", record=record)


@app.route("/viewers/<int:viewer_id>/delete", methods=["POST"])
def viewers_delete(viewer_id: int):
    execute("DELETE FROM viewer WHERE viewer_id = :viewer_id", {"viewer_id": viewer_id})
    commit()
    flash("Viewer deleted.", "success")
    return redirect(url_for("viewers"))


# --- Streams ---
@app.route("/streams", methods=["GET", "POST"])
def streams():
    ch_list = query_all(
        "SELECT channel_id, channel_name FROM channel ORDER BY channel_name"
    )
    if request.method == "POST":
        execute(
            """
            INSERT INTO stream (title, start_time, duration, channel_id)
            VALUES (:title, :start_time, :duration, :channel_id)
            """,
            {
                "title": request.form["title"].strip(),
                "start_time": parse_dt(request.form["start_time"]),
                "duration": int(request.form["duration"]),
                "channel_id": int(request.form["channel_id"]),
            },
        )
        commit()
        flash("Stream saved to the database.", "success")
        return redirect(url_for("streams"))
    rows = query_all(
        """
        SELECT
          s.stream_id,
          s.title,
          s.start_time,
          s.duration,
          s.channel_id,
          c.channel_name
        FROM stream s
        JOIN channel c ON c.channel_id = s.channel_id
        ORDER BY s.stream_id DESC
        """
    )
    cols = ["stream_id", "title", "start_time", "duration", "channel_id", "channel_name"]
    return render_template(
        "streams.html",
        title="Streams",
        rows=rows,
        columns=cols,
        channels=ch_list,
        edit_endpoint="streams_edit",
        delete_endpoint="streams_delete",
    )


@app.route("/streams/<int:stream_id>/edit", methods=["GET", "POST"])
def streams_edit(stream_id: int):
    channels_list = query_all("SELECT channel_id, channel_name FROM channel ORDER BY channel_name")
    if request.method == "POST":
        execute(
            """
            UPDATE stream
            SET title = :title,
                start_time = :start_time,
                duration = :duration,
                channel_id = :channel_id
            WHERE stream_id = :stream_id
            """,
            {
                "stream_id": stream_id,
                "title": request.form["title"].strip(),
                "start_time": parse_dt(request.form["start_time"]),
                "duration": int(request.form["duration"]),
                "channel_id": int(request.form["channel_id"]),
            },
        )
        commit()
        flash("Stream updated successfully.", "success")
        return redirect(url_for("streams"))

    record = query_one(
        """
        SELECT stream_id, title, start_time, duration, channel_id
        FROM stream
        WHERE stream_id = :stream_id
        """,
        {"stream_id": stream_id},
    )
    if not record:
        flash("Stream not found.", "error")
        return redirect(url_for("streams"))
    record["start_time"] = fmt_datetime_local(record.get("start_time"))
    return render_template("edit_stream.html", title="Edit Stream", record=record, channels=channels_list)


@app.route("/streams/<int:stream_id>/delete", methods=["POST"])
def streams_delete(stream_id: int):
    execute("DELETE FROM stream WHERE stream_id = :stream_id", {"stream_id": stream_id})
    commit()
    flash("Stream deleted.", "success")
    return redirect(url_for("streams"))


# --- Subscriptions ---
@app.route("/subscriptions", methods=["GET", "POST"])
def subscriptions():
    vrows = query_all("SELECT viewer_id, viewer_name FROM viewer ORDER BY viewer_name")
    crows = query_all("SELECT channel_id, channel_name FROM channel ORDER BY channel_name")
    if request.method == "POST":
        vid = int(request.form["viewer_id"])
        cid = int(request.form["channel_id"])
        ch_created_row = query_one(
            "SELECT created_date FROM channel WHERE channel_id = :channel_id",
            {"channel_id": cid},
        )
        ch_created = ch_created_row["created_date"]
        if isinstance(ch_created, datetime):
            ch_created = ch_created.date()
        start = parse_date(request.form["start_date"])
        if start < ch_created:
            flash("Subscription start_date must be on or after the channel created_date.", "error")
        else:
            execute(
                """
                INSERT INTO subscription (viewer_id, channel_id, start_date, status)
                VALUES (:viewer_id, :channel_id, :start_date, :status)
                """,
                {
                    "viewer_id": vid,
                    "channel_id": cid,
                    "start_date": start,
                    "status": request.form["status"],
                },
            )
            commit()
            flash("Subscription saved to the database.", "success")
        return redirect(url_for("subscriptions"))
    rows = query_all(
        """
        SELECT
          sub.viewer_id,
          v.viewer_name,
          sub.channel_id,
          c.channel_name,
          sub.start_date,
          sub.status
        FROM subscription sub
        JOIN viewer v ON v.viewer_id = sub.viewer_id
        JOIN channel c ON c.channel_id = sub.channel_id
        ORDER BY sub.start_date DESC
        """
    )
    return render_template(
        "subscriptions.html",
        title="Subscriptions",
        rows=rows,
        viewers=vrows,
        channels=crows,
        edit_endpoint="subscriptions_edit",
        delete_endpoint="subscriptions_delete",
    )


@app.route("/subscriptions/<int:viewer_id>/<int:channel_id>/edit", methods=["GET", "POST"])
def subscriptions_edit(viewer_id: int, channel_id: int):
    if request.method == "POST":
        execute(
            """
            UPDATE subscription
            SET start_date = :start_date,
                status = :status
            WHERE viewer_id = :viewer_id
              AND channel_id = :channel_id
            """,
            {
                "viewer_id": viewer_id,
                "channel_id": channel_id,
                "start_date": parse_date(request.form["start_date"]),
                "status": request.form["status"],
            },
        )
        commit()
        flash("Subscription updated successfully.", "success")
        return redirect(url_for("subscriptions"))

    record = query_one(
        """
        SELECT
          sub.viewer_id,
          v.viewer_name,
          sub.channel_id,
          c.channel_name,
          sub.start_date,
          sub.status
        FROM subscription sub
        JOIN viewer v ON v.viewer_id = sub.viewer_id
        JOIN channel c ON c.channel_id = sub.channel_id
        WHERE sub.viewer_id = :viewer_id
          AND sub.channel_id = :channel_id
        """,
        {"viewer_id": viewer_id, "channel_id": channel_id},
    )
    if not record:
        flash("Subscription not found.", "error")
        return redirect(url_for("subscriptions"))
    record["start_date"] = fmt_date_input(record.get("start_date"))
    return render_template("edit_subscription.html", title="Edit Subscription", record=record)


@app.route("/subscriptions/<int:viewer_id>/<int:channel_id>/delete", methods=["POST"])
def subscriptions_delete(viewer_id: int, channel_id: int):
    execute(
        """
        DELETE FROM subscription
        WHERE viewer_id = :viewer_id
          AND channel_id = :channel_id
        """,
        {"viewer_id": viewer_id, "channel_id": channel_id},
    )
    commit()
    flash("Subscription deleted.", "success")
    return redirect(url_for("subscriptions"))


# --- Advertisements ---
@app.route("/advertisements", methods=["GET", "POST"])
def advertisements():
    if request.method == "POST":
        execute(
            """
            INSERT INTO advertisement (brand_name, ad_duration, cost)
            VALUES (:brand_name, :ad_duration, :cost)
            """,
            {
                "brand_name": request.form["brand_name"].strip(),
                "ad_duration": int(request.form["ad_duration"]),
                "cost": float(request.form["cost"]),
            },
        )
        commit()
        flash("Advertisement saved to the database.", "success")
        return redirect(url_for("advertisements"))
    rows = query_all("SELECT * FROM advertisement ORDER BY ad_id DESC")
    cols = list(rows[0].keys()) if rows else [
        "ad_id", "brand_name", "ad_duration", "cost",
    ]
    return render_template(
        "advertisements.html",
        title="Advertisements",
        rows=rows,
        columns=cols,
        pk_field="ad_id",
        edit_endpoint="advertisements_edit",
        delete_endpoint="advertisements_delete",
    )


@app.route("/advertisements/<int:ad_id>/edit", methods=["GET", "POST"])
def advertisements_edit(ad_id: int):
    if request.method == "POST":
        execute(
            """
            UPDATE advertisement
            SET brand_name = :brand_name,
                ad_duration = :ad_duration,
                cost = :cost
            WHERE ad_id = :ad_id
            """,
            {
                "ad_id": ad_id,
                "brand_name": request.form["brand_name"].strip(),
                "ad_duration": int(request.form["ad_duration"]),
                "cost": float(request.form["cost"]),
            },
        )
        commit()
        flash("Advertisement updated successfully.", "success")
        return redirect(url_for("advertisements"))

    record = query_one(
        "SELECT ad_id, brand_name, ad_duration, cost FROM advertisement WHERE ad_id = :ad_id",
        {"ad_id": ad_id},
    )
    if not record:
        flash("Advertisement not found.", "error")
        return redirect(url_for("advertisements"))
    return render_template("edit_advertisement.html", title="Edit Advertisement", record=record)


@app.route("/advertisements/<int:ad_id>/delete", methods=["POST"])
def advertisements_delete(ad_id: int):
    execute("DELETE FROM advertisement WHERE ad_id = :ad_id", {"ad_id": ad_id})
    commit()
    flash("Advertisement deleted.", "success")
    return redirect(url_for("advertisements"))


# --- Channel ads ---
@app.route("/channel-ads", methods=["GET", "POST"])
def channel_ads():
    crows = query_all("SELECT channel_id, channel_name FROM channel ORDER BY channel_name")
    arows = query_all("SELECT ad_id, brand_name FROM advertisement ORDER BY brand_name")
    if request.method == "POST":
        execute(
            """
            INSERT INTO channel_ad (channel_id, ad_id, display_time)
            VALUES (:channel_id, :ad_id, :display_time)
            """,
            {
                "channel_id": int(request.form["channel_id"]),
                "ad_id": int(request.form["ad_id"]),
                "display_time": parse_dt(request.form["display_time"]),
            },
        )
        commit()
        flash("Channel ad schedule saved to the database.", "success")
        return redirect(url_for("channel_ads"))
    rows = query_all(
        """
        SELECT
          ca.channel_id,
          c.channel_name,
          ca.ad_id,
          a.brand_name,
          ca.display_time
        FROM channel_ad ca
        JOIN channel c ON c.channel_id = ca.channel_id
        JOIN advertisement a ON a.ad_id = ca.ad_id
        ORDER BY ca.display_time DESC
        """
    )
    return render_template(
        "channel_ads.html",
        title="Channel advertisements",
        rows=rows,
        channels=crows,
        ads=arows,
        edit_endpoint="channel_ads_edit",
        delete_endpoint="channel_ads_delete",
    )


@app.route("/channel-ads/<int:channel_id>/<int:ad_id>/<string:display_time_str>/edit", methods=["GET", "POST"])
def channel_ads_edit(channel_id: int, ad_id: int, display_time_str: str):
    # display_time_str is something like "2026-03-29 18:15:00"
    from datetime import datetime
    original_display_time = datetime.strptime(display_time_str, "%Y-%m-%d %H:%M:%S")
    if request.method == "POST":
        execute(
            """
            UPDATE channel_ad
            SET display_time = :new_display_time
            WHERE channel_id = :channel_id
              AND ad_id = :ad_id
              AND display_time = :original_display_time
            """,
            {
                "channel_id": channel_id,
                "ad_id": ad_id,
                "original_display_time": original_display_time,
                "new_display_time": parse_dt(request.form["display_time"]),
            },
        )
        commit()
        flash("Channel ad updated successfully.", "success")
        return redirect(url_for("channel_ads"))

    record = query_one(
        """
        SELECT
          ca.channel_id,
          c.channel_name,
          ca.ad_id,
          a.brand_name,
          ca.display_time
        FROM channel_ad ca
        JOIN channel c ON c.channel_id = ca.channel_id
        JOIN advertisement a ON a.ad_id = ca.ad_id
        WHERE ca.channel_id = :channel_id
          AND ca.ad_id = :ad_id
          AND ca.display_time = :original_display_time
        """,
        {"channel_id": channel_id, "ad_id": ad_id, "original_display_time": original_display_time},
    )
    if not record:
        flash("Channel ad not found.", "error")
        return redirect(url_for("channel_ads"))
    record["display_time"] = fmt_datetime_local(record.get("display_time"))
    return render_template("edit_channel_ad.html", title="Edit Channel Ad", record=record)


@app.route("/channel-ads/<int:channel_id>/<int:ad_id>/<string:display_time_str>/delete", methods=["POST"])
def channel_ads_delete(channel_id: int, ad_id: int, display_time_str: str):
    from datetime import datetime
    original_display_time = datetime.strptime(display_time_str, "%Y-%m-%d %H:%M:%S")
    execute(
        """
        DELETE FROM channel_ad
        WHERE channel_id = :channel_id
          AND ad_id = :ad_id
          AND display_time = :display_time
        """,
        {"channel_id": channel_id, "ad_id": ad_id, "display_time": original_display_time},
    )
    commit()
    flash("Channel ad deleted.", "success")
    return redirect(url_for("channel_ads"))


# --- View history ---
@app.route("/view-history", methods=["GET", "POST"])
def view_history():
    vrows = query_all("SELECT viewer_id, viewer_name FROM viewer ORDER BY viewer_name")
    srows = query_all("SELECT stream_id, title, duration FROM stream ORDER BY title")
    if request.method == "POST":
        vid = int(request.form["viewer_id"])
        sid = int(request.form["stream_id"])
        watch = int(request.form["watch_time"])
        dur_row = query_one("SELECT duration FROM stream WHERE stream_id = :stream_id", {"stream_id": sid})
        dur = dur_row["duration"]
        if watch > dur:
            flash("watch_time cannot exceed stream duration (minutes).", "error")
        else:
            existing = query_one(
                "SELECT 1 FROM view_history WHERE viewer_id = :viewer_id AND stream_id = :stream_id",
                {"viewer_id": vid, "stream_id": sid}
            )
            if existing:
                flash("This viewer already has a view history recorded for this stream.", "error")
            else:
                execute(
                    """
                    INSERT INTO view_history (viewer_id, stream_id, watch_time, device_type)
                    VALUES (:viewer_id, :stream_id, :watch_time, :device_type)
                    """,
                    {
                        "viewer_id": vid,
                        "stream_id": sid,
                        "watch_time": watch,
                        "device_type": request.form["device_type"],
                    },
                )
                commit()
                flash("View history saved to the database.", "success")
        return redirect(url_for("view_history"))
    rows = query_all(
        """
        SELECT
          vh.viewer_id,
          v.viewer_name,
          vh.stream_id,
          s.title AS stream_title,
          vh.watch_time,
          vh.device_type
        FROM view_history vh
        JOIN viewer v ON v.viewer_id = vh.viewer_id
        JOIN stream s ON s.stream_id = vh.stream_id
        """
    )
    return render_template(
        "view_history.html",
        title="View history",
        rows=rows,
        viewers=vrows,
        streams=srows,
        edit_endpoint="view_history_edit",
        delete_endpoint="view_history_delete",
    )


@app.route("/view-history/<int:viewer_id>/<int:stream_id>/edit", methods=["GET", "POST"])
def view_history_edit(viewer_id: int, stream_id: int):
    if request.method == "POST":
        execute(
            """
            UPDATE view_history
            SET watch_time = :watch_time,
                device_type = :device_type
            WHERE viewer_id = :viewer_id
              AND stream_id = :stream_id
            """,
            {
                "viewer_id": viewer_id,
                "stream_id": stream_id,
                "watch_time": int(request.form["watch_time"]),
                "device_type": request.form["device_type"],
            },
        )
        commit()
        flash("View history updated successfully.", "success")
        return redirect(url_for("view_history"))

    record = query_one(
        """
        SELECT
          vh.viewer_id,
          v.viewer_name,
          vh.stream_id,
          s.title AS stream_title,
          vh.watch_time,
          vh.device_type
        FROM view_history vh
        JOIN viewer v ON v.viewer_id = vh.viewer_id
        JOIN stream s ON s.stream_id = vh.stream_id
        WHERE vh.viewer_id = :viewer_id
          AND vh.stream_id = :stream_id
        """,
        {"viewer_id": viewer_id, "stream_id": stream_id},
    )
    if not record:
        flash("View history row not found.", "error")
        return redirect(url_for("view_history"))
    return render_template("edit_view_history.html", title="Edit View History", record=record)


@app.route("/view-history/<int:viewer_id>/<int:stream_id>/delete", methods=["POST"])
def view_history_delete(viewer_id: int, stream_id: int):
    execute(
        """
        DELETE FROM view_history
        WHERE viewer_id = :viewer_id
          AND stream_id = :stream_id
        """,
        {"viewer_id": viewer_id, "stream_id": stream_id},
    )
    commit()
    flash("View history deleted.", "success")
    return redirect(url_for("view_history"))


# --- Stream assignments ---
@app.route("/stream-assignments", methods=["GET", "POST"])
def stream_assignments():
    srows = query_all("SELECT stream_id, title, start_time FROM stream ORDER BY start_time DESC")
    str_rows = query_all("SELECT streamer_id, streamer_name FROM streamer ORDER BY streamer_name")
    if request.method == "POST":
        sid = int(request.form["stream_id"])
        str_id = int(request.form["streamer_id"])
        assigned = parse_date(request.form["assigned_date"])
        st_row = query_one("SELECT start_time FROM stream WHERE stream_id = :stream_id", {"stream_id": sid})
        st_dt = st_row["start_time"] if st_row else None
        st_date = st_dt.date() if st_dt else assigned
        if assigned > st_date:
            flash("assigned_date must be on or before the stream start date.", "error")
        else:
            execute(
                """
                INSERT INTO stream_assignment (streamer_id, stream_id, assigned_date, role)
                VALUES (:streamer_id, :stream_id, :assigned_date, :role)
                """,
                {
                    "streamer_id": str_id,
                    "stream_id": sid,
                    "assigned_date": assigned,
                    "role": request.form["role"],
                },
            )
            commit()
            flash("Stream assignment saved to the database.", "success")
        return redirect(url_for("stream_assignments"))
    rows = query_all(
        """
        SELECT
          sa.streamer_id,
          st.streamer_name,
          sa.stream_id,
          s.title AS stream_title,
          c.channel_name,
          sa.assigned_date,
          sa.role
        FROM stream_assignment sa
        JOIN streamer st ON st.streamer_id = sa.streamer_id
        JOIN stream s ON s.stream_id = sa.stream_id
        JOIN channel c ON c.channel_id = s.channel_id
        ORDER BY sa.assigned_date DESC
        """
    )
    return render_template(
        "stream_assignments.html",
        title="Stream assignments",
        rows=rows,
        streams=srows,
        streamers=str_rows,
        edit_endpoint="stream_assignments_edit",
        delete_endpoint="stream_assignments_delete",
    )


@app.route("/stream-assignments/<int:streamer_id>/<int:stream_id>/edit", methods=["GET", "POST"])
def stream_assignments_edit(streamer_id: int, stream_id: int):
    if request.method == "POST":
        execute(
            """
            UPDATE stream_assignment
            SET assigned_date = :assigned_date,
                role = :role
            WHERE streamer_id = :streamer_id
              AND stream_id = :stream_id
            """,
            {
                "streamer_id": streamer_id,
                "stream_id": stream_id,
                "assigned_date": parse_date(request.form["assigned_date"]),
                "role": request.form["role"],
            },
        )
        commit()
        flash("Stream assignment updated successfully.", "success")
        return redirect(url_for("stream_assignments"))

    record = query_one(
        """
        SELECT
          sa.streamer_id,
          st.streamer_name,
          sa.stream_id,
          s.title AS stream_title,
          c.channel_name,
          sa.assigned_date,
          sa.role
        FROM stream_assignment sa
        JOIN streamer st ON st.streamer_id = sa.streamer_id
        JOIN stream s ON s.stream_id = sa.stream_id
        JOIN channel c ON c.channel_id = s.channel_id
        WHERE sa.streamer_id = :streamer_id
          AND sa.stream_id = :stream_id
        """,
        {"streamer_id": streamer_id, "stream_id": stream_id},
    )
    if not record:
        flash("Stream assignment not found.", "error")
        return redirect(url_for("stream_assignments"))
    record["assigned_date"] = fmt_date_input(record.get("assigned_date"))
    return render_template(
        "edit_stream_assignment.html",
        title="Edit Stream Assignment",
        record=record,
    )


@app.route("/stream-assignments/<int:streamer_id>/<int:stream_id>/delete", methods=["POST"])
def stream_assignments_delete(streamer_id: int, stream_id: int):
    execute(
        """
        DELETE FROM stream_assignment
        WHERE streamer_id = :streamer_id
          AND stream_id = :stream_id
        """,
        {"streamer_id": streamer_id, "stream_id": stream_id},
    )
    commit()
    flash("Stream assignment deleted.", "success")
    return redirect(url_for("stream_assignments"))


@app.route("/reports/streamers")
def report_streamers():
    rows = query_all(
        """
        SELECT st.streamer_name, s.title, sa.role, c.channel_name
        FROM stream_assignment sa
        JOIN streamer st ON st.streamer_id = sa.streamer_id
        JOIN stream s ON s.stream_id = sa.stream_id
        JOIN channel c ON c.channel_id = s.channel_id
        ORDER BY st.streamer_name, s.start_time DESC
        """
    )
    return render_template(
        "report.html",
        title="Streamer performance (UC-06)",
        rows=rows,
    )


with app.app_context():
    maybe_init_oracle()


if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)
