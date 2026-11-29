# Studio — prompt-to-video motion graphics (v1)
Runs 100% in the browser. No build step.

## Launch on GitHub
1. New repo → upload every file in this folder → commit.
2. Settings → Pages → Deploy from branch `main` / root.
3. Open `https://<you>.github.io/<repo>/`.

## Files (one concern each)
- `index.html` UI · `engine.js` renderer, timeline, playback · `metaphors.js` keyword→animated visual library · `director.js` prompt→scenes · `extractor.js` reference-video style · `sfx.js` sound effects · `music.js` background pulse
- LLM director: host an endpoint that takes `{prompt,style}` and returns scene JSON; set `window.DIRECTOR_URL`.
- Add a visual: add an entry to `META` and a keyword rule to `KW` in `metaphors.js`.
