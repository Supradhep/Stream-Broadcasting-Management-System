# Stream Broadcasting Management System

A comprehensive web application designed to manage streaming platforms. It provides a dashboard to monitor metrics and perform CRUD operations across multiple entities such as channels, streamers, viewers, streams, subscriptions, and advertisements. 

The application is built with Python and Flask on the backend, and uses Oracle SQL for database persistence. 

## Features
- **Dashboard**: Overview of key statistics including total channels, streams, streamers, and viewers, along with a feed of recent live streams.
- **Channel Management**: Manage streaming channels and categories.
- **Streamer Management**: Maintain streamer profiles and their experience.
- **Viewer Management**: Keep track of viewer information.
- **Stream Operations**: Schedule and track individual streams assigned to specific channels.
- **Subscriptions**: Handle viewer subscriptions to different channels.
- **Advertisements**: Manage ad campaigns and schedule ad placements on various channels.

## Technologies Used
- **Backend:** Python, Flask
- **Database:** Oracle SQL (`oracledb` client)
- **Frontend:** HTML5, CSS3, Jinja2 Templates

## Setup and Installation

1. **Clone the repository:**
   ```bash
   git clone <repository-url>
   cd <repository-directory>
   ```

2. **Set up a virtual environment (Optional but recommended):**
   ```bash
   python -m venv venv
   # On Windows:
   venv\Scripts\activate
   # On macOS/Linux:
   source venv/bin/activate
   ```

3. **Install the dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Environment Variables:**
   Set the following environment variables for Oracle database connectivity:
   - `ORACLE_USER`: Your Oracle database username.
   - `ORACLE_PASSWORD`: Your Oracle database password.
   - `ORACLE_DSN`: Your Oracle Data Source Name.
   - `FLASK_SECRET_KEY`: (Optional) Secret key for Flask sessions.
   - `SBMS_INIT_ORACLE`: (Optional) Set to `1` to automatically run database initialization scripts (`schema_oracle.sql` and `seed_oracle.sql`) on startup.

5. **Run the Application:**
   ```bash
   flask run
   ```
   *The application will start typically on http://127.0.0.1:5000/*
