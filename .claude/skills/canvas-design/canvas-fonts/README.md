The upstream skill ships about 5.5 MB of font files in this folder. They are not vendored
here: AdPilot's renderer has its own font set (adpilot/render/fonts.py, webfonts.py), and
a design pass for the Studio uses those. For standalone canvas art, fetch the fonts from
https://github.com/anthropics/skills/tree/main/skills/canvas-design/canvas-fonts into this
folder (ignored for the container, see .dockerignore / Dockerfile COPY lines).
