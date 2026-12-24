export function HowItWorks() {
  return (
    <section className="how" aria-labelledby="how-heading">
      <div>
        <h2 id="how-heading">How it works</h2>
        <p>
          Common Ground asks ListenBrainz who is played alongside each of your artists, then ranks
          those people by how many of your artists they are near. Half of the 12 tracks are by your
          artists and half are by the people near them.
        </p>
        <p>
          One Python engine does this in both places: behind this page, in FastAPI on Cloudflare
          Workers, and inside the desktop app.
        </p>
      </div>
      <nav aria-label="More about this project">
        <a href="https://github.com/Raymond-YZ/spotify-recommendation-bot">Source code on GitHub</a>
        <a href="https://raymond-yz-portfolio.raymond-yz.workers.dev">Raymond's portfolio</a>
      </nav>
    </section>
  );
}
