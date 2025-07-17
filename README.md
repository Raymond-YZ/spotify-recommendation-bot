# Spotify Recommendation Bot

A desktop GUI app that generates Spotify playlists based on common genres of user-entered artists.

## Features
- Enter artist names (comma-separated)
- Finds common genres among artists
- Recommends tracks and creates a playlist
- Playlist is created in your Spotify account

## Setup
1. **Clone this repo**
2. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```
3. **Register a Spotify App**
   - Go to https://developer.spotify.com/dashboard/applications
   - Create a new app
   - Note your Client ID and Client Secret
   - Set Redirect URI to `http://127.0.0.1:8888/callback`
4. **Run the app**
   ```bash
   python main.py
   ```

## Configuration
On first run, you will be prompted for your Spotify credentials.