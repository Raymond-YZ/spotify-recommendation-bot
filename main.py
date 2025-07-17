import tkinter as tk
from tkinter import messagebox
import spotipy
from spotipy.oauth2 import SpotifyOAuth
import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Spotify API credentials (fill these in with your app's credentials)
SPOTIPY_CLIENT_ID = os.getenv('SPOTIPY_CLIENT_ID')
SPOTIPY_CLIENT_SECRET = os.getenv('SPOTIPY_CLIENT_SECRET')
SPOTIPY_REDIRECT_URI = 'http://127.0.0.1:8888/callback'

# Scope for playlist-modify-public and playlist-modify-private
SCOPE = 'playlist-modify-public playlist-modify-private'

class SpotifyRecommenderApp:
    def __init__(self, root):
        self.root = root
        self.root.title('Spotify Recommendation Bot')
        self.sp = None
        self.used_tracks = set()
        self.setup_gui()

    def setup_gui(self):
        import tkinter.ttk as ttk
        # Spotify dark theme colors
        bg_color = '#191414'
        fg_color = '#FFFFFF'
        accent_color = '#1DB954'
        entry_bg = '#222326'
        entry_fg = '#FFFFFF'
        font_main = ('Arial', 13)
        font_title = ('Arial', 16, 'bold')
        font_button = ('Arial', 13, 'bold')

        window_width = 540
        window_height = 420
        self.root.configure(bg=bg_color)
        self.root.resizable(False, False)
        self.root.title('Spotify Recommendation Bot')

        # Center the window on the screen
        self.root.update_idletasks()
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        x = (screen_width // 2) - (window_width // 2)
        y = (screen_height // 2) - (window_height // 2)
        self.root.geometry(f'{window_width}x{window_height}+{x}+{y}')

        # Set window icon if available
        icon_path = os.path.join(os.path.dirname(__file__), "spotify_icon.png")
        if os.path.exists(icon_path):
            try:
                icon_img = tk.PhotoImage(file=icon_path)
                self.root.iconphoto(False, icon_img)
            except Exception as e:
                print(f"Could not set window icon: {e}")

        # ttk style for rounded, accent color buttons
        style = ttk.Style()
        style.theme_use('default')
        style.configure('Accent.TButton',
                        foreground=fg_color,
                        background=accent_color,
                        font=font_button,
                        borderwidth=0,
                        focusthickness=3,
                        focuscolor=accent_color,
                        padding=10)
        style.map('Accent.TButton',
                  background=[('active', '#1ed760'), ('!active', accent_color)])

        self.label = tk.Label(self.root, text='Enter artist names (comma-separated):',
                             bg=bg_color, fg=fg_color, font=font_title)
        self.label.pack(pady=(28, 12), padx=20)

        self.artist_entry = tk.Entry(self.root, width=50, bg=entry_bg, fg=entry_fg, insertbackground=fg_color, font=font_main, relief='flat', highlightthickness=1, highlightbackground=accent_color)
        self.artist_entry.pack(pady=(0, 18), ipady=6, padx=20)

        self.recommend_button = ttk.Button(self.root, text='Generate Playlist', command=self.authenticate_and_recommend, style='Accent.TButton')
        self.recommend_button.pack(pady=(0, 22))

        self.result_text = tk.Text(self.root, height=6, width=55, bg=entry_bg, fg=fg_color, font=font_main, wrap='word', relief='flat', state='disabled', highlightthickness=1, highlightbackground=accent_color)
        self.result_text.pack(pady=(0, 12), padx=20)

        self.open_button = ttk.Button(self.root, text='Open in Spotify', style='Accent.TButton', command=self.open_playlist_url)
        self.open_button.pack(pady=(0, 10))
        self.open_button.pack_forget()
        self.playlist_url = None

    def open_playlist_url(self):
        import webbrowser
        if self.playlist_url:
            webbrowser.open(self.playlist_url)

    def authenticate_and_recommend(self):
        try:
            self.sp = spotipy.Spotify(auth_manager=SpotifyOAuth(
                client_id=SPOTIPY_CLIENT_ID,
                client_secret=SPOTIPY_CLIENT_SECRET,
                redirect_uri=SPOTIPY_REDIRECT_URI,
                scope=SCOPE
            ))
        except Exception as e:
            messagebox.showerror('Authentication Error', f'Failed to authenticate with Spotify: {e}')
            return
        self.recommend_playlist()

    def recommend_playlist(self):
        import random
        if self.sp is None:
            messagebox.showerror('Spotify Error', 'Spotify client is not initialized. Please authenticate first.')
            return
        artists_input = self.artist_entry.get()
        if not artists_input:
            messagebox.showwarning('Input Error', 'Please enter at least one artist name.')
            return
        artist_names = [name.strip() for name in artists_input.split(',') if name.strip()]
        if not artist_names:
            messagebox.showwarning('Input Error', 'Please enter at least one artist name.')
            return

        # Step 1: Look up each artist and collect their genres
        artist_genres = []
        artist_ids = []
        all_tracks = []
        track_genre_sets = []
        for name in artist_names:
            results = self.sp.search(q=f'artist:{name}', type='artist', limit=1)
            if not results or 'artists' not in results or 'items' not in results['artists']:
                messagebox.showwarning('Artist Not Found', f'Artist "{name}" not found on Spotify.')
                return
            items = results['artists']['items']
            if not items:
                messagebox.showwarning('Artist Not Found', f'Artist "{name}" not found on Spotify.')
                return
            artist = items[0]
            artist_id = artist['id']
            artist_ids.append(artist_id)
            # Print genres for this artist
            print(f"Genres for {name}: {artist.get('genres', [])}")
            try:
                top_tracks = self.sp.artist_top_tracks(artist_id, country='US')
                if top_tracks and 'tracks' in top_tracks:
                    tracks = top_tracks['tracks']
                    random.shuffle(tracks)
                    selected_tracks = tracks[:5]
                    all_tracks.extend(selected_tracks)
                    # For each track, get genres from all its artists
                    for track in selected_tracks:
                        track_genres = set()
                        for track_artist in track['artists']:
                            artist_info = self.sp.artist(track_artist['id'])
                            if artist_info and 'genres' in artist_info:
                                track_genres.update(artist_info.get('genres', []))
                        print(f"Track: {track['name']} | Genres: {list(track_genres)}")
                        track_genre_sets.append(track_genres)
            except Exception as e:
                messagebox.showwarning('Track Error', f'Could not get top tracks for {name}: {e}')

        if not all_tracks:
            messagebox.showwarning('No Tracks', 'No top tracks found for the selected artists.')
            return

        # Step 2: Find common genres among all tracks
        common_genres = set.intersection(*track_genre_sets) if len(track_genre_sets) > 1 else (track_genre_sets[0] if track_genre_sets else set())

        # Step 3: Prepare playlist tracks (avoid repeats in session)
        unique_tracks = [track for track in all_tracks if track['uri'] not in self.used_tracks]
        if len(unique_tracks) < len(all_tracks):
            random.shuffle(all_tracks)
            selected_tracks = all_tracks[:len(artist_names)*5]
        else:
            selected_tracks = unique_tracks[:len(artist_names)*5]
        track_uris = [track['uri'] for track in selected_tracks]
        if not track_uris:
            messagebox.showwarning('No Tracks', 'No unique tracks found for the selected artists.')
            return

        # Step 4: Generate playlist title/desc
        if common_genres:
            genre_list = list(common_genres)
            random.shuffle(genre_list)
            seed_genres = genre_list[:5]
            genres_str = ', '.join([g.title() for g in seed_genres])
            playlist_title = f"{genres_str} Vibes: {', '.join(artist_names)}"
            playlist_desc = f"A playlist of {genres_str} songs inspired by {', '.join(artist_names)}."
        else:
            # No genres found, just select random top tracks and use a wacky title
            random.shuffle(all_tracks)
            track_uris = [track['uri'] for track in all_tracks[:len(artist_names)*5]]
            wacky_titles = [
                "Genre-Bending Madness!",
                "When Worlds Collide",
                "Unlikely Jams",
                "Chaos Playlist",
                "Musical Mashup Mayhem",
                "Eclectic Electric",
                "Sonic Soup",
                "The Odd Squad",
                "No Genre, No Problem!",
                "The Uncommon Denominator"
            ]
            playlist_title = f"{random.choice(wacky_titles)}: {', '.join(artist_names)}"
            playlist_desc = f"A wild playlist of top tracks from {', '.join(artist_names)}. No common genres, just good music!"

        # Step 6: Create a new playlist
        try:
            user = self.sp.current_user()
            if not user or 'id' not in user:
                messagebox.showerror('Playlist Error', 'Could not get Spotify user ID.')
                return
            user_id = user['id']
            playlist = self.sp.user_playlist_create(user=user_id, name=playlist_title, public=True, description=playlist_desc)
            if not playlist or 'id' not in playlist or 'external_urls' not in playlist or 'spotify' not in playlist['external_urls']:
                messagebox.showerror('Playlist Error', 'Failed to create playlist or get playlist URL.')
                return
            playlist_id = playlist['id']
            self.sp.playlist_add_items(playlist_id, track_uris)
            playlist_url = playlist['external_urls']['spotify']
        except Exception as e:
            messagebox.showerror('Playlist Error', f'Failed to create playlist: {e}')
            return

        # Add used tracks to the set
        self.used_tracks.update(track_uris)

        # Step 7: Display the playlist link as a button
        self.result_text.config(state='normal')
        self.result_text.delete(1.0, tk.END)
        self.result_text.insert(tk.END, f'Playlist created!\n\nTitle: {playlist_title}')
        self.result_text.config(state='disabled')
        self.playlist_url = playlist_url
        self.open_button.pack(pady=(0, 10))

if __name__ == '__main__':
    root = tk.Tk()
    app = SpotifyRecommenderApp(root)
    root.mainloop() 